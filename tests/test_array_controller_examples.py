"""Cross-check the offline examples with the anonymised latency samples."""
import csv
import gzip
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from swi_iceberg import build_iceberg, to_json


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CSV = "figures/swi_iceberg_display_profiles.csv"
HISTOGRAM = "figures/swi_iceberg_confirmation_times.svg"


def payload(filename):
    return json.loads((DOCS / "fleet" / filename).read_text(encoding="utf-8"))


def confirmation_times():
    with gzip.open(ROOT / "examples/array_controller_confirmation_times_us.json.gz", "rt") as source:
        return {label: np.asarray(values) for label, values in json.load(source).items()}


def test_rebuild_recorded_examples_table_and_histogram(tmp_path):
    subprocess.run([sys.executable, "examples/array_controllers.py", str(tmp_path)],
                   cwd=ROOT, check=True)
    files = {path.relative_to(DOCS) for path in (DOCS / "fleet").rglob("*.json")}
    # The viewer also serves two independent summary files from the paper.
    paper = {Path("fleet/100MW.json"), Path("fleet/250MW.json")}
    generated = {path.relative_to(tmp_path) for path in tmp_path.rglob("*.json")}
    assert generated.isdisjoint(paper) and generated | paper == files
    for path in [*generated, Path(CSV), Path(HISTOGRAM)]:
        assert (tmp_path / path).read_bytes() == (DOCS / path).read_bytes(), path


def test_plant_examples_contain_only_fleet_and_device_summaries():
    fields = set("""
        band_hi band_lo bottoming display_version edges lower madn max median min mode
        n normalized population resolution spec_version topping upper value z_max z_min
    """.split())
    for mw, site, count, total in [(100, "section", 48, 23705), (250, "plant", 72, 371650)]:
        fleet = payload(f"{mw}MW.json")
        assert set(fleet) == {"description", "devices", "global", "display_version",
                              "resolution", "z_max", "z_min"}
        assert fleet["description"] == f"{mw} MW PV {site} · Latency (ms)"
        devices = fleet["devices"]
        assert len(devices) == len({d["label"] for d in devices}) == count
        assert sum(d["n"] for d in devices) == fleet["global"]["n"] == total
        assert set(fleet["global"]) == fields
        for d in devices:
            assert set(d) == fields | {"label", "description"}
            assert d["label"].startswith(".") and d["label"][1:].isdigit()
            assert d["description"] == "Device " + d["label"]
        for d in [*devices, fleet["global"]]:
            assert len(d["population"]) == 6
            assert d["bottoming"] + sum(d["population"]) + d["topping"] == d["n"]
            np.testing.assert_allclose(d["normalized"], np.array(d["population"]) / d["n"])


def test_capture_and_pooled_references():
    raw = confirmation_times()
    assert list(raw) == [f"C{i:02d}" for i in range(1, 73)]
    full = payload("array_controllers.json")
    six = payload("devices.json")
    for fleet, count, median, tail in ((full, 371650, 0.856, 97564), (six, 30994, 0.877, 7598)):
        samples = np.concatenate([raw[d["label"]] for d in fleet["devices"]]) / 1000
        assert (len(samples), np.median(samples)) == (count, median)
        assert fleet["global"] == to_json(build_iceberg(samples),
                                           data_min=samples.min(), data_max=samples.max())
        assert fleet["global"]["topping"] == tail
    assert np.count_nonzero(np.concatenate(list(raw.values())) == 0) == 41
    assert np.count_nonzero(raw["C64"] > 2631) == 1455
    assert np.count_nonzero(raw["C19"] > 2631) == 1628
    assert np.count_nonzero(raw["C64"] > 10000) == 64
    assert np.count_nonzero(raw["C19"] > 10000) == 98
    known = {d["label"]: d for d in full["devices"]}
    for example in [six, *(payload("fleets/" + f["file"]) for f in payload("fleets/index.json"))]:
        for device in example["devices"]:
            assert device == known[device["label"]]


def test_shared_and_individual_cutoffs():
    raw = confirmation_times()
    cutoff = 10 * np.median(raw["C19"])
    assert cutoff == 11545
    assert sorted(raw["C19"][raw["C19"] >= cutoff]) == [11754, 11781, 11986]
    counts = [np.count_nonzero(t >= cutoff) for t in raw.values()]
    assert (sum(counts), np.count_nonzero(counts)) == (58, 27)
    assert min(np.count_nonzero(t >= 10 * np.median(t)) for t in raw.values()) == 3
    assert raw["C18"].max() == max(t.max() for t in raw.values()) == 12262


def test_offset_example_uses_the_same_six_controllers_and_ms_limits():
    raw = confirmation_times()
    original, offsets = payload("devices.json"), payload("band-offsets.json")
    devices = {d["label"]: d for d in offsets["devices"]}
    assert list(devices) == [d["label"] for d in original["devices"]]
    assert devices["C19"]["population"] == [1654, 692, 212, 405, 282, 550]
    assert devices["C19"]["bottoming"] == 11 and devices["C19"]["topping"] == 1332
    assert offsets["global"]["median"] == original["global"]["median"] == 0.877
    series = [raw[k] for k in devices]
    for values, record in zip([*series, np.concatenate(series)],
                              [*devices.values(), offsets["global"]], strict=True):
        # Check the offsets directly in the recording's integer microseconds.
        limits = np.median(values) + np.array([-1000, -500, -250, 0, 500, 1000, 2000])
        counts, _ = np.histogram(values, bins=limits)
        assert record["population"] == counts.tolist()
        assert record["topping"] == np.count_nonzero(values > limits[-1])
        assert record["bottoming"] == np.count_nonzero(values < limits[0])


def test_individual_replies_match_the_original_controller_and_group():
    raw = confirmation_times()
    cutoff = int(10 * np.median(raw["C19"]))
    files = ["array_controllers.json", "devices.json", "devices300.json",
             *("fleets/" + f["file"] for f in payload("fleets/index.json"))]
    blocks = {f"{name}/{i:02d}": block for name in raw
              for i, block in enumerate(np.array_split(raw[name], 50), 1)}
    for filename in files:
        data = payload(filename)
        source = blocks if filename == "devices300.json" else raw
        expected = {}
        for device in data["devices"]:
            name = device["label"]
            values = sorted(int(t) for t in source[name] if t >= cutoff)
            if values:
                expected[name] = values
        assert data["long_replies"] == {
            "cutoff_us": cutoff, "reference": "C19", "times_us": expected,
        }, filename
    for filename in ("signed.json", "overshoot.json"):
        assert "long_replies" not in payload(filename)


def test_full_histogram_includes_the_second_peak():
    raw = confirmation_times()
    times = np.concatenate(list(raw.values()))
    assert np.count_nonzero((times >= 7000) & (times < 10000)) == 71
    assert np.count_nonzero(times >= 10000) == 4901
    bins, _ = np.histogram(times, bins=np.arange(0, 12501, 100))
    assert (bins.argmax(), bins.max()) == (4, 71110)
    assert (100 + bins[100:].argmax(), bins[100:].max()) == (104, 1695)
    for values in raw.values():
        counts = np.bincount(values // 100)
        assert counts.argmax() < 10
        assert 100 <= 70 + counts[70:].argmax() < 110


def test_c64_confirmation_times_in_command_order():
    times = confirmation_times()["C64"] / 1000
    upper = build_iceberg(times).upper
    above = times > upper
    assert (len(times), np.median(times), round(times.mean(), 3), times.max()) == (
        5168, 0.633, 1.737, 11.211)
    assert above.sum() == above[:-2].sum() == 1773
    assert np.count_nonzero(above[:-2] & above[2:]) == 172


def test_histograms_and_percentages():
    fleet = payload("array_controllers.json")
    raw = confirmation_times()
    with (DOCS / CSV).open(encoding="utf-8") as table:
        rows = list(csv.DictReader(table))
    for row, mark in zip(rows, [*fleet["devices"], fleet["global"]], strict=True):
        assert row["array_controller"] == mark.get("label", "Pooled")
        counts = [mark["bottoming"], *mark["population"], mark["topping"]]
        assert sum(counts) == mark["n"] == int(row["n"])
        roof, above, share = (row.pop(k) for k in ("roof_ms", "above_roof_count", "above_roof_percent"))
        if "label" in mark:
            expected = np.count_nonzero(raw[mark["label"]] > 4280)
            assert float(roof) == 4.28 and int(above) == expected
            assert float(share) == round(100*expected/mark["n"], 4)
        else:
            assert (roof, above, share) == ("", "", "")
        assert [int(v) for k, v in row.items() if k.endswith("_count")] == counts
        assert [float(v) for k, v in row.items() if k.endswith("_percent")] == [
            round(100 * n / mark["n"], 4) for n in counts]
        if "hist" in mark:
            assert sum(mark["hist"]["counts"]) == sum(mark["population"])
            values = raw[mark["label"]]
            median = np.median(values)
            upper = median + 3 * 1.4826 * np.median(np.abs(values - median))
            assert np.isclose(upper / 1000, mark["upper"])
            assert np.count_nonzero(values > upper) == mark["topping"]


def test_derived_examples_keep_sequence_and_units():
    raw = confirmation_times()
    six = payload("devices.json")
    groups = payload("devices300.json")
    assert groups["global"] == six["global"]
    assert len(groups["devices"]) == 300
    changes = []
    for i, device in enumerate(six["devices"]):
        key = device["label"]
        values = raw[key]
        changes.append(np.diff(values))
        start = 0
        for j, group in enumerate(groups["devices"][50*i:50*i + 50], 1):
            assert group["label"] == f"{key}/{j:02d}"
            end = start + group["n"]
            assert np.median(values[start:end] / 1000) == group["median"]
            start = end
        assert start == len(values)

    delta = np.concatenate(changes)
    assert (len(delta), np.median(delta)) == (30988, -168)
    centred = (delta + 168) / 1000
    assert payload("signed.json")["global"] == to_json(
        build_iceberg(centred), data_min=centred.min(), data_max=centred.max())
    offsets = payload("overshoot.json")
    limit = 3 * offsets["global"]["median"]
    assert limit == 0.246
    assert [d["label"] for d in offsets["devices"] if d["median"] > limit] == ["C19"]
