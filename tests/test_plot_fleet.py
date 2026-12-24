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
    plot = plot_fleet(fleet("100MW"), profile=profile, slot_px=25)
    plot.figure.canvas.draw()
    np.testing.assert_allclose(plot.ax.get_ylim(), [1.142, 560.292])
    a, b = regions(plot, ".2"), regions(plot, ".15")
    # .15 exceeds the fleet roof but has no topping. Its maximum stays visible.
    roof = "roof continuation of upper tail"
    assert roof not in b and "upper tail" not in b
    assert readings(plot).count("1188.52") == 1
    assert_labels_fit(plot.figure)
    cap = a["upper tail"]
    assert (cap.count, cap.total, a[roof].count) == (94, 493, 94)
    assert cap.artist.get_width() == pytest.approx(a[roof].artist.get_width())
    assert cap.artist.get_facecolor() == a[roof].artist.get_facecolor()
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


def test_basement_carpet_requires_a_seat_pad_and_a_breach():
    empty = plot_fleet(fleet("overshoot"))
    assert not any("basement" in r.name for r in empty.regions)
    assert sum(v.startswith("-0.8") for v in readings(empty)) == 8
    data = fleet("signed")
    full = plot_fleet(data)
    assert regions(full, "C10")["basement continuation of lower tail"].count == 87
    expanded = plot_fleet(data, clip_multiple=10)
    assert not any("basement" in r.name for r in expanded.regions)


def test_zero_mad_has_no_body_or_tail_caps():
    fig, ax = plt.subplots()
    plot = plot_fleet({"zero": np.zeros(100)}, ax=ax)
    assert plot.figure is fig and plot.ax is ax
    assert not plot.regions
    lower, upper = ax.get_ylim()
    assert lower == -upper < 0
    assert any(line.get_linestyle() == "-" and np.all(np.asarray(line.get_ydata()) == 0)
               for line in ax.lines)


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
