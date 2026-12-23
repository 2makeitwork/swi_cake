"""Optional Matplotlib controls for inspecting an existing fleet."""

from __future__ import annotations

from math import isfinite

from matplotlib.backend_bases import MouseButton
from matplotlib.transforms import Bbox

from .plot import format_value


def _saved(settings, view_id):
    return settings.get(view_id, {}) if settings is not None and view_id is not None else {}


def saved_profile(settings, view_id) -> str | None:
    profile = _saved(settings, view_id).get("profile")
    return profile if profile in ("width", "colour") else None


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
                if left <= low < high <= right:
                    apply(low, high)
        self.measure_value = float(saved.get("measure_value", sum(self.ax.get_ylim()) / 2))
        self.measure_visible = bool(saved.get("measure_visible", True))
        self._dragging = False
        self._selected = None
        self._connections = [
            self.canvas.mpl_connect(name, handler) for name, handler in (
                ("motion_notify_event", self._motion),
                ("button_press_event", self._press),
                ("button_release_event", self._release),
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
                "xlim": tuple(map(float, self.ax.get_xlim())),
                "ylim": tuple(map(float, self.ax.get_ylim())),
                "measure_value": self.measure_value,
                "measure_visible": self.measure_visible,
            }

    def disconnect(self):
        """Detach controls when an application reuses the figure."""
        for cid in self._connections:
            self.canvas.mpl_disconnect(cid)
        self._connections.clear()
        self._detach_artists()
        if self.plot.interaction is self:
            self.plot.interaction = None

    def _detach_artists(self):
        if self._limits is not None:
            registry, x_id, y_id = self._limits
            registry.disconnect(x_id)
            registry.disconnect(y_id)
            self._limits = None
            for artist in (self.line, self.reading, self.tooltip):
                if artist in self.ax.get_children():
                    artist.remove()

    def refresh(self):
        """Reattach controls after a profile change clears the axes."""
        self._detach_artists()
        self._geometry = None
        ax = self.ax
        self.line = ax.axhline(self.measure_value, color="#0369a1", lw=1.3,
                              ls=(0, (5, 2, 1, 2)), zorder=40)
        self.reading = ax.text(0, 0, "", transform=ax.transAxes, va="center", ha="left",
                               color="#075985", fontsize=9, zorder=41, parse_math=False,
                               bbox=dict(fc="#e0f2fe", ec="none", pad=2))
        self.tooltip = ax.annotate(
            "", xy=(0, 0), xycoords="axes fraction", xytext=(0, 0), textcoords="offset points",
            annotation_clip=False, color="white", fontsize=9, zorder=42, visible=False,
            bbox=dict(boxstyle="round,pad=0.45", fc="#172536", ec="white"),
            arrowprops=dict(arrowstyle="-", color="#475569"), parse_math=False)
        for artist in (self.line, self.reading, self.tooltip):
            artist.set_in_layout(False)
        self._limits = (ax.callbacks,
                        ax.callbacks.connect("xlim_changed", self._limits_changed),
                        ax.callbacks.connect("ylim_changed", self._limits_changed))
        self._update_line()
        self._save()
        if self._selected is not None:
            for region, bounds in self._visible():
                if self._selected == self._identity(region):
                    self._inspect(region, bounds)
                    break

    def _limits_changed(self, ax):
        self._update_line()
        self.tooltip.set_visible(False)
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

    def _value(self, value):
        return f"{format_value(value)} {self.plot.unit}".rstrip()

    def _update_line(self):
        lo, hi = self.ax.get_ylim()
        y = (self.measure_value - lo) / (hi - lo)
        self.line.set_ydata([self.measure_value] * 2)
        self.line.set_visible(self.measure_visible and 0 <= y <= 1)
        self.reading.set_visible(self.measure_visible)
        value = self._value(self.measure_value)
        if y > 1:
            value, y = value + " above view", 0.96
        elif y < 0:
            value, y = value + " below view", 0.04
        self.reading.set_position((0.004, y))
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
                    self._boxes.append((region, box))
        return self._boxes

    @staticmethod
    def _identity(region):
        return region.pooled, region.label, region.name

    def _inspect(self, region, box, pointer=None):
        record = region.record
        self._selected = self._identity(region)
        share = region.count / region.total
        percent = "<0.01%" if 0 < share < 0.0001 else f"{share:.2%}"
        lines = [f"{region.label} · {region.name}",
                 f"{region.count:,} of {region.total:,} samples ({percent})"]
        if region.index is not None:
            lo, hi = record["band_lo"][region.index], record["band_hi"][region.index]
            if lo is not None and hi is not None:
                lines.append(f"Band {format_value(lo)} to {self._value(hi)}")
        lines.append(f"Median {self._value(record['median'])} · "
                     f"Range {format_value(record['min'])} to {self._value(record['max'])}")
        if pointer is not None and record["madn"]:
            z = (pointer - record["median"]) / record["madn"]
            lines.append(f"Pointer {self._value(pointer)} · z = {z:.2f}")
        x, y = self.ax.transAxes.inverted().transform(box.get_points().mean(axis=0))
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
            self.canvas.draw_idle()

    def _motion(self, event):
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

    def _key(self, event):
        if event.inaxes is not self.ax and not (event.inaxes is None and len(self.plot.figure.axes) == 1):
            return
        key = (event.key or "").lower()
        if key == "t":
            self.plot.set_profile("colour" if self.plot.profile == "width" else "width")
        elif key == "m":
            self.set_measure(self.measure_value, not self.measure_visible)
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
