"""Optional Matplotlib controls for inspecting an existing fleet."""

from __future__ import annotations

from contextlib import contextmanager
from math import isfinite

from matplotlib.backend_bases import MouseButton
from matplotlib.patches import Rectangle
from matplotlib.transforms import Bbox, ScaledTranslation

from .plot import _STYLE, format_value
from .render import _offset_label


def _saved(settings, view_id):
    return settings.get(view_id, {}) if settings is not None and view_id is not None else {}


def saved_view(settings, view_id):
    saved = dict(_saved(settings, view_id))
    if saved.get("profile") not in ("width", "colour"):
        saved.pop("profile", None)
    return saved


def _detail(value):
    """Match the viewer's precision for observed endpoints and tail cutoffs."""
    if 0 < abs(value) < .0005:
        return format_value(value)
    return f"{value:,.3f}".rstrip("0").rstrip(".")


class FleetInteraction:
    """Inspect regions and measure values without changing any summary statistics."""

    def __init__(self, plot, settings, view_id):
        self.plot = plot
        self.ax = plot.ax
        self.canvas = plot.figure.canvas
        self.settings = settings
        self.view_id = view_id
        saved = _saved(settings, view_id)
        for key, read, apply in (("xlim", self.ax.get_xlim, self.ax.set_xlim),
                                 ("ylim", self.ax.get_ylim, self.ax.set_ylim)):
            if key in saved:
                low, high = saved[key]
                left, right = read()
                if key == "ylim" and (saved.get("clip_multiple", plot.clip_multiple) != plot.clip_multiple
                                      or saved.get("roof") != plot._roof):
                    continue
                if left <= low < high <= right:
                    apply(low, high)
        self.measure_value = float(saved.get("measure_value", sum(self.ax.get_ylim()) / 2))
        self.measure_visible = bool(saved.get("measure_visible", True))
        self._dragging = False
        self._selected = None
        self.controls = None
        if plot._panel:
            from ._controls import FleetControls
            self.controls = FleetControls(self)
        self._connections = [
            self.canvas.mpl_connect(name, handler) for name, handler in (
                ("close_event", self._close),
                ("motion_notify_event", self._motion),
                ("button_press_event", self._press),
                ("button_release_event", self._release),
                ("scroll_event", self._scroll),
                ("key_press_event", self._key),
                ("figure_leave_event", self._leave),
            )
        ]
        self._limits = None
        self.refresh()

    def _save(self):
        if self.settings is not None and self.view_id is not None:
            self.settings[self.view_id] = {
                **_saved(self.settings, self.view_id),
                "profile": self.plot.profile,
                "band_colors": self.plot.band_colors,
                **({"band_offsets": self.plot.band_offsets} if self.plot.can_rebin else {}),
                "tooltip_decimals": self.plot.tooltip_decimals,
                "clip_multiple": self.plot.clip_multiple,
                "roof": self.plot._roof,
                "curves": self.plot._stats,
                "curves_only": self.plot._only,
                "xlim": tuple(map(float, self.ax.get_xlim())),
                "ylim": tuple(map(float, self.ax.get_ylim())),
                "measure_value": self.measure_value,
                "measure_visible": self.measure_visible,
            }

    def _close(self, event):
        if self.controls is not None:
            self.controls.close_editor()

    def disconnect(self):
        """Detach controls when an application reuses the figure."""
        for cid in self._connections:
            self.canvas.mpl_disconnect(cid)
        self._connections.clear()
        self._detach_artists()
        if self.controls is not None:
            self.controls.disconnect()
            self.controls = None
        self.plot._tick_labels()
        if self.plot.interaction is self:
            self.plot.interaction = None

    @contextmanager
    def export_view(self):
        """Hide transient UI for one save without changing the user's view."""
        artists = [self.line, self.reading, self.tooltip, self.outline]
        if self.controls:
            artists.extend(self.controls.artists())
        visible = [a for a in artists if a.get_visible()]
        legend = None
        try:
            for artist in visible:
                artist.set_visible(False)
            if self.plot._decorate:
                self.plot._tick_labels()
            if self.controls and self.plot.curves:
                legend = self.ax.legend(loc="lower left", bbox_to_anchor=(0, 1.22),
                                        ncols=len(self.plot.curves), frameon=False, fontsize=9)
            yield
        finally:
            if legend is not None:
                legend.remove()
            for artist in visible:
                artist.set_visible(True)
            if self.plot._decorate:
                self.plot._tick_labels(self.measure_value if self.line.get_visible() else None)

    def _detach_artists(self):
        if self._limits is not None:
            registry, x_id, y_id = self._limits
            registry.disconnect(x_id)
            registry.disconnect(y_id)
            self._limits = None
            for artist in (self.line, self.reading, self.tooltip, self.outline):
                if artist in self.ax.get_children():
                    artist.remove()

    def refresh(self):
        """Reattach controls after a profile change clears the axes."""
        self._detach_artists()
        self._geometry = None
        ax = self.ax
        style = _STYLE["measure"]
        pt = self.plot._pt
        self.line = ax.axhline(self.measure_value, color=style["stroke"], lw=pt*style["width"],
                              pickradius=7*pt, zorder=40)
        self.line.set_dashes([length/style["width"] for length in style["dash"]])
        gutter = ax.transAxes + ScaledTranslation(-8*pt/72, 0, ax.figure.dpi_scale_trans)
        self.reading = ax.text(0, 0, "", transform=gutter, va="center", ha="right",
                               color=style["text"], fontsize=14*pt, zorder=41, parse_math=False,
                               bbox=dict(boxstyle="round,pad=0.23", fc=style["background"], ec="none"))
        self.tooltip = ax.annotate(
            "", xy=(0, 0), xycoords="axes fraction", xytext=(0, 0), textcoords="offset points",
            annotation_clip=False, color="white", fontsize=13*pt, zorder=42, visible=False,
            bbox=dict(boxstyle="round,pad=0.55", fc="#1e293b", ec="none"),
            linespacing=1.45, parse_math=False)
        self.outline = Rectangle((0, 0), 0, 0, transform=ax.transAxes, clip_on=False,
                                 fill=False, edgecolor="#0f172a", lw=1.5*pt, zorder=41, visible=False)
        ax.add_patch(self.outline)
        for artist in (self.line, self.reading, self.tooltip, self.outline):
            artist.set_in_layout(False)
        self._limits = (ax.callbacks,
                        ax.callbacks.connect("xlim_changed", self._limits_changed),
                        ax.callbacks.connect("ylim_changed", self._limits_changed))
        self._update_line()
        if self.controls is not None:
            self.controls.refresh()
        self._save()
        if self._selected is not None:
            for region, bounds in self._visible():
                if self._selected == self._identity(region):
                    self._inspect(region, bounds)
                    break

    def _limits_changed(self, ax):
        self._update_line()
        self.tooltip.set_visible(False)
        self.outline.set_visible(False)
        self._save()

    def set_measure(self, value, visible=True):
        """Set a reading in data units, retaining it even outside the visible range."""
        if not isfinite(value):
            raise ValueError("The measuring line requires a finite value")
        self.measure_value = float(value)
        self.measure_visible = bool(visible)
        self._save()
        self._update_line()
        self.canvas.draw_idle()

    def _update_line(self):
        lo, hi = self.ax.get_ylim()
        y = (self.measure_value - lo) / (hi - lo)
        self.line.set_ydata([self.measure_value] * 2)
        self.line.set_visible(self.measure_visible and 0 <= y <= 1)
        self.reading.set_visible(self.measure_visible)
        value = format_value(self.measure_value)
        self.plot._tick_labels(self.measure_value if self.line.get_visible() else None)
        if self.controls is not None:
            self.controls.update_measure()
        if y > 1:
            value, y = value + " above view", 0.96
        elif y < 0:
            value, y = value + " below view", 0.04
        outside = not self.line.get_visible()
        self.reading.set_ha("left" if outside else "right")
        self.reading.set_position((.025 if outside else 0, y))
        self.reading.set_text(value)

    def _visible(self):
        # Cache actual screen bounds, including fixed-size caps and carpets.
        # Pointer moves need no new statistics or figure layout.
        geometry = self.ax.bbox.bounds, self.ax.viewLim.bounds
        if self._geometry != geometry:
            self._geometry = geometry
            self._boxes = []
            for region in self.plot.regions:
                if region.pooled and self.plot.profile == "width":
                    continue
                if not region.artist.get_visible():
                    continue
                box = region.artist.get_tightbbox()
                if box is not None and box.width and box.height:
                    if self.plot.profile == "width":
                        # The SVG provides a transparent target across the slot.
                        # The height stays exactly that of the painted band.
                        patch = region.artist
                        x = patch.get_x() + patch.get_width()/2
                        half = self.plot.slot_px/2
                        left, right = self.ax.transData.transform([(x-half, 0), (x+half, 0)])[:, 0]
                        box = Bbox.from_extents(max(self.ax.bbox.x0, left), box.y0,
                                                min(self.ax.bbox.x1, right), box.y1)
                    self._boxes.append((region, box))
        return self._boxes

    @staticmethod
    def _identity(region):
        return region.pooled, region.label, region.name

    def update_tooltip_format(self):
        """Update the current reading without moving or rebuilding any marks."""
        self._save()
        if self.controls is not None:
            self.controls.update_decimals()
        if self.tooltip.get_visible():
            for region, bounds in self._visible():
                if self._selected == self._identity(region):
                    self._inspect(region, bounds, self._pointer)
                    return
        self.canvas.draw_idle()

    def _inspect(self, region, box, pointer=None):
        record = region.record
        decimals = self.plot.tooltip_decimals
        offsets = record.get("edge_unit") == "sample"

        def detail(x):
            if decimals is not None:
                return format_value(x, decimals)
            return _offset_label(x) if offsets else _detail(x)

        def value(x, *, limit=False):
            text = _detail(x) if limit and decimals is None else detail(x)
            return f"{text} {self.plot.unit}".rstrip()

        self._selected = self._identity(region)
        self._pointer = pointer
        share = region.count / region.total
        percent = "<0.01%" if 0 < share < 0.0001 else f"{share:.2%}"
        lines = [f"{region.label} · {region.name}",
                 f"{region.count:,} of {region.total:,} samples ({percent})"]
        if region.index is not None:
            lo, hi = record["band_lo"][region.index], record["band_hi"][region.index]
            if lo is not None and hi is not None:
                lines.append(f"Band {detail(lo)}–{value(hi)}")
        elif region.name == "roof carpet":
            lines.append(f"Above roof {value(self.plot.limits[1], limit=True)}")
        elif region.name == "basement carpet":
            lines.append(f"Below basement {value(self.plot.limits[0], limit=True)}")
        elif region.name == "upper tail":
            lines.append(f"Above {value(record['upper'])}")
        else:
            lines.append(f"Below {value(record['lower'])}")
        lines.append(f"Median {value(record['median'])} · "
                     f"Range {detail(record['min'])}–{value(record['max'])}")
        if pointer is not None and region.index is not None:
            reading = f"Pointer {format_value(pointer, decimals)} {self.plot.unit}".rstrip()
            offset = pointer - record["median"]
            if offsets:
                distance = f"{format_value(offset, decimals)} {self.plot.unit}".rstrip()
                lines.append(f"{reading} · {distance} from median")
            elif record["madn"]:
                lines.append(f"{reading} · z = {offset / record['madn']:.2f}")
        axes = self.ax.transAxes.inverted()
        painted = region.artist.get_tightbbox()
        if painted is not None:
            self.outline.set_bounds(*painted.padded(1).transformed(axes).bounds)
        self.outline.set_visible(painted is not None)
        x, y = axes.transform(box.get_points().mean(axis=0))
        tip = self.tooltip
        tip.xy = (x, y)
        tip.set_position((12 if x < 0.5 else -12, 12 if y < 0.5 else -12))
        tip.set_ha("left" if x < 0.5 else "right")
        tip.set_va("bottom" if y < 0.5 else "top")
        tip.set_text("\n".join(lines))
        tip.set_visible(True)
        self.canvas.draw_idle()

    def _hide(self):
        self._selected = None
        if self.tooltip.get_visible():
            self.tooltip.set_visible(False)
            self.outline.set_visible(False)
            self.canvas.draw_idle()

    def _motion(self, event):
        if self.ax.get_navigate_mode():
            self._hide()
            return
        if self._dragging:
            if event.inaxes is self.ax and event.ydata is not None:
                self.set_measure(event.ydata)
            return
        if event.inaxes in (self.ax, None):
            # MouseEvent truncates coordinates. Test the whole pixel so an
            # occupied one-pixel band remains reachable at either axis edge.
            pixel = Bbox.from_bounds(event.x, event.y, 1, 1)
            for region, box in reversed(self._visible()):
                if box.overlaps(pixel):
                    self._inspect(region, box, event.ydata)
                    return
        self._hide()

    def _press(self, event):
        if event.button != MouseButton.LEFT or self.ax.get_navigate_mode():
            return
        if event.inaxes is self.ax and self.line.get_visible() and self.line.contains(event)[0]:
            self._hide()
            self._dragging = True
        else:
            self._motion(event)

    def _release(self, event):
        self._dragging = False

    def _leave(self, event):
        self._release(event)
        self._hide()

    def _scroll(self, event):
        """Wheel zoom inside the current axes, keeping the pointed value fixed."""
        if event.inaxes is not self.ax or self._dragging or not event.step:
            return
        zoom = _STYLE["zoom"]
        horizontal = "shift" in (event.key or "").lower() or "shift" in getattr(event, "modifiers", ())
        if horizontal:
            bounds, window, anchor = (0, self.plot.plot_width), self.ax.get_xlim(), event.xdata
            step, maximum, apply = zoom["horizontalStep"], zoom["horizontalMax"], self.ax.set_xlim
        else:
            bounds, window, anchor = self.plot.limits, self.ax.get_ylim(), event.ydata
            step, maximum, apply = zoom["verticalStep"], zoom["verticalMax"], self.ax.set_ylim
        if anchor is None:
            return
        full, span = bounds[1] - bounds[0], window[1] - window[0]
        factor = step if event.step > 0 else 1/step
        target = min(full, max(full/maximum, span/factor))
        start = anchor - (anchor-window[0]) * target/span
        start = max(bounds[0], min(start, bounds[1] - target))
        apply(start, start + target)
        self.canvas.draw_idle()

    def reset_zoom(self):
        """Show all devices and the current paired display limits."""
        self.ax.set_xlim(0, self.plot.plot_width)
        self.ax.set_ylim(*self.plot.limits)
        self.canvas.draw_idle()

    def _key(self, event):
        if self.controls is not None and self.controls.roof.capturekeystrokes:
            return
        if self.controls is None and event.inaxes is not self.ax and not (
                event.inaxes is None and len(self.plot.figure.axes) == 1):
            return
        key = (event.key or "").lower()
        if key == "t":
            self.plot.set_profile("colour" if self.plot.profile == "width" else "width")
        elif key == "m":
            self.set_measure(self.measure_value, not self.measure_visible)
        elif key == "0":
            self.reset_zoom()
        elif key in ("+", "=", "-"):
            lo, hi = self.ax.get_ylim()
            self.set_measure(self.measure_value + (hi - lo) / (100 if key != "-" else -100))
        elif key == "escape":
            self._hide()
        elif key in ("tab", "shift+tab", "]", "["):
            boxes = self._visible()
            if boxes:
                direction = -1 if key in ("shift+tab", "[") else 1
                index = next((i for i, (r, _) in enumerate(boxes) if self._identity(r) == self._selected),
                             -1 if direction == 1 else 0)
                self._inspect(*boxes[(index + direction) % len(boxes)])
