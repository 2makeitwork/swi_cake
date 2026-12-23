"""Matplotlib fleet plots from the swi_iceberg statistical handoff (visual v1.3.3)."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from .fleet import as_fleet, fleet_limits, fleet_table
from .render import _check_profile, _checked_palette, _share_colour

if TYPE_CHECKING:
    from matplotlib.patches import Rectangle

BANDS = ("#166534", "#15803d", "#65a30d", "#ca8a04", "#ea580c", "#dc2626")
CURVES = {"median": "#0284c7", "max": "#dc2626", "min": "#16a34a"}
TAILS = {"topping": "#7f1d1d", "bottoming": "#14532d"}
INK, BORDER, GRID = "#0f172a", "#94a3b8", "#e2e8f0"
EPSILON = 1e-9


def format_value(value):
    """Use scientific notation for small nonzero values (§13)."""
    if not value:
        return "0.00"
    if abs(value) < 0.005:
        return f"{value:.2e}"
    with localcontext() as ctx:
        ctx.rounding = ROUND_HALF_UP
        return f"{Decimal(str(value)):,.2f}"


@dataclass
class Region:
    """A displayed band, cap or continuation and its original denominator."""
    label: str
    name: str
    count: int
    total: int
    record: dict
    pooled: bool
    artist: Rectangle
    index: int | None


def _largest_share(records):
    return max(max(*d["normalized"], d["topping"]/d["n"], d["bottoming"]/d["n"])
               for d in records)


def plot_fleet(data, *, profile=None, palette=None, clip_multiple=3, curves=(),
               curves_only=False, slot_px=None, unit="ms", ax=None, decorate=True,
               interactive=False, settings=None, view_id=None):
    """Plot ordered samples or a fleet JSON payload on one shared value axis.

    Each entry in a raw mapping is a label and at least 100 observations.
    Use profile="width" (default) or "colour". The latter accepts light-to-dark
    RGB triples. curves selects "median", "max" and/or "min". curves_only
    defaults to all three curves when no selection is supplied. slot_px sets
    the nominal width per object. Pass a dedicated Matplotlib Axes to embed
    the plot, and decorate=False if supplying labels and legends externally.

    Set interactive=True for keyboard and pointer controls. Pass a mutable
    settings mapping and a unique view_id for each measurement source/view.
    The returned FleetPlot exposes ax, figure, regions, curves, set_profile()
    and savefig(). Saving a colour chart also writes its CSV of sample shares.
    """
    try:
        from matplotlib import pyplot as plt
    except ImportError as exc:
        raise ImportError("Install plotting support with pip install 'swi_iceberg[plot]'") from exc

    fleet = as_fleet(data)
    if interactive:
        from ._interaction import FleetInteraction, saved_profile
        if settings is not None and not view_id:
            raise ValueError("Set a distinct view_id when supplying settings")
        if profile is None:
            profile = saved_profile(settings, view_id)
    if profile is None:
        profile = "width"
    _check_profile(profile)
    palette = _checked_palette(palette)
    limits = fleet_limits(fleet["global"], clip_multiple)
    curves = (curves,) if isinstance(curves, str) else tuple(dict.fromkeys(curves))
    if set(curves) - CURVES.keys():
        raise ValueError("Choose curves from 'median', 'max', 'min'")
    if curves_only and not curves:
        curves = tuple(CURVES)
    count = len(fleet["devices"])
    if slot_px is None:
        slot_px = min(70, max(16, 950 // count))
    if not math.isfinite(slot_px) or slot_px <= 0:
        raise ValueError("slot_px must be positive and finite")
    auto_layout = ax is None
    if auto_layout:
        # Reserve space for the labels outside the numeric domain. Switching
        # profiles reuses the same figure, data, and device order.
        width = max(510, count * slot_px + max(slot_px, 56))
        dpi = plt.rcParams["figure.dpi"]
        fig = plt.figure(figsize=((width + 155)/dpi, 642/dpi), dpi=dpi)
        ax = fig.add_axes([124/(width+155), 108/642, width/(width+155), 380/642])
    elif getattr(ax, "_swi_iceberg", None) is not None:
        previous = ax._swi_iceberg
        if previous.interaction is not None:
            previous.interaction.disconnect()
        ax.clear()
    plot = FleetPlot(fleet, ax, limits, slot_px, profile, palette, curves,
                     curves_only, unit, decorate, auto_layout)
    if interactive:
        plot.interaction = FleetInteraction(plot, settings, view_id)
    ax._swi_iceberg = plot  # Canvas event callbacks are weak references.
    return plot


class FleetPlot:
    """A fleet and its Matplotlib artists. No statistics change on redraw."""

    def __init__(self, fleet, ax, limits, slot, profile, palette, curves,
                 curves_only, unit, decorate, auto_layout):
        self.data = fleet
        self.ax, self.figure = ax, ax.figure
        self.limits, self.slot_px = limits, slot
        self.unit, self.profile, self.palette = unit, profile, palette
        self._stats, self._only, self._decorate = curves, curves_only, decorate
        self._layout = ax.get_position().frozen() if auto_layout else None
        self._devices, self._pooled = fleet["devices"], fleet["global"]
        self._max_share = _largest_share(self._devices)
        self._pooled_share = _largest_share([self._pooled])
        self._pt = 72 / self.figure.dpi
        self.interaction = None
        self._draw()

    def set_profile(self, profile):
        """Redraw the existing summaries, preserving the current view."""
        _check_profile(profile)
        if self.profile == profile:
            return
        xlim, ylim = self.ax.get_xlim(), self.ax.get_ylim()
        full_x = np.allclose(xlim, (0, self.plot_width))
        self.profile = profile
        self.ax.clear()
        self._draw()
        if not full_x:
            self.ax.set_xlim(xlim)
        self.ax.set_ylim(ylim)
        if self.interaction is not None:
            self.interaction.refresh()
        self.figure.canvas.draw_idle()

    def savefig(self, path, **kwargs):
        """Save with Figure.savefig and include equivalent text for a heat map."""
        path = Path(path)
        self.figure.savefig(path, **kwargs)
        if self.profile == "colour":
            rows = fleet_table(self.data)
            with path.with_suffix(".csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)

    def _draw(self):
        ax, slot = self.ax, self.slot_px
        self.regions, self.curves = [], {}
        self._colour = self.profile == "colour"
        self._max_width = max(1, slot - (min(6, math.ceil(slot/8)) if self._colour else 6))
        self.centres = slot * (np.arange(len(self._devices)) + .5)
        self.object_width = len(self._devices) * slot
        self.plot_width = self.object_width + (max(56, slot) if self._colour else 0)
        self.pooled_x = (self.plot_width + (self.object_width if self._colour else 0)) / 2
        if self._layout is not None:
            # Keep all devices in the same positions when Pooled appears.
            box = self._layout
            fraction = self.plot_width / (self.object_width + max(56, slot))
            ax.set_position([box.x0, box.y0, box.width*fraction, box.height])
        ax.set_xlim(0, self.plot_width)
        ax.set_ylim(*self.limits)
        ax.set_autoscale_on(False)
        ax.grid(False)
        ax.set_facecolor("white")
        self._glyph(self._pooled, self.pooled_x, pooled=True)
        self._axis()
        previous = None
        for x, d in zip(self.centres, self._devices):
            if not self._only:
                self._glyph(d, x)
            self._breach(d, x, previous, upper=True)
            self._breach(d, x, previous, upper=False)
            previous = d["median"]
        self._draw_curves()
        if self._decorate:
            self._labels()
        else:
            ax.tick_params(axis="both", bottom=False, labelbottom=False, left=False, labelleft=False)
        ax.callbacks.connect("ylim_changed", self._update_limits)

    def _axis(self):
        ax, g = self.ax, self._pooled
        low, high = self.limits
        for name, spine in ax.spines.items():
            breach = ((name == "top" and g["max"] > high + EPSILON) or
                      (name == "bottom" and g["min"] < low - EPSILON))
            spine.set_color(CURVES["max"] if breach else BORDER)
            spine.set_linewidth(self._pt * (2.5 if breach else 1))
            spine.set_zorder(2)
        m = g["median"]
        # The limits have priority, followed by the pooled median and edges.
        self._ticks = [low, high]
        if low < m < high:
            self._ticks.append(m)
        for k in g["edges"]:
            t = m + k * g["madn"]
            if k and low < t < high:
                self._ticks.append(t)
                ax.axhline(t, color=GRID, lw=self._pt, zorder=1)
        ax.axhline(m, color=INK, lw=self._pt, linestyle=(0, (6, 4)), alpha=.55, zorder=5)
        ax.set_yticks(self._ticks)
        self._tick_labels()
        ax.tick_params(axis="both", labelsize=9, colors="#475569", length=3)

    def _tick_labels(self):
        ax = self.ax
        used, labels = [], []
        lo, hi = sorted(ax.get_ylim())
        scale = ax.bbox.height / (hi-lo)
        for t in self._ticks:
            if not lo <= t <= hi or any(abs(t-v)*scale < 14 for v in used):
                labels.append("")
            else:
                used.append(t)
                prefix = "Pooled " if t == self._pooled["median"] else ""
                labels.append(prefix + format_value(t))
        ax.set_yticklabels(labels)

    def _update_limits(self, ax):
        # A pan may move the window, but never past the paired clip (§7).
        lo, hi = sorted(ax.get_ylim())
        bottom, top = self.limits
        span = min(hi-lo, top-bottom)
        if lo < bottom or hi > top:
            lo = max(bottom, min(lo, top-span))
            hi = lo + span
            ax.set_ylim(lo, hi, emit=False)
        if "median" in self.curves:
            values = self.curves["median"].get_ydata()
            outside = (values < lo) | (values > hi)
            self._median_dots.set_data(self.centres[outside], values[outside])
        # Caps have a fixed display height, but their boundaries use data units.
        for r in self.regions:
            if r.name in ("upper tail", "lower tail"):
                boundary = r.record[r.name.split()[0]]
                r.artist.set_visible(lo <= boundary <= hi)
        self._tick_labels()

    def _style(self, d, key, pooled):
        band = isinstance(key, int)
        share = d["normalized"][key] if band else d[key] / d["n"]
        if self._colour:
            return self._max_width, _share_colour(share, self.palette)/255, 1
        colour = BANDS[key % len(BANDS)] if band else TAILS[key]
        if pooled:
            return max(2, .92*self.object_width*share/self._pooled_share), colour, .13 if band else .10
        return max(1, self._max_width*share/self._max_share), colour, 1

    def _fixed_y(self, anchor, *, at_edge=False):
        """Keep x in column units and y in display pixels relative to a value."""
        from matplotlib.transforms import Affine2D, ScaledTranslation, blended_transform_factory
        ax = self.ax
        base = ax.transAxes if at_edge else ax.transData
        pixels = Affine2D().scale(self._pt/72) + self.figure.dpi_scale_trans
        return blended_transform_factory(ax.transData, pixels + ScaledTranslation(0, anchor, base))

    def _region(self, d, x, key, y, height, *, pooled=False, transform=None, carpet=False):
        from matplotlib.patches import Rectangle
        band = isinstance(key, int)
        width, face, alpha = self._style(d, key, pooled)
        if band:
            a, b = d["edges"][key:key+2]
            name = f"{a:g} to {b:g} MADN"
            count = d["population"][key]
        else:
            name = "upper tail" if key == "topping" else "lower tail"
            if carpet:
                name = ("roof" if key == "topping" else "basement") + " continuation of " + name
            count = d[key]
        outline = band and not self._colour and not pooled and self.slot_px >= 6
        patch = Rectangle((x-width/2, y), width, height, facecolor=face,
                          edgecolor="white" if outline else "none", alpha=alpha,
                          linewidth=.5*self._pt, transform=transform or self.ax.transData,
                          clip_on=band, zorder=.5 if pooled else 3)
        self.ax.add_patch(patch)
        self.regions.append(Region("Pooled" if pooled else d["label"], name, count,
                                   d["n"], d, pooled, patch, key if band else None))

    def _glyph(self, d, x, pooled=False):
        lo, hi = self.limits
        for k, count in enumerate(d["population"]):
            if not count:
                continue
            a, b = d["band_lo"][k], d["band_hi"][k]
            if a > hi or b < lo:
                continue
            if a == b:
                # A singleton has zero range. Give it a hairline at its true value.
                self._region(d, x, k, -.5, 1, pooled=pooled, transform=self._fixed_y(a))
            else:
                self._region(d, x, k, a, b-a, pooled=pooled)
        if d["mode"] != "collapsed":
            for key, value, gap in [("topping", d["upper"], 1), ("bottoming", d["lower"], -5)]:
                if d[key] and lo <= value <= hi:
                    self._region(d, x, key, gap, 4, pooled=pooled, transform=self._fixed_y(value))
        if not pooled:
            half = min(self.slot_px, self._max_width+2) / 2
            self.ax.plot([x-half, x+half], [d["median"]]*2, color=INK, lw=1.4*self._pt,
                         solid_capstyle="butt", zorder=4)

    def _breach(self, d, x, previous, upper):
        from matplotlib.patches import Polygon
        side = int(upper)
        bound = self.limits[side]
        value = d["max" if upper else "min"]
        sign = 1 if upper else -1
        if sign*(value-bound) <= EPSILON:
            return
        key = "topping" if upper else "bottoming"
        tr = self._fixed_y(side, at_edge=True)
        if d[key] and not self._only:
            self._region(d, x, key, 0 if upper else -8, 8, transform=tr, carpet=True)
        if self.slot_px >= 8:
            points = [(x, -2*sign), (x-4, -9*sign), (x+4, -9*sign)]
            marker = Polygon(points, facecolor=CURVES["max"], edgecolor="white",
                             lw=.8*self._pt, transform=tr, zorder=7)
            self.ax.add_patch(marker)
        else:
            self.ax.plot([x, x], [0, -6*sign], lw=2*self._pt, color=CURVES["max"],
                         transform=tr, zorder=7)
        if self._decorate:
            # Leave the true median vertex and step clear on overshoot.
            offset = 0
            if "median" in self._stats:
                shift = min(12, self.slot_px*.4)
                if (d["median"]-bound)*sign > 0:
                    offset = shift
                elif previous is not None and (previous-bound)*sign > 0:
                    offset = -shift
            self.ax.text(x-offset, sign*12, format_value(value), rotation=90, ha="center",
                         va="bottom" if upper else "top", fontsize=8, transform=tr,
                         color=CURVES["max"], zorder=8)

    def _draw_curves(self):
        from matplotlib.transforms import Bbox, TransformedBbox, blended_transform_factory
        # All curves leave the axes at their true values. In labelled figures,
        # reserve the outer text margins beyond the 8 px continuation strips
        # for the extrema, which already have numeric readings there (§9).
        canvas = blended_transform_factory(self.ax.transAxes, self.figure.transFigure)
        full = TransformedBbox(Bbox.unit(), canvas)
        margin = 10 / self.ax.bbox.height
        outer = TransformedBbox(Bbox.from_extents(0, -margin, 1, 1+margin), self.ax.transAxes)
        for region in self.regions:
            if region.index is None:
                region.artist.set_clip_on(True)
                region.artist.set_clip_box(full)
        for label in self.ax.texts:
            label.set_clip_on(True)
            label.set_clip_box(full)
        for key in self._stats:
            values = np.array([d[key] for d in self._devices])
            line, = self.ax.step(self.centres, values, where="post", lw=1.6*self._pt,
                                 color=CURVES[key], alpha=.8, label=key.title(), zorder=6)
            line.set_clip_box(outer if self._decorate and key != "median" else full)
            self.curves[key] = line
            if key == "median":
                outside = (values < self.limits[0]) | (values > self.limits[1])
                dots, = self.ax.plot(self.centres[outside], values[outside], "o", ms=6*self._pt,
                                     color=CURVES[key], zorder=7)
                dots.set_clip_box(full)
                self._median_dots = dots

    def _labels(self):
        ax = self.ax
        labels = [d["label"] for d in self._devices]
        xs = list(self.centres)
        if self._colour:
            labels.append("Pooled")
            xs.append(self.pooled_x)
        ax.set_xticks(xs, labels, rotation=90 if self.slot_px < 55 else 0)
        below = self._pooled["min"] < self.limits[0]-EPSILON
        ax.tick_params(axis="x", length=0, pad=48 if below else 6)
        ax.set_ylabel(self.unit, rotation=0, ha="right", color=INK)
        ax.yaxis.set_label_coords(-.012, 1.04)
        if self.curves:
            ax.legend(loc="lower left", bbox_to_anchor=(0, 1.22), ncols=len(self.curves),
                      frameon=False, fontsize=9, borderaxespad=0)
        if self._colour:
            self._legend()

    def _legend(self):
        from matplotlib.colors import LinearSegmentedColormap
        ramp = self.ax.inset_axes([.56, 1.26, .44, .025])
        cmap = LinearSegmentedColormap.from_list("shares", self.palette/255)
        ramp.imshow(np.linspace(0, 1, 512)[None, :], extent=(0, 1, 0, 1), aspect="auto", cmap=cmap)
        ramp.set_title("Share of each object's samples", fontsize=9, color=INK, pad=4)
        ramp.set_xticks(np.sqrt([0, .05, .2, .5, 1]), ["0%", "5%", "20%", "50%", "100%"])
        ramp.set_yticks([])
        ramp.tick_params(axis="x", labelsize=8, length=0, pad=2)
        for edge in ramp.spines.values():
            edge.set_visible(False)
