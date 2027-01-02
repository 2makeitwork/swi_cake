"""Build or read complete fleet summaries for the visual specification."""

from __future__ import annotations

import math
import warnings
from collections.abc import Mapping, Sequence
from numbers import Real

import numpy as np

from .core import MIN_SAMPLES, InsufficientDataError, _sample_limits, build_iceberg
from .render import DISPLAY_VERSION, OFFSET_SPEC_VERSION, SPEC_VERSION, _offset_label, to_json


def _summary(values, band_offsets):
    glyph = build_iceberg(values, band_offsets=band_offsets)
    return to_json(glyph, data_min=values.min(), data_max=values.max())


def build_fleet(data: Mapping, *, band_offsets: Sequence[float] | np.ndarray | None = None) -> dict:
    """Summarize a mapping of object labels to one-dimensional samples in order.

    Each series needs at least MIN_SAMPLES finite observations in the same units.
    The pooled distribution uses every observation, including both tails.
    The six optional band_offsets apply to each object's own median and
    separately to the pooled median, in the same units as the observations.
    The result can be saved with json.dump and reused by both display profiles.
    """
    if not isinstance(data, Mapping) or not data:
        raise ValueError("Provide a nonempty mapping of object labels to samples")
    arrays = []
    devices = []
    for label, samples in data.items():
        values = np.asarray(samples)
        if values.ndim != 1 or values.dtype.kind not in "iuf" or not np.isfinite(values).all():
            raise ValueError(f"{label}: expected a one-dimensional series of finite numbers")
        if values.size < MIN_SAMPLES:
            raise InsufficientDataError(f"{label}: need {MIN_SAMPLES} samples, got {values.size}")
        arrays.append(values)
        devices.append(dict(_summary(values, band_offsets), label=str(label)))

    pooled = _summary(np.concatenate(arrays), band_offsets)
    fleet = {
        "resolution": pooled["resolution"], "z_min": pooled["z_min"], "z_max": pooled["z_max"],
        "display_version": DISPLAY_VERSION, "global": pooled, "devices": devices,
    }
    if band_offsets is not None:
        fleet.update(spec_version=pooled["spec_version"], edge_unit=pooled["edge_unit"])
    return fleet


def _check_versions(record, label, spec, display, *, optional=False):
    for key, expected in (("spec_version", spec), ("display_version", display)):
        if optional and key not in record:
            continue
        if record.get(key) != expected:
            raise ValueError(f"{label}: expected {key} {expected}, got {record.get(key)!r}")
    if spec == OFFSET_SPEC_VERSION:
        if (record.get("edge_unit") != "sample"
                or any(record.get(k, 0) is not None for k in ("resolution", "z_min", "z_max"))):
            raise ValueError(f"{label}: sample offsets require edge_unit='sample' and null MADN settings")
    elif "edge_unit" in record or "band_limits" in record:
        raise ValueError(f"{label}: unexpected sample offsets for schema {spec}")


def _finite(value):
    return isinstance(value, Real) and math.isfinite(value)


def _check_summary(record, label, spec, display):
    """Reject incompatible or incomplete summaries before drawing any marks."""
    _check_versions(record, label, spec, display)
    for key in ("min", "max", "median", "madn", "lower", "upper"):
        if not _finite(record.get(key)):
            raise ValueError(f"{label}: missing or non-finite {key}")
    if not record["min"] <= record["median"] <= record["max"] or record["madn"] < 0:
        raise ValueError(f"{label}: invalid extrema, median or MADN")
    for key in ("population", "normalized", "band_lo", "band_hi", "edges"):
        if not isinstance(record.get(key), (list, tuple)):
            raise ValueError(f"{label}: expected a list of {key}")
    counts = record["population"]
    n, below, above = (record.get(key) for key in ("n", "bottoming", "topping"))
    if (not all(type(v) is int and v >= 0 for v in (n, below, above, *counts))
            or n < MIN_SAMPLES or below + above > n):
        raise ValueError(f"{label}: invalid sample counts")
    mode = record.get("mode")
    collapsed = mode == "collapsed"
    should_collapse = spec == SPEC_VERSION and record["madn"] == 0
    if mode not in ("normal", "collapsed") or collapsed != should_collapse:
        raise ValueError(f"{label}: inconsistent mode and MADN")
    edges = record["edges"]
    if (collapsed != (len(counts) == 0)
            or len(edges) != (0 if collapsed else len(counts) + 1)
            or any(not _finite(x) for x in edges)
            or any(a >= b for a, b in zip(edges, edges[1:]))
            or any(len(record[k]) != len(counts) for k in ("normalized", "band_lo", "band_hi"))):
        raise ValueError(f"{label}: inconsistent mode or band arrays")
    if spec == OFFSET_SPEC_VERSION:
        if len(edges) != 7 or edges[3] != 0:
            raise ValueError(f"{label}: expected three offsets on each side of zero")
        limits = _sample_limits(record["median"], np.asarray(edges, dtype=float))
        if (not np.array_equal(record.get("band_limits"), limits)
                or record["lower"] != limits[0] or record["upper"] != limits[-1]):
            raise ValueError(f"{label}: band limits disagree with the offsets")
    if not collapsed and below + sum(counts) + above != n:
        raise ValueError(f"{label}: population and tail counts must sum to n")
    for count, share, low, high in zip(counts, record["normalized"],
                                       record["band_lo"], record["band_hi"]):
        if not _finite(share) or not math.isclose(share * n, count):
            raise ValueError(f"{label}: normalized share disagrees with count")
        if count and not (_finite(low) and _finite(high) and record["min"] <= low <= high <= record["max"]):
            raise ValueError(f"{label}: occupied bands require observed endpoints")
        if not count and (low is not None or high is not None):
            raise ValueError(f"{label}: empty bands have no observed endpoints")


def as_fleet(data: Mapping, *, band_offsets=None) -> Mapping:
    """Accept raw samples or validate an existing fleet without rebuilding it.

    The caller may select a subset of columns and retain the complete pooled
    reference. Each distribution pins the schema and display versions (§2).
    """
    if not isinstance(data, Mapping) or not isinstance(data.get("global"), Mapping):
        return build_fleet(data, band_offsets=band_offsets)
    if band_offsets is not None:
        raise ValueError("band_offsets requires raw samples, not a saved fleet summary")
    spec = OFFSET_SPEC_VERSION if data.get("spec_version") == OFFSET_SPEC_VERSION else SPEC_VERSION
    # Version 1.4 has the same summary fields and carpet counts as 1.5.
    # Preserve the input edition and reject mixed or unknown versions.
    display = data["global"].get("display_version")
    if display not in ("1.4", DISPLAY_VERSION):
        raise ValueError(f"Pooled: unsupported display_version {display!r}")
    _check_versions(data, "fleet", spec, display, optional=spec == SPEC_VERSION)
    _check_summary(data["global"], "Pooled", spec, display)
    devices = data.get("devices")
    if not isinstance(devices, (list, tuple)) or not devices:
        raise ValueError("Expected at least one device")
    for record in devices:
        if not isinstance(record, Mapping) or "label" not in record:
            raise ValueError("Each device needs a label")
        _check_summary(record, record["label"], spec, display)
        if spec == OFFSET_SPEC_VERSION and record["edges"] != data["global"]["edges"]:
            raise ValueError(f"{record['label']}: offsets must match the pooled offsets")
    if display != DISPLAY_VERSION:
        warnings.warn(f"Saved display version {display} uses triangles. This renderer uses "
                      f"version {DISPLAY_VERSION} without triangles.", UserWarning, stacklevel=2)
    return data


def _clip_scale(pooled):
    return (abs(pooled["median"]) or pooled["madn"] or
            max(abs(pooled["min"]), abs(pooled["max"])))


def _resolve_clip(pooled, clip_multiple=None, roof=None):
    """Keep a typed limit exact. (roof / scale) * scale can exclude a tie."""
    scale = _clip_scale(pooled)
    if roof is not None:
        if clip_multiple is not None:
            raise ValueError("Specify either roof or clip_multiple")
        if isinstance(roof, bool) or not _finite(roof) or roof <= 0:
            raise ValueError("roof must be positive and finite")
        limit = float(roof)
        multiple = limit / scale if scale else 3
    else:
        multiple = 3 if clip_multiple is None else clip_multiple
        limit = None
    if not _finite(multiple) or multiple <= 0:
        raise ValueError("clip_multiple must be positive and finite")
    if limit is None:
        limit = multiple * scale
    low, high = pooled["min"], pooled["max"]
    if low == high:
        # Use a symmetric non-data viewport around a constant distribution.
        span = max(1.0, abs(low) * 0.05)
        return multiple, (low - span, high + span)
    limits = max(low, -limit), min(high, limit)
    if limits[0] >= limits[1]:
        raise ValueError("The roof or clip_multiple leaves no visible range")
    return multiple, limits


def fleet_limits(pooled: Mapping, clip_multiple: float | None = None, *,
                 roof: float | None = None) -> tuple[float, float]:
    """Return paired display limits (§7). Pass a multiplier (default 3) or a
    positive roof in sample units. Each side stops at its observed extreme.
    """
    return _resolve_clip(pooled, clip_multiple, roof)[1]


def _band_name(record, index, unit=""):
    a, b = record["edges"][index:index + 2]
    if record.get("edge_unit") == "sample":
        start, end, side = (abs(b), abs(a), "below") if b <= 0 else (a, b, "above")
        distance = f"{_offset_label(start)} to {_offset_label(end)} {unit}".rstrip()
        return f"{distance} {side} median"
    return f"{a:g} to {b:g} MADN"


def fleet_table(payload: Mapping, *, band_offsets=None, unit="") -> list[dict]:
    """Return counts and percentages for static figures (§4.2), low to high.

    Only the partition is included. Display carpets overlap these counts
    and appear separately in the heat map CSV. A missing observed
    endpoint is None. The payload has no measurement for the inner end of a tail.
    Supply band_offsets only with raw samples. The optional unit labels
    distances from the median without converting them.
    """
    fleet = as_fleet(payload, band_offsets=band_offsets)
    rows = []
    for record in [*fleet["devices"], fleet["global"]]:
        label = "Pooled" if record is fleet["global"] else record["label"]
        n = record["n"]

        def add(region, count, low, high, share=None):
            percentage = 100 * (count / n if share is None else share)
            rows.append(dict(object=label, region=region, count=count, total=n,
                             percentage=percentage, low=low, high=high))

        below, above = record["bottoming"], record["topping"]
        add("seat pad", below, record["min"] if below else None, None)
        if record["mode"] == "collapsed":
            add("median", n - below - above, record["median"], record["median"])
        else:
            for k, count in enumerate(record["population"]):
                add(_band_name(record, k, unit), count, record["band_lo"][k],
                    record["band_hi"][k], record["normalized"][k])
        add("topping", above, None, record["max"] if above else None)
    return rows
