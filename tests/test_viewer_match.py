"""Compare Matplotlib's interactive view with the published SVG drawing module."""
from pathlib import Path
from xml.etree import ElementTree
import json
import shutil
import subprocess

import numpy as np
import pytest

pytest.importorskip("matplotlib").use("Agg")
from matplotlib import pyplot as plt
from matplotlib.backend_bases import KeyEvent, MouseEvent
from matplotlib.colors import to_hex

from swi_iceberg import build_fleet, plot_fleet

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs" / "fleet"


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


def fleet(plant="100MW"):
    return json.loads((DATA / f"{plant}.json").read_text(encoding="utf-8"))


def event(ax, name, x=.5, y=.5, **kwargs):
    canvas = ax.figure.canvas
    canvas.callbacks.process(name, MouseEvent(name, canvas, *ax.transAxes.transform((x, y)), **kwargs))


def click(widget, fraction=.5):
    for name in ("button_press_event", "button_release_event"):
        event(widget.ax, name, fraction, button=1)


def test_controls_update_one_view_without_recomputing_or_losing_zoom():
    saved = {}
    data = fleet()
    plot = plot_fleet(data, interactive=True, settings=saved, view_id="test")
    panel = plot.interaction.controls
    plot.figure.canvas.draw()
    assert plot.slot_px == 16
    assert plot.ax.bbox.width == pytest.approx(48 * 16)
    assert plot.ax.bbox.height == pytest.approx(380)
    assert plot.interaction.reading.get_window_extent().x1 < plot.ax.bbox.x0
    event(plot.ax, "scroll_event", .4, .25, step=1)
    event(plot.ax, "scroll_event", .4, .25, step=1, key="shift")
    x, y = plot.ax.get_xlim(), plot.ax.get_ylim()
    assert np.ptp(y) == pytest.approx(np.ptp(plot.limits)/1.2)
    assert np.ptp(x) == pytest.approx(plot.object_width/1.25)
    assert y[0]+.25*np.ptp(y) == pytest.approx(plot.limits[0]+.25*np.ptp(plot.limits))
    click(panel.measure, .7)
    value = y[0] + .7*np.ptp(y)
    assert plot.interaction.measure_value == pytest.approx(value)
    click(panel.buttons["colour"])
    click(panel.buttons["max"])
    click(panel.buttons["only"])
    click(panel.buttons["measure"])
    assert plot.data is data and plot.profile == "colour"
    assert list(plot.curves) == ["max"] and all(r.pooled for r in plot.regions)
    np.testing.assert_allclose(plot.ax.get_xlim(), x)
    np.testing.assert_allclose(plot.ax.get_ylim(), y)
    assert not plot.interaction.measure_visible
    click(panel.clip, 2/7)
    assert plot.clip_multiple == 5
    assert plot.ax.get_ylim() == plot.limits
    assert plot.interaction.measure_value == pytest.approx(value)
    restored = plot_fleet(data, interactive=True, settings=json.loads(json.dumps(saved)), view_id="test")
    assert list(restored.curves) == ["max"] and all(r.pooled for r in restored.regions)
    assert restored.profile == "colour" and restored.clip_multiple == 5
    assert not restored.interaction.measure_visible
    assert restored.interaction.measure_value == pytest.approx(value)
    np.testing.assert_allclose(restored.ax.get_xlim(), x)
    click(panel.buttons["reset"])
    assert plot.ax.get_xlim() == (0, plot.plot_width)
    plot.interaction.disconnect()
    assert plot.figure.axes == [plot.ax] and not plot.figure.texts


def test_hover_uses_slot_width_and_preserves_gaps_and_reading():
    plot = plot_fleet(fleet(), interactive=True)
    plot.figure.canvas.draw()
    inspect = plot.interaction
    cap = next(r for r in plot.regions if r.label == ".2" and r.name == "upper tail")
    box = cap.artist.get_window_extent()
    x = plot.ax.bbox.x0 + 1
    assert x < box.x0
    def hover(y):
        canvas = plot.figure.canvas
        canvas.callbacks.process("motion_notify_event", MouseEvent("motion_notify_event", canvas, x, y))
        return inspect.tooltip.get_text() if inspect.tooltip.get_visible() else ""
    tip = hover(box.y0 + 2)
    assert "94 of 493 samples (19.07%)" in tip
    assert f"Above {cap.record['upper']:.3f} ms" in tip
    assert not hover(box.y0 - 8)
    band = next(r for r in plot.regions if r.label == ".2" and r.index == 5)
    assert "322.757–328.218 ms" in hover(band.artist.get_window_extent().y0 + 1)
    def labels():
        return [t.get_text() for t in plot.ax.get_yticklabels()]
    assert "186.76" in labels()
    inspect.set_measure(plot.data["global"]["median"])
    assert "186.76" not in labels()
    inspect.set_measure(300)
    assert "186.76" in labels()


def test_tooltip_slider_saves_zero_and_restores_automatic_precision_per_view():
    data, settings = fleet(), {}
    plot = plot_fleet(data, interactive=True, settings=settings, view_id="a")
    plot.figure.canvas.draw()
    slider = plot.interaction.controls.decimals
    assert slider.valtext.get_text() == "Auto"
    click(slider, 5/7)
    assert plot.tooltip_decimals == 4 and slider.valtext.get_text() == "4"
    band = next(r for r in plot.regions if r.label == ".2" and r.index == 5)
    x, y = band.artist.get_window_extent().get_points().mean(axis=0)
    canvas = plot.figure.canvas
    canvas.callbacks.process("motion_notify_event", MouseEvent("motion_notify_event", canvas, x, y))
    tip = plot.interaction.tooltip.get_text()
    assert "Band 322.7570–328.2180 ms" in tip and "Pointer 325.4875 ms" in tip
    click(slider, 1/7)
    plot.set_profile("colour")
    assert slider.valtext.get_text() == "0"
    other = plot_fleet(data, interactive=True, settings=settings, view_id="b")
    assert other.tooltip_decimals is None
    restored = plot_fleet(data, interactive=True, settings=settings, view_id="a")
    assert restored.tooltip_decimals == 0
    restored.set_tooltip_decimals(None)
    assert restored.interaction.controls.decimals.valtext.get_text() == "Auto"
    assert settings["a"]["tooltip_decimals"] is None


def test_supplied_palette_and_axes_take_precedence():
    fig, ax = plt.subplots()
    plot = plot_fleet(fleet(), ax=ax, interactive=True, profile="colour",
                      palette=[(10, 20, 30)]*2, slot_px=23, clip_multiple=4)
    assert plot.interaction.controls is None and fig.axes == [ax]
    assert plot.slot_px == 23 and plot.clip_multiple == 4
    assert all(to_hex(r.artist.get_facecolor()) == "#0a141e" for r in plot.regions)


@pytest.mark.skipif(not shutil.which("node") or not (DATA / "devices-svg.mjs").exists(),
                    reason="The browser comparison runs in the repository with Node.js")
@pytest.mark.parametrize("name,slot,clip", [("100MW", 16, 3), ("250MW", 12, 5), ("signed offsets", 70, 3)])
@pytest.mark.parametrize("profile", ["width", "colour"])
def test_svg_and_matplotlib_regions(name, slot, clip, profile):
    if name == "signed offsets":
        # With a median of 10, only 2 and 10 readings cross the display limits
        # (-30, 30). The caps still show all 10 below 5 and all 30 above 17.
        values = [-60]*2 + [4]*8 + [10]*60 + [20]*20 + [60]*10
        samples = {str(i): values for i in range(10)}
        data = build_fleet(samples, band_offsets=(-5, -2, -1, 1, 3, 7))
    else:
        data = fleet(name)
        samples = json.loads((DATA.parent / "samples" / f"{name}.json").read_text())
    plot = plot_fleet(data, samples=samples, interactive=True, profile=profile, clip_multiple=clip)
    plot.figure.canvas.draw()
    code = """
      import {renderDevices, M_TOP} from './docs/fleet/devices-svg.mjs';
      import {readFileSync} from 'node:fs';
      const [data, opts] = JSON.parse(readFileSync(0, 'utf8'));
      console.log(JSON.stringify([M_TOP,renderDevices(data, opts)]));
    """
    opts = dict(samples=samples, ultraCompact=True, ultraSlot=slot, clipMultiple=clip, interactive=True,
                profile=profile, compactLabels=True, externalLegend=True,
                measureValue=plot.interaction.measure_value)
    top, svg = json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", code], cwd=ROOT,
        input=json.dumps([data, opts]), text=True))
    elements = list(ElementTree.fromstring(svg).iter())
    if name == "100MW":
        assert "50199.73" in [r.text for r in elements]
        assert "50199.73" in [t.get_text() for t in plot.ax.texts]
        assert "301.53" not in [r.text for r in elements]
        assert "301.53" not in [t.get_text() for t in plot.ax.get_yticklabels()]
    targets = {(r.get("data-device"), r.get("data-region")): r
               for r in elements if "data-device" in r.attrib}
    if name == "signed offsets":
        for edge, key, count in [("roof", "topping", 10), ("basement", "bottoming", 2)]:
            carpet, cap = targets["0", edge], targets["0", key]
            width = 64 * count / 60 if profile == "width" else 64
            assert float(carpet.get("width")) == pytest.approx(width)
            assert float(carpet.get("height")) == 8 and float(cap.get("height")) == 4
            assert carpet.get("data-share") != cap.get("data-share")
            assert f"{count} of 100 samples ({count}.00%)" in carpet.get("aria-label")
            assert float(carpet.get("data-share")) == count / 100
    assert plot.slot_px == slot
    for region in plot.regions:
        if region.pooled and profile == "width":
            continue
        key = str(region.index)
        if region.index is None:
            key = {"upper tail": "topping", "lower tail": "bottoming",
                   "roof carpet": "roof",
                   "basement carpet": "basement"}[region.name]
        target = targets.pop((region.label, key))
        assert float(target.get("data-share")) == pytest.approx(region.count/region.total)
        rgb = target.get("fill")
        if rgb.startswith("rgb("):
            rgb = "#" + bytes(map(int, rgb[4:-1].split(","))).hex()
        assert to_hex(region.artist.get_facecolor()) == rgb
        box = region.artist.get_tightbbox()
        assert box.x0 == pytest.approx(float(target.get("x")))
        assert box.width == pytest.approx(float(target.get("width")))
        # The SVG rounds subpixel bands up to one screen pixel.
        assert plot.ax.bbox.y1 - box.y1 == pytest.approx(float(target.get("y")) - top, abs=1)
        assert box.height == pytest.approx(float(target.get("height")), abs=1)
    assert not targets


def test_continuous_slider_and_exact_roof_share_a_limit_but_not_the_measurement():
    saved = {}
    samples = json.loads((ROOT / "docs/samples/100MW.json").read_text())
    opts = dict(interactive=True, settings=saved, view_id="100MW")
    plot = plot_fleet(samples, **opts)
    control = plot.interaction.controls
    plot.interaction.set_measure(351.25)
    assert control.clip.valstep is None
    control.clip.set_val(5.25)
    assert plot.limits == (1.142, 5.25 * 186.764)
    # Real key events must edit the field. A zero normally resets both axes.
    plot.ax.set_xlim(12, 160)
    click(control.roof)
    canvas = plot.figure.canvas
    for key in ["end", *(["backspace"] * len(control.roof.text)), *"1000", "enter"]:
        canvas.callbacks.process("key_press_event", KeyEvent("key_press_event", canvas, key))
    control.roof.stop_typing()
    np.testing.assert_allclose(plot.ax.get_xlim(), (12, 160))
    assert plot.limits == (1.142, 1000)
    assert control.clip.val == pytest.approx(1000 / 186.764)
    assert plot.interaction.measure_value == 351.25
    assert next(r for r in plot.regions if r.label == ".15" and r.name == "roof carpet").count == 49
    plot.set_profile("colour")
    assert control.roof.text == "1000"
    for invalid in ("", "-1", "zero", "nan", "inf", "1"):
        control.roof.set_val(invalid)
        assert plot.limits == (1.142, 1000)
        assert control.roof.text == "1000"
    restored = plot_fleet(samples, **opts)
    assert restored.limits == (1.142, 1000)
    assert restored.interaction.measure_value == 351.25
    restored.interaction.controls.clip.set_val(4.125)
    assert plot_fleet(samples, **opts).limits == (1.142, 4.125 * 186.764)
    assert plot_fleet(samples, roof=500, **opts).limits == (1.142, 500)


def test_explicit_roof_preserves_exact_ties_and_cannot_be_combined_with_multiplier():
    # Dividing by 49 and multiplying back would put the equal samples outside.
    data = {"A": [-1] * 10 + [1] * 10 + [49] * 80}
    assert (1 / 49) * 49 < 1
    plot = plot_fleet(data, roof=1)
    assert plot.limits == (-1, 1)
    assert plot._carpets[0] == (0, 80)
    plot.set_roof(2)
    assert plot.limits == (-1, 2)
    plot.set_clip_multiple(3)
    assert plot.limits == (-1, 49)
    with pytest.raises(ValueError, match="clip_multiple"):
        plot_fleet(data, roof=1, clip_multiple=3)
    for bad in (0, -1, True, float("inf"), float("nan")):
        with pytest.raises(ValueError, match="roof"):
            plot.set_roof(bad)
    assert plot.limits == (-1, 49)
