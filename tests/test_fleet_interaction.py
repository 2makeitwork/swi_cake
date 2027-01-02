"""Exercise Matplotlib's real event bindings without opening a GUI window."""
import json
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("matplotlib").use("Agg")
from matplotlib import pyplot as plt
from matplotlib.backend_bases import KeyEvent, MouseEvent

from swi_iceberg import plot_fleet


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


def chart(**kwargs):
    plot = plot_fleet({"A": np.arange(100), "B": np.arange(120)}, **kwargs)
    plot.figure.canvas.draw()
    return plot


def key(plot, value):
    canvas = plot.figure.canvas
    x, y = plot.ax.transAxes.transform((0.5, 0.5))
    canvas.callbacks.process("key_press_event", KeyEvent("key_press_event", canvas, value, x, y))


def mouse(plot, name, xy, button=None):
    canvas = plot.figure.canvas
    canvas.callbacks.process(name, MouseEvent(name, canvas, *xy, button=button))


def test_pointer_and_keyboard_read_the_device_and_pooled_shares():
    plot = chart(profile="colour")
    controls = plot.interaction
    for name, total in (("A", 100), ("Pooled", 220)):
        band = next(r for r in plot.regions if r.label == name and r.index == 2)
        centre = band.artist.get_window_extent().get_points().mean(axis=0)
        mouse(plot, "motion_notify_event", centre)
        tip = controls.tooltip.get_text()
        assert controls.tooltip.get_visible()
        assert name in tip and band.name in tip and "z = " in tip
        assert f"{band.count} of {total} samples ({band.count/total:.2%})" in tip
        key(plot, "tab")
        key(plot, "shift+tab")
        assert controls.tooltip.get_text().splitlines()[:2] == tip.splitlines()[:2]
    key(plot, "escape")
    assert not controls.tooltip.get_visible()


def test_pointer_reports_distance_from_median_in_the_sample_unit():
    plot = chart(band_offsets=(-35, -15, -5, 10, 20, 40), unit="µs")
    band = next(r for r in plot.regions if r.label == "A" and r.index == 4)
    mouse(plot, "motion_notify_event", band.artist.get_window_extent().get_points().mean(axis=0))
    tip = plot.interaction.tooltip.get_text()
    assert "10 to 20 µs above median" in tip
    assert "Pointer " in tip and "µs from median" in tip and "z =" not in tip


def controller_samples():
    path = Path(__file__).parents[1] / "docs/samples/250MW.json"
    return {f"C{i:02}": v for i, v in enumerate(json.loads(path.read_text()).values(), 1)}


def test_offset_carpet_tooltip_follows_the_roof_even_when_the_cap_is_clipped():
    data = json.loads((Path(__file__).parents[1] / "docs/fleet/band-offsets.json").read_text())
    plot = plot_fleet(data, samples=controller_samples())
    for clip, count, limit in [(3, "1,628 of 5,138 samples (31.69%)", "2.631"),
                               (5, "693 of 5,138 samples (13.49%)", "4.385")]:
        plot.set_clip_multiple(clip)
        plot.figure.canvas.draw()
        regions = {r.name: r for r in plot.regions if r.label == "C19"}
        assert ("upper tail" in regions) == (clip == 5)
        carpet = regions["roof carpet"]
        if clip == 5:
            assert carpet.artist.get_width() < regions["upper tail"].artist.get_width()
            assert regions["upper tail"].count == 1332
        mouse(plot, "motion_notify_event", carpet.artist.get_window_extent().get_points().mean(axis=0))
        tip = plot.interaction.tooltip.get_text()
        assert plot.interaction.tooltip.get_visible() and count in tip
        assert f"Above roof {limit} ms" in tip and "Median 1.1545 ms" in tip


def test_tooltip_decimals_only_change_the_text_of_the_selected_measurements():
    data = json.loads((Path(__file__).parents[1] / "docs/fleet/band-offsets.json").read_text())
    plot = plot_fleet(data, samples=controller_samples(), tooltip_decimals=3)
    plot.figure.canvas.draw()
    carpet = next(r for r in plot.regions if r.label == "C19" and r.name.startswith("roof"))
    before = carpet.artist.get_window_extent().bounds
    mouse(plot, "motion_notify_event", carpet.artist.get_window_extent().get_points().mean(axis=0))
    assert plot.tooltip_decimals == 3
    for places, cutoff, median in [(3, "2.631", "1.155"), (0, "3", "1"),
                                   (6, "2.631000", "1.154500"), (None, "2.631", "1.1545")]:
        plot.set_tooltip_decimals(places)
        tip = plot.interaction.tooltip.get_text()
        assert f"Above roof {cutoff} ms" in tip and f"Median {median} ms" in tip
        assert "1,628 of 5,138 samples (31.69%)" in tip
        assert carpet.record["upper"] == 3.1545
        assert carpet.artist.get_window_extent().bounds == before
        assert plot.data is data


@pytest.mark.parametrize("places", [-1, 7, 1.5, True, "4"])
def test_tooltip_decimals_require_an_integer_from_zero_to_six(places):
    with pytest.raises(ValueError, match="tooltip_decimals"):
        chart(tooltip_decimals=places)


def test_profile_and_measurement_stay_with_their_view_and_source():
    settings = {"plant-A/delay": {"other": 9}}
    plot = chart(settings=settings, view_id="plant-A/delay")
    plot.ax.set_xlim(5, 120)
    plot.ax.set_ylim(10, 90)
    controls = plot.interaction
    controls.set_measure(30)
    key(plot, "+")
    key(plot, "t")
    assert plot.profile == "colour"
    assert plot.ax.get_ylim() == (10, 90)
    assert controls.measure_value == pytest.approx(30.8)
    key(plot, "m")
    assert not controls.line.get_visible()
    assert settings["plant-A/delay"]["other"] == 9
    other = chart(settings=settings, view_id="plant-B/delay")
    assert other.profile == "width"
    assert other.interaction.measure_visible
    restored = chart(settings=settings, view_id="plant-A/delay")
    assert restored.ax.get_xlim() == (5, 120)
    assert restored.ax.get_ylim() == (10, 90)
    assert restored.profile == "colour"
    assert restored.interaction.measure_value == pytest.approx(30.8)
    assert not restored.interaction.measure_visible
    key(restored, "m")
    key(restored, "-")
    assert restored.interaction.measure_value < 30.8


def test_drag_then_zoom_hides_line_but_reports_real_value():
    plot = chart()
    controls = plot.interaction
    controls.set_measure(40)
    x = sum(plot.ax.get_xlim()) / 2
    start, stop = plot.ax.transData.transform([(x, 40), (x, 60)])
    mouse(plot, "button_press_event", start, 1)
    mouse(plot, "motion_notify_event", stop, 1)
    mouse(plot, "button_release_event", stop, 1)
    assert controls.measure_value == pytest.approx(60, abs=0.5)
    plot.ax.set_ylim(0, 50)
    assert not controls.line.get_visible() and "above view" in controls.reading.get_text()
    plot.ax.set_ylim(70, 90)
    assert not controls.line.get_visible() and "below view" in controls.reading.get_text()
    plot.ax.set_ylim(40, 80)
    assert controls.line.get_visible()
    assert controls.measure_value == pytest.approx(60, abs=0.5)


def test_callbacks_do_not_accumulate_on_redraw_or_leak_to_other_axes():
    fig, (left, right) = plt.subplots(1, 2)
    with pytest.raises(ValueError, match="view_id"):
        chart(ax=left, settings={})
    a, b = chart(ax=left), chart(ax=right)
    for _ in range(3):
        key(a, "t")
    assert a.profile == "colour" and b.profile == "width"
    a.interaction.disconnect()
    key(a, "t")
    assert a.profile == "colour"


def test_pointer_can_reach_a_singleton_and_a_carpet_outside_the_axes():
    samples = [0] * 10 + [1] * 40 + [2] * 40 + [100] * 10
    plot = plot_fleet({"A": samples}, profile="colour")
    plot.figure.canvas.draw()
    for name in ("0 to 1 MADN", "roof carpet"):
        region = next(r for r in plot.regions if r.label == "A" and r.name == name)
        centre = region.artist.get_window_extent().get_points().mean(axis=0)
        mouse(plot, "motion_notify_event", centre)
        assert plot.interaction.tooltip.get_visible()
        assert f"A · {name}" in plot.interaction.tooltip.get_text()


def test_band_editor_applies_and_resets_six_intervals():
    def click_button(fig, name):
        button = next(ax for ax in fig.axes if any(t.get_text() == name for t in ax.texts))
        x, y = button.transAxes.transform((.5, .5))
        for event in ("button_press_event", "button_release_event"):
            fig.canvas.callbacks.process(event, MouseEvent(event, fig.canvas, x, y, button=1))

    plot = chart()
    original = plot.data
    click_button(plot.figure, "Edit bands")
    dialog = plt.gcf()
    assert dialog is not plot.figure
    click_button(dialog, "Custom")
    editor = plot.interaction.controls.editor
    for box, value in zip(editor.offsets, [-50, -15, -10, 10, 15, 50]):
        box.set_val(str(value))
    editor.colors[4].set_val("#405060")
    click_button(dialog, "Apply")
    assert plot.band_colors[4] == "#405060"
    assert plot.data["devices"][0]["population"] == [35, 5, 10, 10, 5, 35]
    click_button(dialog, "MADN")
    click_button(dialog, "Default colours")
    click_button(dialog, "Apply")
    assert plot.data == original and plot.band_colors[4] == "#ea580c"
    plot.interaction.disconnect()
    assert not plt.fignum_exists(dialog.number)


def test_plot_fleet_always_attaches_interaction_and_exports_only_chart(tmp_path):
    from inspect import signature
    from io import BytesIO
    assert "interactive" not in signature(plot_fleet).parameters
    plot = plot_fleet({"A": np.arange(120)}, roof=100)
    ctl = plot.interaction.controls
    assert ctl is not None and plot.interaction.line.get_visible()
    plot.interaction.set_measure(12.25)
    plot.ax.set_ylim(10, 80)
    plot.savefig(tmp_path / "plain.svg")
    svg = (tmp_path / "plain.svg").read_text()
    assert all(s not in svg for s in ("Edit bands", "Reset zoom", "Measuring line", "12.25"))
    assert plot.interaction.line.get_visible() and ctl.roof.ax.get_visible()
    assert plot.ax.get_ylim() == (10, 80)
    plot.set_profile("colour")
    stream = BytesIO()
    plot.savefig(stream, format="svg")
    assert b"Share of each device" in stream.getvalue() and b"Edit bands" not in stream.getvalue()
    assert not ctl.summary.get_visible()
    assert plot.interaction.measure_value == 12.25
