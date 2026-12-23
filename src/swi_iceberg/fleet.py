"""Build or read complete fleet summaries for the visual specification."""

from __future__ import annotations

import math
from collections.abc import Mapping
from numbers import Real

import numpy as np

from .core import MIN_SAMPLES, InsufficientDataError, build_iceberg
from .render import DISPLAY_VERSION, SPEC_VERSION, to_json


def _summary(values):
    glyph = build_iceberg(values)
    return to_json(glyph, data_min=values.min(), data_max=values.max())


def build_fleet(data: Mapping) -> dict:
    """Summarize a mapping of object labels to one-dimensional samples in order.

    Each series needs at least MIN_SAMPLES finite observations in the same units.
    The pooled distribution uses every observation, including both tails.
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
        devices.append(dict(_summary(values), label=str(label)))

    pooled = _summary(np.concatenate(arrays))
    return {
        "resolution": pooled["resolution"], "z_min": pooled["z_min"], "z_max": pooled["z_max"],
        "display_version": DISPLAY_VERSION, "global": pooled, "devices": devices,
    }


def _check_versions(record, label, *, optional=False):
    for key, expected in (("spec_version", SPEC_VERSION), ("display_version", DISPLAY_VERSION)):
        if optional and key not in record:
            continue
        if record.get(key) != expected:
            raise ValueError(f"{label}: expected {key} {expected}, got {record.get(key)!r}")


def _finite(value):
    return isinstance(value, Real) and math.isfinite(value)


def _check_summary(record, label):
    """Reject incompatible or incomplete summaries before drawing any marks."""
    _check_versions(record, label)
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
    if mode not in ("normal", "collapsed") or collapsed != (record["madn"] == 0):
        raise ValueError(f"{label}: inconsistent mode and MADN")
    edges = record["edges"]
    if (collapsed != (len(counts) == 0)
            or len(edges) != (0 if collapsed else len(counts) + 1)
            or any(not _finite(x) for x in edges)
            or any(a >= b for a, b in zip(edges, edges[1:]))
            or any(len(record[k]) != len(counts) for k in ("normalized", "band_lo", "band_hi"))):
        raise ValueError(f"{label}: inconsistent mode or band arrays")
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


def as_fleet(data: Mapping) -> Mapping:
    """Accept raw samples or validate an existing fleet without rebuilding it.

    The caller may select a subset of columns and retain the complete pooled
    reference. Each distribution pins the schema and display versions (§2).
    """
    if not isinstance(data, Mapping) or not isinstance(data.get("global"), Mapping):
        return build_fleet(data)
    _check_versions(data, "fleet", optional=True)
    _check_summary(data["global"], "Pooled")
    devices = data.get("devices")
    if not isinstance(devices, (list, tuple)) or not devices:
        raise ValueError("Expected at least one device")
    for record in devices:
        if not isinstance(record, Mapping) or "label" not in record:
            raise ValueError("Each device needs a label")
        _check_summary(record, record["label"])
    return data


def fleet_limits(pooled: Mapping, clip_multiple: float = 3) -> tuple[float, float]:
    """Return the shared basement and roof from the pooled summary (§7)."""
    if not _finite(clip_multiple) or clip_multiple <= 0:
        raise ValueError("clip_multiple must be positive and finite")
    low, high = pooled["min"], pooled["max"]
    if low == high:
        # Use a symmetric non-data viewport around a constant distribution.
        span = max(1.0, abs(low) * 0.05)
        return low - span, high + span
    scale = abs(pooled["median"]) or pooled["madn"] or max(abs(low), abs(high))
    limit = clip_multiple * scale
    basement, roof = max(low, -limit), min(high, limit)
    if basement >= roof:
        raise ValueError("clip_multiple leaves no visible range")
    return basement, roof


def fleet_table(payload: Mapping) -> list[dict]:
    """Return counts and percentages for static figures (§4.2), low to high.

    Each tail appears once, even when a carpet repeats it. A missing observed
    endpoint is None. The payload has no measurement for the inner end of a tail.
    """
    fleet = as_fleet(payload)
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
                a, b = record["edges"][k:k + 2]
                add(f"{a:g} to {b:g} MADN", count, record["band_lo"][k],
                    record["band_hi"][k], record["normalized"][k])
        add("topping", above, None, record["max"] if above else None)
    return rows
