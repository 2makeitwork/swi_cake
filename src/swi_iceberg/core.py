"""swi_iceberg statistical layer.

Implements the swi_iceberg glyph (see specification_swi_iceberg.md): a median-centered,
MADN-scaled distribution. MADN = 1.4826 * median(|x - median|) is the normalized
median absolute deviation (the robust scale, historically also called "SWI sigma").

Population is stored per band (by default six bands over +/-3 MADN).
Callers can instead give six signed offsets in the units of the observations.
Band widths or shades encode the shares of samples. Each band's observed range
determines its drawn height. The counts beyond the envelope are retained in
``topping`` (upper tail) and ``bottoming`` (lower tail). Presentation lives in
swi_iceberg.render.

Code is licensed under the Apache License, Version 2.0 (see LICENSE-CODE); the
specification is CC BY 4.0 (LICENSE).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal, localcontext
from numbers import Real
from typing import Literal, Optional, Sequence

import numpy as np

__all__ = [
    "InsufficientDataError",
    "IcebergGlyph",
    "build_iceberg",
    "global_zone_index",
    "MIN_SAMPLES",
    "MADN_CALIBRATION",
]

#: Minimum observations required (MADN is unstable below this).
MIN_SAMPLES = 100

#: MAD -> standard-deviation calibration factor for a Gaussian reference.
MADN_CALIBRATION = 1.4826


class InsufficientDataError(ValueError):
    """Raised when fewer than ``MIN_SAMPLES`` observations are supplied."""


@dataclass(frozen=True)
class IcebergGlyph:
    """Immutable canonical result for one swi_iceberg glyph.

    ``population`` is the 1D natural-number vector over vertical bands
    (low to high). Divide each count by ``n`` for its share. ``band_lo`` / ``band_hi`` give
    the OBSERVED value range inside each band (absolute units, NaN when the band
    is empty) and drive the band's drawn HEIGHT. ``topping`` / ``bottoming`` are
    the counts beyond the envelope. Edges are relative to the median, in
    MADN or sample units as indicated by ``edge_unit``. Only MADN bands
    collapse when MADN is zero.
    """

    mode: str                       # "normal" | "collapsed"
    n: int
    median: float
    madn: float
    resolution: float | None        # MADN settings are None for sample offsets
    z_min: float | None
    z_max: float | None
    population: np.ndarray          # uint32 counts, len == number of bands
    edges: np.ndarray               # float64 offsets, len+1
    band_lo: np.ndarray             # float64 observed min value per band (NaN if empty)
    band_hi: np.ndarray             # float64 observed max value per band (NaN if empty)
    lower: float                    # absolute lower envelope
    upper: float                    # absolute upper envelope
    topping: int = 0                # observations above upper
    bottoming: int = 0              # observations below lower
    value: Optional[float] = None   # collapsed-mode value (== median)
    band_limits: np.ndarray | None = None  # absolute boundaries for sample offsets

    @property
    def edge_unit(self) -> Literal["madn", "sample"]:
        """The unit of each offset in ``edges``."""
        return "sample" if self.band_limits is not None else "madn"

    @property
    def normalized(self) -> np.ndarray:
        """``population[r] / n`` as float64."""
        if self.n <= 0:
            return np.zeros_like(self.population, dtype=np.float64)
        return self.population.astype(np.float64) / float(self.n)


def global_zone_index(
    value: float, median: float, madn: float, *,
    band_offsets: Sequence[float] | np.ndarray | None = None,
) -> Optional[int]:
    """Index (0..5) of the pooled zone containing ``value``, or ``None``.

    The default viewer filter uses six half-open zones from -3 to +3 MADN.
    For sample offsets both outer limits are included, even when MADN is zero.
    """
    if band_offsets is not None:
        limits = _sample_limits(median, _offset_edges(_checked_offsets(band_offsets)))
        if not limits[0] <= value <= limits[-1]:
            return None
        return int(np.searchsorted(limits[1:-1], value, side="right"))
    if madn <= 0:
        return None
    z = (value - median) / madn
    if z < -3 or z >= 3:
        return None
    return min(5, max(0, math.floor(z + 3)))


def _float_safe_edges(z_min: float, z_max: float, resolution: float) -> np.ndarray:
    span = z_max - z_min
    k = max(1, int(round(span / resolution)))
    return np.linspace(z_min, z_max, k + 1, dtype=np.float64)


def _checked_offsets(band_offsets) -> tuple[float, ...]:
    message = ("band_offsets must contain six increasing finite numbers, "
               "three negative and three positive")
    if (not isinstance(band_offsets, (Sequence, np.ndarray))
            or (isinstance(band_offsets, np.ndarray) and band_offsets.ndim != 1)
            or len(band_offsets) != 6
            or any(isinstance(x, bool) or not isinstance(x, Real) for x in band_offsets)):
        raise ValueError(message)
    try:
        offsets = tuple(map(float, band_offsets))
    except OverflowError as exc:
        raise ValueError(message) from exc
    if (not all(map(math.isfinite, offsets)) or not offsets[2] < 0 < offsets[3]
            or any(a >= b for a, b in zip(offsets, offsets[1:]))):
        raise ValueError(message)
    return offsets


def _check_bands(resolution, z_min, z_max, band_offsets) -> tuple[float, ...] | None:
    """Validate batch and streaming options, copying offsets for later use."""
    if band_offsets is not None:
        if (resolution, z_min, z_max) != (1.0, -3.0, 3.0):
            raise ValueError("band_offsets requires the defaults for resolution, z_min and z_max")
        return _checked_offsets(band_offsets)

    if not (resolution > 0):
        raise ValueError("resolution must be > 0 MADN")
    if not (z_max > z_min):
        raise ValueError("z_max must be > z_min")
    for name, v in (("resolution", resolution), ("z_min", z_min), ("z_max", z_max)):
        if not np.isfinite(v):
            raise ValueError(f"{name} must be finite")
    return None


def _offset_edges(offsets: tuple[float, ...]) -> np.ndarray:
    return np.array((*offsets[:3], 0.0, *offsets[3:]))


def _decimal_midpoint(a: float, b: float) -> float:
    """Use the same decimal arithmetic for an even sample and its limits."""
    with localcontext() as context:
        context.prec = 40
        return float((Decimal(str(float(a))) + Decimal(str(float(b)))) / 2)


def _sample_limits(median: float, edges: np.ndarray) -> np.ndarray:
    # A recorded 0.578 ms belongs on the 1.078 - 0.5 boundary. Binary
    # subtraction gives 0.5780000000000001. Add the decimal readings once
    # per edge so adjacent float samples can still be distinguished.
    with localcontext() as context:
        context.prec = 40
        centre = Decimal(str(float(median)))
        limits = np.array([float(centre + Decimal(str(float(e)))) for e in edges])
    if not np.isfinite(limits).all() or not np.all(limits[:-1] < limits[1:]):
        raise ValueError("band_offsets must give distinct, finite limits around the median")
    return limits


def build_iceberg(
    values: Sequence[float] | np.ndarray,
    resolution: float = 1.0,
    z_min: float = -3.0,
    z_max: float = 3.0,
    *,
    band_offsets: Sequence[float] | np.ndarray | None = None,
) -> IcebergGlyph:
    """Compute an :class:`IcebergGlyph` from observations.

    Parameters
    ----------
    values: array-like; signed domains allowed.
    resolution: band width in MADN units (default 1 -> six bands over +/-3).
    z_min, z_max: the clipping envelope in MADN units (default +/-3).
    band_offsets: six increasing offsets in sample units, three negative
        and three positive. For example, (-5, -2, -1, 1, 3, 10) puts the
        outer limits at median - 5 and median + 10. Leave resolution,
        z_min and z_max at their defaults when setting band_offsets.

    Raises
    ------
    InsufficientDataError if fewer than 100 samples; ValueError for bad params.
    """
    offsets = _check_bands(resolution, z_min, z_max, band_offsets)

    arr = np.asarray(values, dtype=np.float64).ravel()
    n = int(arr.size)
    if n < MIN_SAMPLES:
        raise InsufficientDataError(f"At least {MIN_SAMPLES} samples are required (got {n}).")

    if offsets is not None and not np.isfinite(arr).all():
        raise ValueError("band_offsets requires finite observations")
    if offsets is not None and n % 2 == 0:
        middle = n // 2
        ordered = np.partition(arr, (middle - 1, middle))
        median = _decimal_midpoint(ordered[middle - 1], ordered[middle])
    else:
        median = float(np.median(arr))
    mad = float(np.median(np.abs(arr - median)))
    madn = MADN_CALIBRATION * mad

    # Zero-MAD collapse: no epsilon, no artificial spread.
    if mad == 0.0 and offsets is None:
        return IcebergGlyph(
            mode="collapsed", n=n, median=median, madn=0.0, resolution=float(resolution),
            z_min=float(z_min), z_max=float(z_max),
            population=np.array([], dtype=np.uint32), edges=np.array([], dtype=np.float64),
            band_lo=np.array([], dtype=np.float64), band_hi=np.array([], dtype=np.float64),
            lower=median, upper=median,
            topping=int(np.count_nonzero(arr > median)),
            bottoming=int(np.count_nonzero(arr < median)), value=median,
        )

    if offsets is None:
        edges = _float_safe_edges(float(z_min), float(z_max), float(resolution))
        coordinates, bins = (arr - median) / madn, edges
        lower, upper = median + z_min * madn, median + z_max * madn
    else:
        # Compare raw readings with the actual limits. Subtracting the
        # median from a reading on a decimal boundary can move it below it.
        edges = _offset_edges(offsets)
        coordinates, bins = arr, _sample_limits(median, edges)
        lower, upper = float(bins[0]), float(bins[-1])

    # Use the same samples for each count and its observed range.
    nb = len(bins) - 1
    population = np.empty(nb, dtype=np.uint32)
    band_lo = np.full(nb, np.nan, dtype=np.float64)
    band_hi = np.full(nb, np.nan, dtype=np.float64)
    for b in range(nb):
        e0, e1 = bins[b:b + 2]
        if b == nb - 1:
            mask = (coordinates >= e0) & (coordinates <= e1)
        else:
            mask = (coordinates >= e0) & (coordinates < e1)
        seg = arr[mask]
        population[b] = seg.size
        if seg.size:
            band_lo[b] = float(seg.min())
            band_hi[b] = float(seg.max())

    topping = int(np.count_nonzero(coordinates > bins[-1]))
    bottoming = int(np.count_nonzero(coordinates < bins[0]))

    return IcebergGlyph(
        mode="normal", n=n, median=median, madn=madn,
        band_limits=bins if offsets is not None else None,
        resolution=float(resolution) if offsets is None else None,
        z_min=float(z_min) if offsets is None else None,
        z_max=float(z_max) if offsets is None else None,
        population=population, edges=edges,
        band_lo=band_lo, band_hi=band_hi,
        lower=lower, upper=upper, topping=topping, bottoming=bottoming, value=None,
    )
