"""The published values must reproduce the corresponding original fleet summaries."""
import json
from pathlib import Path

import pytest

from swi_iceberg import build_fleet

DEMO = Path(__file__).parents[1] / "docs" / "fleet"


@pytest.mark.parametrize("name", ["100MW", "250MW", "devices300", "signed", "overshoot"])
def test_sorted_ms_samples_match_original_labels_and_statistics(name):
    path = DEMO.parent / "samples" / f"{name}.json"
    if not path.exists() and not (DEMO / "index.html").exists():
        pytest.skip("Browser sample files are separate from the Python distribution")
    data = json.loads(path.read_text())
    original = json.loads((DEMO / f"{name}.json").read_text())
    assert list(data) == [d["label"] for d in original["devices"]]
    assert all(sorted(samples) == samples for samples in data.values())
    if name == "100MW":
        assert len(data) == 48 and sum(map(len, data.values())) == 23705
        assert all(k.startswith(".") and k[1:].isdigit() for k in data)
    rebuilt = build_fleet(data)
    for expected, actual in zip([original["global"], *original["devices"]],
                                [rebuilt["global"], *rebuilt["devices"]]):
        for key in ("n", "median", "min", "max", "madn", "population", "band_lo", "band_hi", "topping", "bottoming"):
            assert actual[key] == expected[key], (name, expected.get("label"), key)
