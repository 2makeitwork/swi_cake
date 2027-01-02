"""Check the visible marks against the public fleet examples and visual spec."""
import csv
import json
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("matplotlib").use("Agg")
from matplotlib import pyplot as plt
from matplotlib.text import Text

from swi_iceberg import plot_fleet


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


def fleet(name):
    return json.loads((Path(__file__).parents[1] / "docs" / "fleet" / f"{name}.json")
                      .read_text(encoding="utf-8"))


def observations(name):
    return json.loads((Path(__file__).parents[1] / "docs" / "samples" / f"{name}.json").read_text())


def regions(plot, label):
    return {r.name: r for r in plot.regions if r.label == label}


def readings(plot):
    return [t.get_text().replace(",", "").replace("−", "-") for t in plot.ax.texts]


def assert_labels_fit(figure):
    labels = [(t.get_text(), t.get_window_extent()) for t in figure.findobj(Text)
              if t.get_text() and t.get_visible()]
    for name, box in labels:
        assert all(figure.bbox.contains(x, y) for x, y in box.get_points()), name
    for (a, first), (b, second) in combinations(labels, 2):
        assert not first.overlaps(second), (a, b)


def test_width_profile_uses_observed_endpoints_and_the_complete_fleet_axis():
    data = fleet("250MW")
    plot = plot_fleet(data, clip_multiple=5)
    assert plot.profile == "width"
    np.testing.assert_allclose(plot.ax.get_ylim(), [0, 4.28])
    band = regions(plot, ".21")["-2 to -1 MADN"]
    assert (band.count, band.total) == (15, 5138)
    assert band.artist.get_y() == pytest.approx(.002)
    assert band.artist.get_height() == pytest.approx(.197)
    assert "-3 to -2 MADN" not in regions(plot, ".21")
    # The faint bar near .40 is the pooled lower mid band, not a device.
    pooled = regions(plot, "Pooled")["-2 to -1 MADN"]
    assert (pooled.count, pooled.total) == (731, 371650)
    assert pooled.artist.get_y() == 0
    assert pooled.artist.get_height() == pytest.approx(.157)
    # This boundary is close to zero. Keep the tick even if the label is hidden.
    assert np.any(np.isclose(plot.ax.get_yticks(), .1576954))


@pytest.mark.parametrize("profile", ["width", "colour"])
def test_distinct_roof_and_device_boundary(profile):
    plot = plot_fleet(fleet("100MW"), samples=observations("100MW"), profile=profile, slot_px=25)
    plot.figure.canvas.draw()
    np.testing.assert_allclose(plot.ax.get_ylim(), [1.142, 560.292])
    a, b = regions(plot, ".2"), regions(plot, ".15")
    # .15 exceeds the fleet roof but has no topping. Its maximum stays visible.
    roof = "roof carpet"
    assert b[roof].count == 181 and "upper tail" not in b
    assert readings(plot).count("1188.52") == 1
    assert_labels_fit(plot.figure)
    cap = a["upper tail"]
    assert (cap.count, cap.total, a[roof].count) == (94, 493, 90)
    if profile == "width":
        assert cap.artist.get_width() / a[roof].artist.get_width() == pytest.approx(94 / 90)
    else:
        assert cap.artist.get_facecolor() != a[roof].artist.get_facecolor()
    height = cap.artist.get_window_extent().height
    pooled = regions(plot, "Pooled")["upper tail"]
    assert pooled.artist.get_window_extent().height == pytest.approx(height)
    if profile == "width":
        ratio = cap.artist.get_width() / b["-1 to 0 MADN"].artist.get_width()
        assert ratio == pytest.approx((94 / 493) / (242 / 494))
    else:
        widths = [r.artist.get_width() for r in plot.regions]
        np.testing.assert_allclose(widths, widths[0])
        assert pooled.artist.get_x() > max(r.artist.get_x() for r in plot.regions if not r.pooled)
    plot.ax.set_ylim(300, 420)
    plot.figure.canvas.draw()
    assert regions(plot, ".2")["upper tail"].artist.get_window_extent().height == pytest.approx(height)


def test_curves_follow_object_order_above_and_below_the_limits():
    data = fleet("overshoot")
    plot = plot_fleet(data, curves=("median", "max", "min"), curves_only=True)
    np.testing.assert_allclose(plot.ax.get_ylim(), [-.246, .246])
    assert all(r.pooled for r in plot.regions)
    for stat in ("median", "max", "min"):
        xy = plot.curves[stat].get_path().vertices
        # C19's median rises to .2985, beyond the .246 roof, before dropping at C20.
        np.testing.assert_allclose(xy[::2, 1], [d[stat] for d in data["devices"]])
        np.testing.assert_allclose(xy[1::2, 0], xy[2::2, 0])
        np.testing.assert_allclose(xy[1::2, 1], xy[:-1:2, 1])
    assert plot.curves["median"].get_tightbbox().ymax > plot.ax.bbox.ymax
    assert readings(plot).count("11.13") == 1


def test_median_dots_follow_zoom_and_panning_stays_within_the_clip():
    plot = plot_fleet(fleet("overshoot"), curves="median")
    dots = next(line for line in plot.ax.lines if line.get_marker() == "o")
    plot.ax.set_ylim(-.05, .05)
    medians = plot.curves["median"].get_ydata()
    np.testing.assert_allclose(dots.get_ydata(), medians[np.abs(medians) > .05])
    plot.ax.set_ylim(-5, 5)
    np.testing.assert_allclose(plot.ax.get_ylim(), plot.limits)
    np.testing.assert_allclose(dots.get_ydata(), [.2985])


def test_carpet_across_a_band_with_no_seat_pad_and_ties(tmp_path):
    values = [-4]*11 + [-3]*8 + [1]*75 + [3]*5 + [3.0000000001]
    plot = plot_fleet({"X": values}, profile="colour", band_offsets=(-8,-2,-1,1,2,8))
    marks = regions(plot, "X")
    assert "lower tail" not in marks and "upper tail" not in marks
    assert marks["basement carpet"].count == 11 and marks["roof carpet"].count == 1
    plot.savefig(tmp_path / "shares.svg")
    with (tmp_path / "shares.csv").open(encoding="utf-8") as stream:
        rows = [r for r in csv.DictReader(stream) if r["comparison"]]
    assert [(r["object"], r["comparison"], float(r["limit"]), int(r["count"])) for r in rows] == [
        ("X", "<", -3, 11), ("X", ">", 3, 1)]
    plot.set_clip_multiple(4)
    assert not any("carpet" in r.name for r in plot.regions)


def test_summary_only_marks_unknown_shares_and_retains_extremes():
    summary = fleet("100MW")
    plot = plot_fleet(summary)
    assert "roof carpet" not in regions(plot, ".15")
    assert any("share unavailable" in s for s in readings(plot))
    assert "1188.52" in readings(plot)
    with pytest.raises(ValueError, match="do not match"):
        plot_fleet(summary, samples={".2": [0] * 493})


def test_collapsed_column_above_roof_sets_width_scale():
    data = {"small": [1]*300, "large": [5]*100}
    plot = plot_fleet(data, slot_px=60)
    assert regions(plot, "large")["roof carpet"].artist.get_width() == 54
    assert plot.data["devices"][1]["topping"] == 0
    plot.set_bands(band_offsets=(-3,-2,-1,1,2,3))
    assert regions(plot, "large")["roof carpet"].count == 100
    plot.set_clip_multiple(5)
    assert not any("carpet" in r.name for r in plot.regions)


def test_zero_mad_has_no_body_or_tail_caps():
    fig, ax = plt.subplots()
    plot = plot_fleet({"zero": np.zeros(100)}, ax=ax)
    assert plot.figure is fig and plot.ax is ax
    assert not plot.regions
    lower, upper = ax.get_ylim()
    assert lower == -upper < 0
    assert any(line.get_linestyle() == "-" and np.all(np.asarray(line.get_ydata()) == 0)
               for line in ax.lines)


def test_sample_offsets_survive_profile_switch_and_csv_export(tmp_path):
    data = {"A": [4, 5, 7, 8, 9, 10, 11, 13, 19, 20, 21] * 10}
    plot = plot_fleet(data, band_offsets=(-5, -2, -1, 1, 3, 10), unit="µs")
    saved = json.loads(json.dumps(plot.data))
    assert plot.limits == plot_fleet(data).limits == (4, 21)
    for profile in ("width", "colour"):
        plot.set_profile(profile)
        assert plot.data == saved
        np.testing.assert_array_equal(sorted(plot.ax.get_yticks()), [4, 5, 8, 9, 10, 11, 13, 20, 21])
        band = regions(plot, "A")["2 to 5 µs below median"]
        assert (band.count, band.artist.get_y(), band.artist.get_height()) == (20, 5, 2)
        assert regions(plot, "Pooled")["upper tail"].count == 10
    plot.savefig(tmp_path / "offsets.svg")
    with (tmp_path / "offsets.csv").open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert rows[6]["region"] == "3 to 10 µs above median" and rows[6]["count"] == "30"
    restored = plot_fleet(saved, unit="µs")
    assert restored.data is saved
    assert regions(restored, "A")["3 to 10 µs above median"].count == 30
    with pytest.raises(ValueError, match="raw samples"):
        plot_fleet(saved, band_offsets=(-5, -2, -1, 1, 3, 10))


def test_rendered_offset_carpets_scale_with_their_observed_shares():
    samples = {f"C{i:02}": v for i, v in enumerate(observations("250MW").values(), 1)}
    plot = plot_fleet(fleet("band-offsets"), samples=samples)
    plot.figure.canvas.draw()
    pixels = np.asarray(plot.figure.canvas.buffer_rgba())
    widths = []
    for label, share in [("C64", 1455 / 5168), ("C54", 1472 / 5180)]:
        carpet = regions(plot, label)["roof carpet"].artist
        box = carpet.get_window_extent()
        # Measure fractional coverage on white at the carpet's midline.
        row = pixels[-1 - round(box.y0 + box.height / 2), int(box.x0)-1:int(box.x1)+2, 1]
        painted = ((255.0 - row) / (255 * (1 - carpet.get_facecolor()[1]))).sum()
        expected = (plot.slot_px - 6) * share / (2235 / 5165)
        assert carpet.get_width() == pytest.approx(expected)
        assert painted == pytest.approx(box.width, abs=0.03)
        widths.append(painted)
    assert widths[0] < widths[1]


def test_small_positive_delays_are_distinct_from_zero():
    plot = plot_fleet({"A": np.linspace(.002, .1, 101)})
    plot.figure.canvas.draw()
    labels = [t.get_text().replace("−", "-") for t in plot.ax.get_yticklabels()]
    assert any("e-" in label.lower() and float(label) == .002 for label in labels)


def test_colour_uses_the_same_palette_and_exports_an_accessible_table(tmp_path):
    values = [-100] * 25 + [-12] * 25 + [12] * 25 + [100] * 25
    plot = plot_fleet({"A": values}, profile="colour", palette=[(250, 230, 140), (10, 50, 80)])
    # Every occupied region has share 25%, halfway along the square-root scale.
    assert len(plot.regions) == 8
    for region in plot.regions:
        np.testing.assert_allclose(region.artist.get_facecolor()[:3], np.array([130, 140, 110]) / 255)
    path = tmp_path / "fleet.svg"
    plot.savefig(path)
    assert "<svg" in path.read_text(encoding="utf-8")
    with path.with_suffix(".csv").open(encoding="utf-8", newline="") as source:
        rows = [r for r in csv.DictReader(source) if int(r["count"])]
    assert len(rows) == 8
    assert {r["object"] for r in rows} == {"A", "Pooled"}
    assert all(int(r["count"]) == 25 and float(r["percentage"]) == 25 for r in rows)

BAND_COLORS = ("#103050", "#124565", "#149985", "#823410", "#a84410", "#dc1250")


def test_band_colors_highlight_intervals_without_changing_the_heat_map(tmp_path):
    from matplotlib.colors import to_hex
    values = {"X": np.arange(201)}
    plot = plot_fleet(values, band_offsets=(-60, -40, -20, 5, 10, 60), band_colors=BAND_COLORS)
    def colors():
        return [to_hex(r.artist.get_facecolor()) for r in plot.regions if r.index is not None and not r.pooled]
    assert colors() == list(BAND_COLORS)
    plot.set_profile("colour")
    heat = colors()
    assert heat[0] == heat[1] and heat[0] != heat[3]
    plot.set_profile("width")
    assert colors() == list(BAND_COLORS)
    plot.savefig(tmp_path / "bands.svg")
    assert all(color in (tmp_path / "bands.svg").read_text() for color in BAND_COLORS)


def test_recount_from_original_samples_is_atomic_and_scoped_to_each_view():
    values = {"X": np.arange(201)}
    settings = {}
    plot = plot_fleet(values, settings=settings, view_id="one")
    baseline = plot.data
    plot.ax.set_ylim(25, 150)
    offsets = (-60, -40, -20, 5, 10, 60)
    plot.set_bands(band_offsets=offsets, band_colors=BAND_COLORS)
    assert plot.data["global"]["population"] == [20, 20, 20, 5, 5, 51]
    assert plot.data["devices"][0]["topping"] == 40
    assert plot.ax.get_ylim() == (25, 150)
    with pytest.raises(ValueError, match="band_offsets"):
        plot.set_bands(band_offsets=[-10] * 6, band_colors=None)
    with pytest.raises(ValueError, match="band_colors"):
        plot.set_bands(band_offsets=None, band_colors=["red"] * 5 + ["invalid"])
    restored = plot_fleet(values, settings=json.loads(json.dumps(settings)), view_id="one")
    assert restored.band_offsets == offsets and restored.band_colors == BAND_COLORS
    assert restored.data == plot.data
    assert plot_fleet(values, settings=settings, view_id="two").data == baseline
    plot.set_bands(band_offsets=None)
    assert plot.data == baseline and plot.band_colors == BAND_COLORS
    fixed = plot_fleet(baseline)
    fixed.set_bands(band_colors=BAND_COLORS)
    with pytest.raises(ValueError, match="raw samples"):
        fixed.set_bands(band_offsets=offsets)
    assert fixed.data == baseline


@pytest.mark.parametrize("profile", ["width", "colour"])
def test_no_triangle_covers_the_937_ms_sample(profile):
    from matplotlib.patches import Polygon
    plot = plot_fleet(observations("100MW"), roof=1000, profile=profile,
                      band_offsets=(-1000, -500, -100, 100, 500, 1000))
    marks = regions(plot, ".2")
    assert marks["roof carpet"].count == 88
    singleton = next(r for r in marks.values() if r.index == 5)
    assert singleton.count == 1
    assert singleton.artist.get_window_extent().y0 + .5 == pytest.approx(
        plot.ax.transData.transform((0, 937.383))[1])
    assert not any(isinstance(p, Polygon) for p in plot.ax.patches)
    assert not any(l.get_label() == "_limit_tick" for l in plot.ax.lines)


@pytest.mark.parametrize("only,available", [(True, True), (False, False), (False, True)])
@pytest.mark.parametrize("slot", [4, 24])
def test_limit_ticks_are_a_fallback_outside_the_plot(only, available, slot):
    from matplotlib.patches import Polygon
    signed = {"S" + str(i): [-8]*10 + [1]*80 + [8]*10 for i in range(6)}
    from swi_iceberg import build_fleet
    plot = plot_fleet(signed if available else build_fleet(signed), curves_only=only,
                      curves="median", slot_px=slot, roof=3)
    assert not any(isinstance(p, Polygon) for p in plot.ax.patches)
    ticks = [l for l in plot.ax.lines if l.get_label() == "_limit_tick"]
    assert len(ticks) == (8 if slot == 4 and (only or not available) else 0)
    for tick in ticks:
        box = tick.get_window_extent()
        assert box.ymin > plot.ax.bbox.ymax or box.ymax < plot.ax.bbox.ymin
        assert not tick.get_clip_on()
    assert readings(plot).count("?") == (12 if not only and not available else 0)
