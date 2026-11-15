import pytest

from swi_iceberg import build_iceberg, to_ascii, to_json


@pytest.mark.parametrize(
    ("values", "topping", "bottoming"),
    [
        ([1.0] * 99 + [40.0], 1, 0),
        ([1.0] * 99 + [-38.0], 0, 1),
        ([1.0] * 100, 0, 0),
    ],
    ids=["upper-tail", "lower-tail", "identical"],
)
def test_zero_mad_retains_tail_counts(values, topping, bottoming):
    glyph = build_iceberg(values)
    payload = to_json(glyph)

    assert glyph.mode == payload["mode"] == "collapsed"
    assert glyph.median == glyph.value == payload["value"] == 1.0
    assert glyph.madn == 0.0
    assert glyph.lower == glyph.upper == 1.0
    assert glyph.population.size == glyph.edges.size == 0
    assert glyph.band_lo.size == glyph.band_hi.size == 0
    assert glyph.topping == payload["topping"] == topping
    assert glyph.bottoming == payload["bottoming"] == bottoming
    assert set(payload) == {
        "mode", "n", "median", "madn", "resolution", "z_min", "z_max",
        "lower", "upper", "edges", "population", "normalized", "band_lo",
        "band_hi", "topping", "bottoming", "value", "min", "max",
        "spec_version", "display_version",
    }
    assert "1.0 |" in to_ascii(glyph)
