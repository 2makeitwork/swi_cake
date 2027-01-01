"""Edit one Matplotlib fleet's ranges and width colours without changing its view."""

from matplotlib import pyplot as plt
from matplotlib.colors import to_rgba
from matplotlib.widgets import Button, TextBox

from .plot import BANDS


class BandEditor:
    def __init__(self, plot):
        self.plot = plot
        self.figure = fig = plt.figure(figsize=(5.6, 4.9), facecolor="white")
        self.figure.canvas.mpl_connect("close_event", self._closed)
        fig.canvas.manager.set_window_title("Iceberg Fleet · Edit bands")
        self.buttons, self.offsets, self.colors, self.patches = [], [], [], []

        def axes(x, top, w, h=29):
            ax = fig.add_axes([x/560, 1-(top+h)/490, w/560, h/490])
            ax.set_navigate(False)
            for spine in ax.spines.values():
                spine.set_color("#cbd5e1")
            return ax

        def label(x, y, text, size=9, **kw):
            return fig.text(x/560, 1-y/490, text, va="center", color="#334155",
                            fontsize=size, parse_math=False, **kw)

        def button(x, y, w, name, callback):
            widget = Button(axes(x, y, w), name, color="#f8fafc", hovercolor="#dbeafe")
            widget.label.set(fontsize=9, color="#075985")
            widget.on_clicked(lambda _: callback())
            self.buttons.append(widget)
            return widget

        label(22, 26, "Band boundaries", 11, weight="bold")
        if plot.can_rebin:
            self.madn = button(304, 12, 112, "MADN", lambda: self.select(False))
            self.custom = button(416, 12, 122, "Custom", lambda: self.select(True))
            label(22, 60, "Enter three offsets below and three above each median.")
        else:
            label(22, 60, "This summary has fixed ranges. To change them, plot the raw samples.")
        label(22, 95, "Band", weight="bold")
        self.unit = label(179, 95, "", weight="bold")
        label(350, 95, "Band colour", weight="bold")
        scale = plot.data["global"]["madn"] or 1
        self.values = plot.band_offsets or tuple(float(f"{scale*i:.6g}") for i in (-3, -2, -1, 1, 2, 3))
        for i, (name, color) in enumerate(zip(("Lower outer", "Lower middle", "Lower inner",
                                              "Upper inner", "Upper middle", "Upper outer"),
                                             plot.band_colors)):
            y = 112 + 39*i + (9 if i >= 3 else 0)
            label(22, y+14, name)
            box = TextBox(axes(179, y, 142), "", hovercolor="#eff6ff")
            self.offsets.append(box)
            field = TextBox(axes(350, y, 133), "", initial=color, hovercolor="#eff6ff")
            self.colors.append(field)
            swatch = axes(497, y, 39)
            swatch.set(xticks=[], yticks=[], facecolor=color)
            self.patches.append(swatch)
            field.on_text_change(lambda v, patch=swatch: self.preview(patch, v))
        label(22, 371, "Use hex colours such as #166534. Heat map colours show sample share.")
        self.message = label(22, 401, "", size=8.5)
        button(22, 435, 149, "Default colours", self.reset_colors)
        button(323, 435, 95, "Close", lambda: plt.close(fig))
        button(431, 435, 107, "Apply", self.apply)
        self.manual = False
        self.select(plot.band_offsets is not None)

    def _closed(self, event):
        if self.plot.interaction is not None and self.plot.interaction.controls is not None:
            owner = self.plot.interaction.controls
            if owner.editor is self:
                owner.editor = None

    def preview(self, patch, value):
        try:
            color = to_rgba(value.strip())
        except ValueError:
            color = "#ffffff"
        patch.set_facecolor(color)
        self.figure.canvas.draw_idle()

    def reset_colors(self):
        for field, color in zip(self.colors, BANDS):
            field.set_val(color)
            field.cursor.set_visible(False)
        self.figure.canvas.draw_idle()

    def select(self, manual):
        if self.manual:
            self.values = tuple(box.text for box in self.offsets)
        self.manual = manual
        if self.plot.can_rebin:
            for widget, selected in ((self.custom, manual), (self.madn, not manual)):
                widget.color = "#e0f2fe" if selected else "#f8fafc"
                widget.ax.set_facecolor(widget.color)
        unit = self.plot.unit if manual else "MADN"
        self.unit.set_text(f"Offset ({unit})")
        for box, value in zip(self.offsets, self.values if manual else (-3, -2, -1, 1, 2, 3)):
            enabled = manual and self.plot.can_rebin
            box.set_active(enabled)
            box.color = "white" if enabled else "#f1f5f9"
            box.ax.set_facecolor(box.color)
            box.set_val(str(value))
            box.cursor.set_visible(False)
        self.figure.canvas.draw_idle()

    def apply(self):
        try:
            offsets = tuple(float(box.text) for box in self.offsets) if self.manual else None
            self.plot.set_bands(band_offsets=offsets, band_colors=[f.text.strip() for f in self.colors])
        except ValueError as exc:
            error = ("Enter six valid, opaque colours." if "band_colors" in str(exc) else
                     "Use six increasing offsets, three negative and three positive.")
            self.message.set(text=error, color="#b91c1c")
        else:
            self.message.set(text="Applied to the chart.", color="#166534")
        self.figure.canvas.draw_idle()
