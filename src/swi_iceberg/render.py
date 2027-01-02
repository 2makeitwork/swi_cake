"""swi_iceberg rendering layer.

Pure functions that turn a :class:`~swi_iceberg.core.IcebergGlyph` into a display
form. The rendering helpers encode population by width (default) or shade.
The JSON handoff carries statistics for either profile.

Code is licensed under the Apache License, Version 2.0 (see LICENSE-CODE).
"""

from __future__ import annotations

import math
from typing import Any, Dict, Literal, Optional, Sequence

import numpy as np

from .core import IcebergGlyph

__all__ = ["to_ascii", "to_json", "to_raster", "SPEC_VERSION", "OFFSET_SPEC_VERSION", "DISPLAY_VERSION"]

# Two independent version axes travel with every payload, so a renderer can tell
# *what the data means* apart from *how to draw it*:
#   SPEC_VERSION    — the handoff-contract (schema) edition. Bumps only when a data
#                     field is added/changed/removed, i.e. when reading the payload
#                     itself would differ. A renderer pins this and refuses a payload
#                     whose schema it does not understand.
#   DISPLAY_VERSION — the display-model edition (specification_swi_iceberg_visual_v1.5.md).
#                     Bumps when a *rendering* rule changes (curve annotation, roof
#                     marking, overshoot, colour, geometry). A renderer pins the display
#                     edition it actually implements and refuses/warns on a payload tagged
#                     for a different one, so a display-rule change cannot be silently
#                     rendered by a stale interpretation.
SPEC_VERSION = "1.1"
# Only explicit sample offsets use the extended schema. A 1.1 reader
# would otherwise multiply these edges by MADN a second time.
OFFSET_SPEC_VERSION = "1.2"
DISPLAY_VERSION = "1.5"

DisplayProfile = Literal["width", "colour"]
_SHADES = np.array([(215, 230, 235), (153, 191, 208), (81, 126, 156),
                    (35, 80, 107), (10, 37, 62)])


def _checked_palette(palette: Sequence[Sequence[int]] | np.ndarray | None) -> np.ndarray:
    if palette is None:
        return _SHADES
    message = "palette must contain at least two RGB triples with integer channels from 0 to 255"
    try:
        colours = np.asarray(palette)
    except (ValueError, TypeError) as exc:
        raise ValueError(message) from exc
    if (colours.ndim != 2 or colours.shape[0] < 2 or colours.shape[1] != 3
            or colours.dtype.kind not in "iu" or colours.min() < 0 or colours.max() > 255):
        raise ValueError(message)
    # Subtraction during interpolation must not wrap for unsigned RGB input.
    return colours.astype(int, copy=False)


def _share_colour(share: float, palette: np.ndarray) -> np.ndarray:
    """Interpolate the fleet's sequential palette on the square-root percentage scale."""
    position = math.sqrt(share) * (len(palette) - 1)
    index = min(int(position), len(palette) - 2)
    return np.floor(palette[index] + (position - index) *
                    (palette[index + 1] - palette[index]) + 0.5).astype(np.uint8)


def _check_profile(profile: DisplayProfile) -> None:
    if profile not in ("width", "colour"):
        raise ValueError("profile must be 'width' or 'colour'")


def _json_float(x: float) -> Any:
    """Return the float, or None for NaN (empty band has no observed extent)."""
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)


def _offset_label(value: float) -> str:
    """Keep distinct user boundaries distinguishable at any precision."""
    return str(float(value)).removesuffix(".0")


def to_ascii(glyph: IcebergGlyph, width: int = 40, *, profile: DisplayProfile = "width") -> str:
    """Dependency-free textual rendering, for tests and quick eyeballs."""
    _check_profile(profile)
    bands = ("offsets from median in sample units" if glyph.edge_unit == "sample"
             else f"res={glyph.resolution:g}")
    lines = [
        f"swi_iceberg  mode={glyph.mode}  N={glyph.n}  median={glyph.median:g}  "
        f"madn={glyph.madn:g}  {bands}",
    ]
    if glyph.mode == "collapsed":
        lines.append("  (zero-MAD collapse: a single line at the median)")
        lines.append(f"{glyph.value:>8} |{'█' * width}")
        return "\n".join(lines)

    max_pop = int(glyph.population.max()) if glyph.population.size else 0
    scale = width / max_pop if max_pop > 0 else 0
    def shaded_region(count: int) -> str:
        share = count / glyph.n
        shades = "░▒▓█"
        shade = shades[min(len(shades) - 1, int(math.sqrt(share) * len(shades)))]
        return f"{(shade if count else ' ') * width} ({count}, {100 * share:.3g}%)"

    if profile == "colour":
        lines.append("  Share of object's samples: lighter to darker, 0–100%")
    lines.append(f"  TOPPING    {shaded_region(glyph.topping) if profile == 'colour' else glyph.topping}")
    for idx in range(len(glyph.population) - 1, -1, -1):  # high values at top
        count = int(glyph.population[idx])
        run = int(round(count * scale))
        lo, hi = glyph.edges[idx], glyph.edges[idx + 1]
        olo, ohi = glyph.band_lo[idx], glyph.band_hi[idx]
        obs = "-" if math.isnan(olo) else f"{olo:g}..{ohi:g}"
        bar = shaded_region(count) if profile == "colour" else f"{'█' * run} ({count})"
        span = f"{lo:+g},{hi:+g}"
        if glyph.edge_unit == "sample":
            span = ",".join(("+" if x >= 0 else "") + _offset_label(x) for x in (lo, hi))
        end = "]" if idx == len(glyph.population) - 1 else ")"
        lines.append(f"  [{span}{end} |{bar} obs={obs}")
    lines.append(f"  BOTTOMING  {shaded_region(glyph.bottoming) if profile == 'colour' else glyph.bottoming}")
    return "\n".join(lines)


def to_raster(glyph: IcebergGlyph, height_px: int, width_px: int, min_visible_px: int = 1,
              *, profile: DisplayProfile = "width",
              palette: Sequence[Sequence[int]] | np.ndarray | None = None) -> np.ndarray:
    """Return a 2D width bitmap or an RGB observed-range colour glyph.

    For profile="colour", supply at least two light-to-dark RGB triples (0–255)
    to replace the blue palette. Stops are equally spaced along sqrt(sample share).
    The width profile ignores palette.
    """
    _check_profile(profile)
    if height_px <= 0 or width_px <= 0:
        raise ValueError("height_px and width_px must be positive")
    if profile == "colour":
        colours = _checked_palette(palette)
        raster = np.full((height_px, width_px, 3), 255, dtype=np.uint8)
        median_colour = (15, 23, 42)
        if glyph.mode == "collapsed":
            raster[height_px // 2] = median_colour
            return raster
        # Reserve a symbolic cap outside each end of the body's value axis.
        cap = min(4, height_px // 8)
        body_span = height_px - 2 * cap - 1

        def row(value: float) -> int:
            fraction = (glyph.upper - value) / (glyph.upper - glyph.lower)
            return cap + round(min(1.0, max(0.0, fraction)) * body_span)

        for i, share in enumerate(glyph.normalized):
            if share:
                raster[row(glyph.band_hi[i]):row(glyph.band_lo[i]) + 1] = _share_colour(share, colours)
        if cap and glyph.topping:
            raster[:cap] = _share_colour(glyph.topping / glyph.n, colours)
        if cap and glyph.bottoming:
            raster[-cap:] = _share_colour(glyph.bottoming / glyph.n, colours)
        raster[row(glyph.median)] = median_colour
        return raster

    raster = np.zeros((height_px, width_px), dtype=np.uint8)
    if glyph.mode == "collapsed":
        raster[:] = 255
        return raster
    rows = int(glyph.population.size)
    if rows == 0:
        return raster
    max_pop = int(glyph.population.max())
    for idx in range(rows):
        count = int(glyph.population[idx])
        if count == 0:
            continue
        y0 = max(0, min(height_px, int(np.floor(idx * height_px / rows))))
        y1 = max(y0 + 1, min(height_px, int(np.floor((idx + 1) * height_px / rows))))
        fill = min(width_px, max(min_visible_px, int(round(count / max_pop * width_px))))
        raster[y0:y1, :fill] = 255
    return raster


def to_json(
    glyph: IcebergGlyph,
    *,
    data_min: Optional[float] = None,
    data_max: Optional[float] = None,
) -> Dict[str, Any]:
    """Canonical JSON payload (statistics only; no pixels).

    ``data_min`` / ``data_max`` are the object's raw sample extremes, supplied by the
    caller (they are ``min(values)`` / ``max(values)``). They are not part of the
    :class:`IcebergGlyph` because they change no statistic, but the display model needs
    them to flag a shoot-through the pooled summary cannot express, so the handoff
    contract carries them (visual specification §2, §9). When omitted they serialize to
    ``null`` and the renderer has no raw-extreme breach marker to draw.
    """
    population = [int(c) for c in glyph.population.tolist()]
    n = int(glyph.n)
    normalized = [pop / n if n else 0.0 for pop in population]
    record = {
        "mode": glyph.mode,
        "n": n,
        "median": glyph.median,
        "madn": glyph.madn,
        "resolution": glyph.resolution,
        "z_min": glyph.z_min,
        "z_max": glyph.z_max,
        "lower": glyph.lower,
        "upper": glyph.upper,
        "edges": [float(e) for e in glyph.edges.tolist()],
        "population": population,
        "normalized": normalized,
        # Observed value range per band (drives the band's drawn height).
        "band_lo": [_json_float(float(v)) for v in glyph.band_lo.tolist()],
        "band_hi": [_json_float(float(v)) for v in glyph.band_hi.tolist()],
        "topping": int(glyph.topping),
        "bottoming": int(glyph.bottoming),
        "value": glyph.value,
        # Raw sample extremes (v1.1 handoff contract): caller-supplied, null if unknown.
        "min": _json_float(data_min),
        "max": _json_float(data_max),
        "spec_version": SPEC_VERSION,
        # Display-model edition this payload is aligned with (see the two-axis note above).
        "display_version": DISPLAY_VERSION,
    }
    if glyph.band_limits is not None:
        record.update(spec_version=OFFSET_SPEC_VERSION, edge_unit=glyph.edge_unit,
                      band_limits=glyph.band_limits.tolist())
    return record
