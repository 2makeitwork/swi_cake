"""Exercise Matplotlib's real event bindings without opening a GUI window."""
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
    plot = plot_fleet({"A": np.arange(100), "B": np.arange(120)}, interactive=True, **kwargs)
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
    plot = plot_fleet({"A": samples}, profile="colour", interactive=True)
    plot.figure.canvas.draw()
    for name in ("0 to 1 MADN", "roof continuation of upper tail"):
        region = next(r for r in plot.regions if r.label == "A" and r.name == name)
        centre = region.artist.get_window_extent().get_points().mean(axis=0)
        mouse(plot, "motion_notify_event", centre)
        assert plot.interaction.tooltip.get_visible()
        assert f"A · {name}" in plot.interaction.tooltip.get_text()
