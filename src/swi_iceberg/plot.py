"""Matplotlib fleet plots from the swi_iceberg statistical handoff (visual v1.5)."""

from __future__ import annotations

import csv
from contextlib import nullcontext
import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
from importlib.resources import files
from numbers import Integral
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from .core import _checked_offsets
from .fleet import _band_name, _resolve_clip, as_fleet, fleet_table
from .render import _check_profile, _checked_palette, _share_colour

if TYPE_CHECKING:
    from matplotlib.patches import Rectangle

# The SVG viewer imports the same file at build time.
_STYLE = json.loads(files(__package__).joinpath("fleet-style.json").read_text(encoding="utf-8"))
_PLOT = _STYLE["plot"]
BANDS, CURVES, TAILS = _STYLE["bands"], _STYLE["curves"], _STYLE["tails"]
FLEET_PALETTE = tuple(map(tuple, _STYLE["heatMap"]))
INK, BORDER, GRID = "#0f172a", "#94a3b8", "#e2e8f0"
_UNSET = object()


def format_value(value, decimals=None):
    """Use scientific notation for small readings unless the user fixes precision."""
    if decimals is None and 0 < abs(value) < 0.005:
        return f"{value:.2e}"
    places = 2 if decimals is None else decimals
    with localcontext() as ctx:
        ctx.rounding = ROUND_HALF_UP
        return f"{Decimal(str(value or 0)):,.{places}f}"


def _valid_decimals(value):
    return isinstance(value, Integral) and not isinstance(value, bool) and 0 <= value <= 6


def _tooltip_decimals(value):
    if value is None:
        return None
    if not _valid_decimals(value):
        raise ValueError("tooltip_decimals must be None or an integer from 0 to 6")
    return int(value)


@dataclass
class Region:
    """A displayed band, cap or carpet and its original denominator."""
    label: str
    name: str
    count: int
    total: int
    record: dict
    pooled: bool
    artist: Rectangle
    index: int | None


def _band_colors(colors):
    """Normalize once so settings can be serialized and reused on redraw."""
    from matplotlib.colors import to_hex, to_rgba
    if colors is None:
        return tuple(BANDS)
    try:
        if isinstance(colors, str) or len(colors) != 6:
            raise ValueError
        rgba = [to_rgba(c) for c in colors]
        if any(c[3] != 1 for c in rgba):
            raise ValueError
        return tuple(map(to_hex, rgba))
    except (TypeError, ValueError) as exc:
        raise ValueError("band_colors requires six opaque Matplotlib colours, low to high") from exc


def _largest_share(records):
    return max(max(*d["normalized"], d["topping"]/d["n"], d["bottoming"]/d["n"])
               for d in records)


def _observations(fleet, samples):
    """Index a saved summary's companion observations by the displayed labels."""
    if not isinstance(samples, Mapping):
        raise ValueError("samples must map device labels to their original observations")
    result = []
    for d in fleet["devices"]:
        values = np.asarray(samples.get(d["label"]))
        if (values.ndim != 1 or values.size != d["n"] or values.dtype.kind not in "iuf"
                or not np.isfinite(values).all() or values.min() != d["min"] or values.max() != d["max"]):
            raise ValueError(f"{d['label']}: samples do not match the saved summary")
        result.append(np.sort(values))
    return result


def _carpet_counts(d, values, limits):
    """Return strict counts below and above the limits, or None if unknown (§2.2)."""
    low, high = limits
    if values is not None:
        return (int(values.searchsorted(low, side="left")),
                d["n"] - int(values.searchsorted(high, side="right")))
    below = (0 if d["min"] >= low else d["n"] if d["max"] < low else
             d["bottoming"] if d["lower"] == low else None)
    above = (0 if d["max"] <= high else d["n"] if d["min"] > high else
             d["topping"] if d["upper"] == high else None)
    return below, above


def plot_fleet(data, *, samples=None, profile=None, palette=None, clip_multiple=None, roof=None, curves=None,
               curves_only=None, slot_px=None, unit="ms", ax=None, decorate=True,
               settings=None, view_id=None, band_offsets=_UNSET,
               tooltip_decimals=None, band_colors=_UNSET):
    """Plot ordered samples or a fleet JSON payload on one shared value axis.

    Each entry in a raw mapping is a label and at least 100 observations.
    With raw samples, band_offsets sets three limits below and three above
    each median in sample units. Saved summaries already contain their edges.
    With a saved summary, pass samples={label: original observations, ...}
    to count values beyond each display limit. Unknown shares are marked
    with a question mark. The pooled summary can cover additional devices.
    band_colors takes six opaque Matplotlib colours, from lowest to highest
    band. These colours apply to the width profile only.
    Use profile="width" (default) or "colour". The latter accepts light-to-dark
    RGB triples. curves selects "median", "max" and/or "min". curves_only
    defaults to all three curves when no selection is supplied. slot_px sets
    the nominal width per object. Pass a dedicated Matplotlib Axes to embed
    the plot, and decorate=False if supplying labels and legends externally.

    Every plot supports inspection, wheel zoom and a measuring line.
    Standalone figures also have on-screen controls. Call plt.show() with
    an interactive Matplotlib backend. Use chart.savefig() for a clean export.
    Set tooltip_decimals to 0 through 6 for fixed decimal places on tooltip
    measurements. Omit it to use the saved choice or automatic formatting.
    Set roof in sample units (e.g. roof=1000 for 1 s with data in ms) or
    choose a positive clip_multiple (default 3). Both use paired limits at
    equal distances from zero, capped at the observed extremes. Pass a mutable
    settings mapping and a unique view_id for each measurement source/view.
    The returned FleetPlot exposes ax, figure, regions, curves, set_bands(),
    set_profile() and savefig(). Saving a colour chart also writes its CSV of sample shares.
    """
    try:
        from matplotlib import pyplot as plt
    except ImportError as exc:
        raise ImportError("Install plotting support with pip install 'swi_iceberg[plot]'") from exc

    from ._interaction import FleetInteraction, saved_view
    if settings is not None and not view_id:
        raise ValueError("Set a distinct view_id when supplying settings")
    saved = saved_view(settings, view_id)
    if palette is None:
        palette = FLEET_PALETTE
    raw = isinstance(data, Mapping) and not isinstance(data.get("global"), Mapping)
    if band_colors is _UNSET:
        try:
            colors = _band_colors(saved.get("band_colors"))
        except ValueError:
            colors = tuple(BANDS)
    else:
        colors = _band_colors(band_colors)
    if band_offsets is _UNSET:
        band_offsets = saved.get("band_offsets") if raw else None
        if band_offsets is not None:
            try:
                band_offsets = _checked_offsets(band_offsets)
            except ValueError:
                band_offsets = None
    fleet = as_fleet(data, band_offsets=band_offsets)
    if raw and samples is not None:
        raise ValueError("Use samples only with a saved fleet summary")
    observations = _observations(fleet, samples) if samples is not None else None
    if profile is None:
        profile = saved.get("profile", "width")
    if clip_multiple is None and roof is None:
        roof = saved.get("roof")
        if roof is None:
            clip_multiple = saved.get("clip_multiple", 3)
    if curves is None:
        curves = saved.get("curves", ())
    if curves_only is None:
        curves_only = saved.get("curves_only", False)
    if tooltip_decimals is None and _valid_decimals(saved.get("tooltip_decimals")):
        tooltip_decimals = saved["tooltip_decimals"]
    tooltip_decimals = _tooltip_decimals(tooltip_decimals)
    _check_profile(profile)
    palette = _checked_palette(palette)
    clip_multiple, limits = _resolve_clip(fleet["global"], clip_multiple, roof)
    curves = (curves,) if isinstance(curves, str) else tuple(dict.fromkeys(curves))
    if set(curves) - CURVES.keys():
        raise ValueError("Choose curves from 'median', 'max', 'min'")
    if curves_only and not curves:
        curves = tuple(CURVES)
    count = len(fleet["devices"])
    if slot_px is None:
        slot_px = min(70, max(12, 800 // count))
    if not math.isfinite(slot_px) or slot_px <= 0:
        raise ValueError("slot_px must be positive and finite")
    auto_layout = ax is None
    if auto_layout:
        # Reserve space for the labels outside the numeric domain. Switching
        # profiles reuses the same figure, data, and device order.
        width = count * slot_px + max(slot_px, _PLOT["pooledWidth"])
        dpi = plt.rcParams["figure.dpi"]
        if decorate:
            width = max(650, width)
            left, right, top, bottom = _PLOT["left"], _PLOT["right"], 182, 94
        else:
            width = max(510, width)
            left, right, top, bottom = 124, 31, 154, 108
        w, h = width + left + right, top + bottom + _PLOT["height"]
        fig = plt.figure(figsize=(w/dpi, h/dpi), dpi=dpi, facecolor="white")
        ax = fig.add_axes([left/w, bottom/h, width/w, _PLOT["height"]/h])
    elif getattr(ax, "_swi_iceberg", None) is not None:
        previous = ax._swi_iceberg
        if previous.interaction is not None:
            previous.interaction.disconnect()
        ax.clear()
    plot = FleetPlot(fleet, ax, limits, slot_px, profile, palette, curves,
                     curves_only, unit, decorate, auto_layout, clip_multiple,
                     tooltip_decimals, colors, samples=data if raw else None,
                     observations=observations, roof=roof)
    plot.interaction = FleetInteraction(plot, settings, view_id)
    ax._swi_iceberg = plot  # Canvas event callbacks are weak references.
    return plot


class FleetPlot:
    """A fleet and its Matplotlib artists, including display counts for the current limits."""

    def __init__(self, fleet, ax, limits, slot, profile, palette, curves,
                 curves_only, unit, decorate, auto_layout, clip_multiple=3,
                 tooltip_decimals=None, band_colors=None, samples=None, observations=None, roof=None):
        # Retain the observations behind the initial plot, even if the caller
        # subsequently reuses the input buffers for another measurement.
        self._samples = None if samples is None else {k: np.sort(v) for k, v in samples.items()}
        self._observations = list(self._samples.values()) if samples is not None else observations
        self.band_colors = band_colors or tuple(BANDS)
        self.ax, self.figure = ax, ax.figure
        self.limits, self.slot_px = limits, slot
        self.unit, self.profile, self.palette = unit, profile, palette
        self._stats, self._only, self._decorate = curves, curves_only, decorate
        self._layout = ax.get_position().frozen() if auto_layout else None
        self._panel = bool(auto_layout and decorate)
        self.clip_multiple = clip_multiple
        self._roof = None if roof is None else float(roof)
        self.tooltip_decimals = tooltip_decimals
        self._reserve = max(slot, _PLOT["pooledWidth"])
        self._set_data(fleet)
        self._pt = 72 / self.figure.dpi
        self.interaction = None
        self._draw()

    def _set_data(self, fleet):
        self.data = fleet
        self._devices, self._pooled = fleet["devices"], fleet["global"]
        self._count_carpets()
        self._pooled_share = _largest_share([self._pooled])
        self.band_offsets = (tuple(x for x in self._pooled["edges"] if x != 0)
                             if self._pooled.get("edge_unit") == "sample" else None)

    def _count_carpets(self):
        self._max_share = _largest_share(self._devices)
        self._carpets = []
        for i, d in enumerate(self._devices):
            values = None if self._observations is None else self._observations[i]
            counts = _carpet_counts(d, values, self.limits)
            self._carpets.append(counts)
            for count in counts:
                if count:
                    self._max_share = max(self._max_share, count / d["n"])

    @property
    def can_rebin(self):
        """True when the original samples are available for a change of ranges."""
        return self._samples is not None

    def set_bands(self, *, band_offsets=_UNSET, band_colors=_UNSET):
        """Update the six bands in order from low to high. Omitted options stay unchanged.

        Pass band_offsets=None for MADN or band_colors=None for the original
        colours. Changing boundaries requires raw samples. Recolouring works
        on saved summaries too. Neither operation changes the heat map scale.
        """
        colors = self.band_colors if band_colors is _UNSET else _band_colors(band_colors)
        offsets = self.band_offsets if band_offsets is _UNSET else (
            None if band_offsets is None else _checked_offsets(band_offsets))
        if offsets != self.band_offsets:
            if not self.can_rebin:
                raise ValueError("Changing band_offsets requires raw samples")
            fleet = as_fleet(self._samples, band_offsets=offsets)
            self._set_data(fleet)
        elif colors == self.band_colors:
            return
        self.band_colors = colors
        self._redraw()

    def set_profile(self, profile):
        """Redraw the existing summaries, preserving the current view."""
        _check_profile(profile)
        if self.profile == profile:
            return
        self.profile = profile
        self._redraw()

    def set_clip_multiple(self, multiple):
        """Change the paired display limits and show their full range."""
        self._set_clip(multiple=multiple)

    def set_roof(self, roof):
        """Set a positive roof in sample units. The basement follows §7."""
        if roof is None:
            raise ValueError("roof must be positive and finite")
        self._set_clip(roof=roof)

    def _set_clip(self, *, multiple=None, roof=None):
        multiple, limits = _resolve_clip(self._pooled, multiple, roof)
        if self.clip_multiple != multiple or self._roof != roof:
            self._roof = None if roof is None else float(roof)
            self.clip_multiple, self.limits = multiple, limits
            self._count_carpets()
            self._redraw(reset_y=True)

    def set_tooltip_decimals(self, decimals):
        """Show 0 to 6 decimal places in tooltips, or use None for automatic formatting."""
        self.tooltip_decimals = _tooltip_decimals(decimals)
        if self.interaction is not None:
            self.interaction.update_tooltip_format()

    def _redraw(self, reset_y=False):
        xlim, ylim = self.ax.get_xlim(), self.ax.get_ylim()
        full_x = np.allclose(xlim, (0, self.plot_width))
        self.ax.clear()
        self._draw()
        if not full_x:
            span = min(self.plot_width, xlim[1] - xlim[0])
            left = max(0, min(xlim[0], self.plot_width - span))
            self.ax.set_xlim(left, left + span)
        if not reset_y:
            self.ax.set_ylim(ylim)
        if self.interaction is not None:
            self.interaction.refresh()
        self.figure.canvas.draw_idle()

    def savefig(self, path, **kwargs):
        """Save the chart without widgets, inspection marks or the measuring line.

        A heat map saved to a file path also writes its table as CSV.
        """
        with self.interaction.export_view() if self.interaction else nullcontext():
            if self._panel:
                kwargs.setdefault("bbox_inches", "tight")
            self.figure.savefig(path, **kwargs)
        if self.profile == "colour" and not hasattr(path, "write"):
            path = Path(path)
            rows = fleet_table(self.data, unit=self.unit)
            # Display counts overlap the partition. Keep the comparison and
            # unrounded limit separate from observed band endpoints.
            if not self._only:
                for d, counts in zip(self._devices, self._carpets):
                    for side, count in enumerate(counts):
                        if count == 0:
                            continue
                        rows.append(dict(object=d["label"], region="roof carpet" if side else "basement carpet",
                                         count=count, total=d["n"], comparison=">" if side else "<",
                                         limit=self.limits[side], percentage="unavailable" if count is None
                                         else 100 * count / d["n"]))
            with path.with_suffix(".csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=[*rows[0], "comparison", "limit"], lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)

    def _draw(self):
        ax, slot = self.ax, self.slot_px
        self.regions, self.curves = [], {}
        self._colour = self.profile == "colour"
        self._max_width = max(1, slot - (min(6, math.ceil(slot/8)) if self._colour else 6))
        self.centres = slot * (np.arange(len(self._devices)) + .5)
        self.object_width = len(self._devices) * slot
        self.plot_width = self.object_width + (self._reserve if self._colour else 0)
        self.pooled_x = (self.plot_width + (self.object_width if self._colour else 0)) / 2
        if self._layout is not None:
            # Keep all devices in the same positions when Pooled appears.
            box = self._layout
            fraction = self.plot_width / (self.object_width + self._reserve)
            ax.set_position([box.x0, box.y0, box.width*fraction, box.height])
        ax.set_xlim(0, self.plot_width)
        ax.set_ylim(*self.limits)
        ax.set_autoscale_on(False)
        ax.grid(False)
        ax.set_facecolor("white")
        self._glyph(self._pooled, self.pooled_x, pooled=True)
        self._axis()
        previous = None
        for x, d, counts in zip(self.centres, self._devices, self._carpets):
            if not self._only:
                self._glyph(d, x)
            self._breach(d, x, previous, counts[1], upper=True)
            self._breach(d, x, previous, counts[0], upper=False)
            previous = d["median"]
        if not self._only and any(None in pair for pair in self._carpets):
            ax.text(.01, .98, "?  Carpet share unavailable", transform=ax.transAxes, va="top",
                    color=INK, fontsize=9, bbox=dict(facecolor="white", edgecolor=BORDER), zorder=9)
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
            breach = ((name == "top" and g["max"] > high) or
                      (name == "bottom" and g["min"] < low))
            spine.set_color(CURVES["max"] if breach else BORDER)
            spine.set_linewidth(self._pt * (2.5 if breach else 1))
            spine.set_zorder(2)
        m = g["median"]
        # The limits have priority, followed by the pooled median and edges.
        self._ticks = [low, high]
        if low < m < high:
            self._ticks.append(m)
        limits = g.get("band_limits")
        if limits is None:
            limits = [m + k * g["madn"] for k in g["edges"]]
        for t in limits:
            if t != m and low < t < high:
                self._ticks.append(t)
                ax.axhline(t, color=GRID, lw=self._pt, zorder=1)
        ax.axhline(m, color=INK, lw=self._pt, linestyle=(0, (6, 4)), alpha=.55, zorder=5)
        self._tick_labels()
        if self._panel:
            ax.tick_params(axis="y", labelsize=14*self._pt, colors="#475569",
                           length=0, pad=8*self._pt)
        else:
            ax.tick_params(axis="both", labelsize=9, colors="#475569", length=3)

    def _tick_labels(self, measurement=None):
        from matplotlib.ticker import FixedFormatter, FixedLocator
        ax = self.ax
        used, labels = [], []
        lo, hi = sorted(ax.get_ylim())
        scale = ax.bbox.height / (hi-lo)
        ticks = self._ticks
        if self._panel:
            ticks = [lo, hi, *[t for t in ticks[2:] if lo < t < hi]]
        for t in ticks:
            crowded = measurement is not None and abs(t-measurement)*scale < 19
            if crowded or not lo <= t <= hi or any(abs(t-v)*scale < 14 for v in used):
                labels.append("")
            else:
                used.append(t)
                prefix = "Pooled " if not self._panel and t == self._pooled["median"] else ""
                labels.append(prefix + format_value(t))
        # set_yticks expands the view if a tick is outside the current zoom.
        ax.yaxis.set_major_locator(FixedLocator(ticks))
        ax.yaxis.set_major_formatter(FixedFormatter(labels))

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

    def _style(self, d, key, pooled, count):
        band = isinstance(key, int)
        share = d["normalized"][key] if band else count / d["n"]
        if self._colour:
            return self._max_width, _share_colour(share, self.palette)/255, 1
        colour = self.band_colors[key % len(self.band_colors)] if band else TAILS[key]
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

    def _region(self, d, x, key, y, height, *, pooled=False, transform=None, carpet_count=None):
        from matplotlib.patches import Rectangle
        band = isinstance(key, int)
        if band:
            name = _band_name(d, key, self.unit)
            count = d["population"][key]
        else:
            name = "upper tail" if key == "topping" else "lower tail"
            count = d[key]
            if carpet_count is not None:
                name = "roof carpet" if key == "topping" else "basement carpet"
                count = carpet_count
        width, face, alpha = self._style(d, key, pooled, count)
        outline = band and not self._colour and not pooled and self.slot_px >= 6
        # Rounding each edge to a pixel can make a smaller share look wider
        # than a larger share in another column. Keep fractional coverage.
        patch = Rectangle((x-width/2, y), width, height, facecolor=face,
                          edgecolor="white" if outline else "none", alpha=alpha,
                          snap=None if self._colour else False,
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

    def _breach(self, d, x, previous, count, upper):
        side = int(upper)
        bound = self.limits[side]
        value = d["max" if upper else "min"]
        sign = 1 if upper else -1
        if sign*(value-bound) <= 0:
            return
        key = "topping" if upper else "bottoming"
        tr = self._fixed_y(side, at_edge=True)
        # A carpet or printed extreme already signals a crossed limit.
        # Only use a tick when neither can be shown. Keep it outside
        # the data area so it cannot cover a sample next to the limit.
        show_value = self._decorate and (
            not self._panel or self.slot_px >= 12 or
            int(x // self.slot_px) % math.ceil(12 / self.slot_px) == 0)
        if not self._only and count is None:
            y = (4 if upper else -6) if show_value else 13*sign
            self.ax.text(x, y, "?", transform=tr, va="center", ha="center",
                         color=INK, fontsize=9*self._pt, zorder=8)
        elif not self._only and count:
            # The SVG leaves two pixels between the basement and its carpet.
            self._region(d, x, key, 0 if upper else -10, 8, transform=tr, carpet_count=count)
        if not show_value and (self._only or count is None):
            self.ax.plot([x, x], [2*sign, 7*sign], lw=self._pt, color=CURVES["max"],
                         transform=tr, clip_on=False, solid_capstyle="butt", zorder=7,
                         label="_limit_tick")
        if show_value:
            # Leave the true median vertex and step clear on overshoot.
            offset = 0
            if "median" in self._stats:
                shift = min(12, self.slot_px*.4)
                if (d["median"]-bound)*sign > 0:
                    offset = shift
                elif previous is not None and (previous-bound)*sign > 0:
                    offset = -shift
            text = format_value(value)
            if self._panel:
                text = text.replace(",", "")
            self.ax.text(x-offset, sign*(13 if self._panel else 12), text,
                         rotation=90*sign if self._panel else 90, ha="center",
                         va="bottom" if upper else "top", fontsize=11*self._pt if self._panel else 8,
                         transform=tr, color="#c21c24" if self._panel else CURVES["max"], zorder=8)

    def _draw_curves(self):
        from matplotlib.transforms import Bbox, TransformedBbox, blended_transform_factory
        # All curves leave the axes at their true values. In labelled figures,
        # reserve the outer text margins beyond the 8 px carpets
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
        if self._panel and self.slot_px < 12:
            step = math.ceil(12/self.slot_px)
            labels = [s if i % step == 0 or i == len(self._devices) else ""
                      for i, s in enumerate(labels)]
        ax.set_xticks(xs, labels, rotation=90 if self.slot_px < 56 else 0)
        below = self._pooled["min"] < self.limits[0]
        if self._panel:
            ax.tick_params(axis="x", length=0, pad=(76 if below else 14)*self._pt,
                           labelsize=min(12, max(10, self.slot_px - 1))*self._pt, colors="#334155")
            if self._colour:
                ax.get_xticklabels()[-1].set_rotation(0)
        else:
            ax.tick_params(axis="x", length=0, pad=48 if below else 6)
        ax.set_ylabel(self.unit, rotation=0, ha="right", color=INK)
        ax.yaxis.set_label_coords(-.012, 1.04)
        if self._panel:
            ax.yaxis.label.set_fontsize(14*self._pt)
            ax.yaxis.label.set_color("#334155")
        if self.curves and not self._panel:
            ax.legend(loc="lower left", bbox_to_anchor=(0, 1.22), ncols=len(self.curves),
                      frameon=False, fontsize=9, borderaxespad=0)
        if self._colour:
            self._legend()

    def _legend(self):
        from matplotlib.colors import LinearSegmentedColormap
        if self._panel:
            # Reserve a fixed spot above the extrema in either profile.
            w, h = self.figure.bbox.size
            ramp = self.ax.inset_axes([.5-164/w, 1-109/h, 328/w, 12/h],
                                      transform=self.figure.transFigure)
        else:
            ramp = self.ax.inset_axes([.56, 1.26, .44, .025])
        cmap = LinearSegmentedColormap.from_list("shares", self.palette/255)
        ramp.imshow(np.linspace(0, 1, 512)[None, :], extent=(0, 1, 0, 1), aspect="auto", cmap=cmap)
        if self._panel:
            ramp.set_title("Share of each device’s samples", fontsize=12*self._pt, color="#334155",
                           loc="left", fontweight="bold", pad=4*self._pt)
        else:
            ramp.set_title("Share of each object's samples", fontsize=9, color=INK, pad=4)
        ticks = _STYLE["percentTicks"]
        ramp.set_xticks(np.sqrt(np.array(ticks)/100), [f"{t}%" for t in ticks])
        ramp.set_yticks([])
        ramp.tick_params(axis="x", labelsize=8, length=0, pad=2)
        for edge in ramp.spines.values():
            edge.set_visible(False)
