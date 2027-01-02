"""Fleet summaries, paired limits and equivalent text for static charts."""

import json
from pathlib import Path

import numpy as np
import pytest

from swi_iceberg import InsufficientDataError, build_iceberg, to_json
from swi_iceberg.fleet import as_fleet, build_fleet, fleet_limits, fleet_table


DATA = Path(__file__).resolve().parents[1] / "docs" / "fleet"


def test_raw_series_pool_every_sample_and_keep_order():
    samples = {"second": np.arange(-110, 10), "first": np.arange(200, 500)}
    payload = build_fleet(samples)
    assert [d["label"] for d in payload["devices"]] == list(samples)
    values = np.concatenate(list(samples.values()))
    expected = to_json(build_iceberg(values), data_min=-110, data_max=499)
    assert payload["global"] == expected
    assert json.loads(json.dumps(payload, allow_nan=False)) == payload
    assert as_fleet(samples) == payload


def test_saved_fleet_preserves_the_full_reference_for_a_subset(monkeypatch):
    payload = json.loads((DATA / "250MW.json").read_text())
    payload["devices"] = [next(d for d in payload["devices"] if d["label"] == ".21")]
    monkeypatch.setattr("swi_iceberg.fleet.build_iceberg", lambda _: pytest.fail("recomputed"))
    assert as_fleet(payload) is payload
    assert fleet_limits(payload["global"], 5) == (0.0, 4.28)
    rows = fleet_table(payload)
    lower_mid = next(r for r in rows if r["object"] == ".21" and r["region"] == "-2 to -1 MADN")
    assert (lower_mid["low"], lower_mid["high"]) == (0.002, 0.199)
    assert lower_mid["count"] == 15
    assert lower_mid["percentage"] == pytest.approx(100 * 15 / 5138)
    assert rows[-1]["object"] == "Pooled" and rows[-1]["total"] == 371650


def test_public_fleets_and_tails():
    for path in DATA.rglob("*.json"):
        if path.name == "index.json":
            continue
        payload = json.loads(path.read_text())
        assert as_fleet(payload) is payload
    payload = json.loads((DATA / "100MW.json").read_text())
    assert fleet_limits(payload["global"]) == pytest.approx((1.142, 560.292))
    rows = fleet_table(payload)
    assert len(rows) == 8 * 49
    tops = {r["object"]: r for r in rows if r["region"] == "topping"}
    assert tops[".2"]["count"] == 94 and tops[".2"]["total"] == 493
    assert tops[".2"]["high"] == 50199.725
    assert tops[".15"]["count"] == 0 and tops[".15"]["high"] is None


@pytest.mark.parametrize("key", ["spec_version", "display_version"])
@pytest.mark.parametrize("where", ["root", "global", "device"])
def test_versions_checked_at_each_level(where, key):
    data = build_fleet({"A": np.arange(100)})
    record = {"root": data, "global": data["global"], "device": data["devices"][0]}[where]
    record[key] = "unknown"
    with pytest.raises(ValueError, match=key):
        as_fleet(data)


@pytest.mark.parametrize("values", [np.ones((10, 10)), [np.nan] * 100, [np.inf] * 100, 5])
def test_raw_samples_must_be_finite_vectors(values):
    with pytest.raises(ValueError, match="bad"):
        build_fleet({"bad": values})


def test_missing_samples_and_incomplete_summaries():
    with pytest.raises(ValueError):
        build_fleet({})
    with pytest.raises(InsufficientDataError, match="short"):
        build_fleet({"short": np.arange(99)})
    data = build_fleet({"A": np.arange(100)})
    data["devices"][0]["max"] = None
    with pytest.raises(ValueError, match="max"):
        as_fleet(data)
    data["devices"][0]["max"] = 99
    data["global"]["topping"] += 1
    with pytest.raises(ValueError, match="sum"):
        as_fleet(data)


def test_paired_clip_uses_signed_extrema_and_madn_fallbacks():
    pooled = {"min": -11, "max": 5, "median": -2, "madn": 1.5}
    assert fleet_limits(pooled) == (-6, 5)
    assert fleet_limits(pooled, 2) == (-4, 4)
    assert fleet_limits(dict(pooled, median=0)) == (-4.5, 4.5)
    assert fleet_limits(dict(pooled, median=0, madn=0)) == (-11, 5)
    for bad in (0, -1, float("inf"), float("nan")):
        with pytest.raises(ValueError, match="clip_multiple"):
            fleet_limits(pooled, bad)


def test_collapsed_population_and_constant_viewport():
    data = build_fleet({"A": [-4] + [0] * 98 + [9]})
    assert fleet_limits(data["global"]) == (-4, 9)
    rows = fleet_table(data)
    assert [r["count"] for r in rows] == [1, 98, 1] * 2
    assert rows[1]["low"] == rows[1]["high"] == 0
    for constant in (-100, 0, 2):
        pooled = build_fleet({"A": [constant] * 100})["global"]
        low, high = fleet_limits(pooled)
        assert low < constant < high and (low + high) / 2 == constant


def test_v14_input_retains_its_edition_and_warns_once():
    data = build_fleet({"A": np.arange(100)})
    for record in [data, data["global"], *data["devices"]]:
        record["display_version"] = "1.4"
    with pytest.warns(UserWarning, match="1.4.*1.5") as reports:
        assert as_fleet(data) is data
    assert len(reports) == 1 and data["global"]["display_version"] == "1.4"
    data["devices"][0]["display_version"] = "1.5"
    with pytest.raises(ValueError, match="display_version"):
        as_fleet(data)
