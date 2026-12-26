"""Six intervals defined by signed distances from the sample median."""

import json

import numpy as np
import pytest

from swi_iceberg import (
    IcebergFeed, IcebergPipeline, build_fleet, build_iceberg, fleet_table,
    global_zone_index, to_ascii, to_json, to_raster,
)


OFFSETS = (-5, -2, -1, 1, 3, 10)


def test_offsets_include_both_outer_limits_and_assign_ties_to_the_higher_band():
    values = [4, 5, 7, 8, 9, 10, 11, 13, 19, 20, 21] * 10
    glyph = build_iceberg(values, band_offsets=OFFSETS)

    assert (glyph.median, glyph.lower, glyph.upper) == (10, 5, 20)
    assert glyph.madn == build_iceberg(values).madn
    assert glyph.edge_unit == "sample"
    np.testing.assert_array_equal(glyph.edges, [-5, -2, -1, 0, 1, 3, 10])
    np.testing.assert_array_equal(glyph.population, [20, 10, 10, 10, 10, 30])
    np.testing.assert_array_equal(glyph.band_lo, [5, 8, 9, 10, 11, 13])
    np.testing.assert_array_equal(glyph.band_hi, [7, 8, 9, 10, 11, 20])
    assert glyph.bottoming == glyph.topping == 10


@pytest.mark.parametrize("offsets", [
    [], OFFSETS[:-1], (*OFFSETS, 12), [OFFSETS], (-5, -2, 0, 1, 3, 10),
    (-5, -2, -1, -0.5, 1, 3), (-2, -1, 1, 2, 3, 4), (-5, -1, -2, 1, 3, 10),
    (-5, -2, -1, 1, 1, 10), (-5, -2, -1, 1, 3, np.inf),
    (-5, -2, -1, np.nan, 3, 10), (-5, -2, -1, True, 3, 10), list(map(str, OFFSETS)),
])
def test_offsets_need_three_distinct_finite_numbers_on_each_side(offsets):
    with pytest.raises(ValueError, match="band_offsets"):
        build_iceberg([1] * 100, band_offsets=offsets)


@pytest.mark.parametrize("other", [dict(resolution=0.5), dict(z_min=-4), dict(z_max=5)])
def test_offsets_cannot_override_explicit_madn_settings(other):
    with pytest.raises(ValueError, match="band_offsets"):
        build_iceberg(np.arange(100), band_offsets=OFFSETS, **other)


def test_limits_must_remain_distinct_when_added_to_the_median():
    with pytest.raises(ValueError, match="band_offsets"):
        build_iceberg([1e20] * 100, band_offsets=OFFSETS)


@pytest.mark.parametrize("invalid", [np.inf, -np.inf, np.nan])
def test_invalid_measurements_cannot_enter_a_tail_or_the_denominator(invalid):
    with pytest.raises(ValueError, match="finite observations"):
        build_iceberg([0] * 99 + [invalid], band_offsets=OFFSETS)


def test_zero_mad_keeps_explicit_bands_and_decimal_limits_in_sample_units():
    offsets = np.array([-1, -0.5, -0.1, 0.1, 0.5, 1])
    glyph = build_iceberg([8, 9, 9.9] + [10] * 94 + [10.1, 11, 12], band_offsets=offsets)
    record = json.loads(json.dumps(to_json(glyph), allow_nan=False))
    assert record["madn"] == 0 and record["mode"] == "normal"
    assert record["population"] == [1, 0, 1, 94, 1, 1]
    assert record["bottoming"] == record["topping"] == 1
    assert record["band_lo"] == record["band_hi"] == [9, None, 9.9, 10, 10.1, 11]
    assert record["spec_version"] == "1.2" and record["edge_unit"] == "sample"
    assert record["edges"] == [-1, -0.5, -0.1, 0, 0.1, 0.5, 1]
    assert record["resolution"] is record["z_min"] is record["z_max"] is None
    for profile in ("width", "colour"):
        text = to_ascii(glyph, profile=profile)
        assert "offsets from median" in text and "[+0.5,+1]" in text
        assert to_raster(glyph, 60, 8, profile=profile).shape[:2] == (60, 8)


def test_decimal_limits_match_recorded_values_without_rounding_nearby_samples():
    offsets = (-1, -0.5, -0.25, 0.5, 1, 2)
    values = [np.nextafter(0.578, 0), 0.578, 0.828] + [1.078] * 96 + [3.078, np.nextafter(3.078, 4)]
    glyph = build_iceberg(values, band_offsets=offsets)
    assert glyph.population.tolist() == [1, 1, 1, 96, 0, 1]
    assert glyph.topping == 1
    assert to_json(glyph)["band_limits"] == [0.078, 0.578, 0.828, 1.078, 1.578, 2.078, 3.078]
    assert global_zone_index(0.578, 1.078, 0, band_offsets=offsets) == 1


def test_midpoint_of_two_decimal_readings_keeps_boundary_ties():
    offsets = (-0.15, -0.10, -0.05, 0.05, 0.10, 0.15)
    values = [0.1, 0.2] * 50
    feed = IcebergFeed(band_offsets=offsets)
    feed.feed_batch(values)
    assert feed.median == 0.15
    for glyph in (feed.glyph(), build_iceberg(values, band_offsets=offsets)):
        assert glyph.median == feed.median
        assert glyph.population.tolist() == [0, 0, 50, 0, 50, 0]


def test_distinct_offsets_remain_distinguishable_in_text_and_table():
    offsets = (-5, -2, -1, 1.000001, 1.000002, 1.000003)
    values = [10] * 100
    glyph = build_iceberg(values, band_offsets=offsets)
    assert "[+1.000001,+1.000002)" in to_ascii(glyph)
    rows = fleet_table({"A": values}, band_offsets=offsets)
    assert rows[5]["region"] == "1.000001 to 1.000002 above median"


def test_fleet_uses_each_median_and_recounts_the_pooled_samples():
    data = {"A": [10] * 100, "B": [20] * 100}
    fleet = build_fleet(data, band_offsets=OFFSETS)
    saved = json.loads(json.dumps(fleet, allow_nan=False))
    a, b = saved["devices"]
    pooled = saved["global"]
    for record in (saved, a, b, pooled):
        assert record["spec_version"] == "1.2" and record["edge_unit"] == "sample"
    assert (a["lower"], b["lower"], pooled["lower"]) == (5, 15, 10)
    assert (a["upper"], b["upper"], pooled["upper"]) == (20, 30, 25)
    assert a["population"] == b["population"] == [0, 0, 0, 100, 0, 0]
    assert pooled["population"] == [100, 0, 0, 0, 0, 100]
    rows = fleet_table(saved)
    assert rows == fleet_table(data, band_offsets=OFFSETS)
    assert rows[-2] == dict(object="Pooled", region="3 to 10 above median",
                            count=100, total=200, percentage=50, low=20, high=20)
    with pytest.raises(ValueError, match="raw samples"):
        fleet_table(saved, band_offsets=OFFSETS)


@pytest.mark.parametrize("change", [
    {"edge_unit": "madn"}, {"spec_version": "1.1"}, {"resolution": 1},
    {"edges": [-5, -2, -1, 0, 1, 4, 10]}, {"lower": 0}, {"band_limits": None},
    {"band_limits": [5, 8, 9, 10, 11, 14, 20]},
])
def test_saved_fleet_rejects_inconsistent_offset_metadata(change):
    saved = build_fleet({"A": [10] * 100}, band_offsets=OFFSETS)
    saved["devices"][0].update(change)
    with pytest.raises(ValueError, match="A:"):
        fleet_table(saved)


def test_zone_lookup_uses_the_pooled_offsets_even_without_spread():
    readings = [4, 5, 8, 9, 10, 11, 13, 20, 21]
    assert [global_zone_index(x, 10, 0, band_offsets=OFFSETS) for x in readings] == [
        None, 0, 1, 2, 3, 4, 5, 5, None,
    ]


@pytest.mark.parametrize("factory", [IcebergFeed, IcebergPipeline])
def test_stream_reuses_the_offsets_and_recentres_on_the_current_median(factory):
    with pytest.raises(ValueError, match="band_offsets"):
        factory(band_offsets=[-1, 1])
    offsets = list(OFFSETS)
    stream = factory(band_offsets=offsets)
    offsets[0] = -100

    def add(values):
        if isinstance(stream, IcebergFeed):
            stream.feed_batch(values)
        else:
            stream.submit(values)
            stream.flush()

    add([10] * 100)
    assert stream.glyph().lower == 5
    add([20] * 100)
    assert stream.glyph().lower == 10
    np.testing.assert_array_equal(stream.glyph().population, [100, 0, 0, 0, 0, 100])
    stream.reset()
    add([-1] * 100)
    assert stream.glyph().lower == -6
