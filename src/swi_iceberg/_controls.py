"""Matplotlib widgets for standalone interactive fleet windows."""

from matplotlib.widgets import Button, Slider, TextBox

from .fleet import _clip_scale

from .plot import CURVES, format_value


class FleetControls:
    """Keep the widgets outside the data axes so redraws preserve the controls."""

    def __init__(self, interaction):
        self.owner = interaction
        plot = self.plot = interaction.plot
        self.figure = plot.figure
        self.editor = None
        self.buttons = {}
        self.pt = plot._pt
        self.height = self.figure.bbox.height
        self.texts = []

        def axes(x, y, w, h=26):
            ax = self.figure.add_axes([x/770, 1-(y+h)/self.height, w/770, h/self.height])
            ax.set_navigate(False)
            for spine in ax.spines.values():
                spine.set_color("#cbd5e1")
                spine.set_linewidth(self.pt)
            return ax

        def button(name, label, x, w, action, y=9):
            control = Button(axes(x, y, w), label, hovercolor="#dbeafe")
            control.label.set_fontsize(12*self.pt)
            control.on_clicked(lambda event: action())
            self.buttons[name] = control

        def text(x, y, value, **kwargs):
            artist = self.figure.text(x/770, 1-y/self.height, value, va="center", color="#475569",
                                      fontsize=12*self.pt, parse_math=False, **kwargs)
            self.texts.append(artist)
            return artist

        button("width", "Population by width", 14, 146, lambda: plot.set_profile("width"))
        button("colour", "Heat map", 160, 88, lambda: plot.set_profile("colour"))
        for name, x, w in [("median", 266, 109), ("max", 376, 90), ("min", 467, 90)]:
            button(name, name + " curve", x, w, lambda key=name: self._toggle_curve(key))
        button("only", "Curves only", 558, 92, self._toggle_only)
        button("reset", "Reset zoom", 664, 92, interaction.reset_zoom)
        button("measure", "Measuring line", 14, 120, lambda: interaction.set_measure(
            interaction.measure_value, not interaction.measure_visible), y=44)
        self.measure = Slider(axes(150, 46, 132, 22), "", *plot.ax.get_ylim(),
                              valinit=interaction.measure_value, color="#0284c7")
        self.measure.on_changed(interaction.set_measure)
        self.measure.valtext.set_visible(False)
        self.reading = text(295, 57, "")
        text(404, 57, "Roof")
        clip = plot.clip_multiple
        self.clip = Slider(axes(449, 46, 111, 22), "", min(3, clip), max(10, clip),
                           valinit=clip, valfmt="×%.5g", color="#0284c7")
        # Suppress sub-pixel noise from the axes transform at positions such as ×5.
        self.clip.on_changed(lambda value: plot.set_clip_multiple(float(f"{value:.14g}")))
        self.clip.valtext.set(color="#334155", fontsize=12*self.pt)
        self.roof = TextBox(axes(635, 44, 91), "", color="#f8fafc", hovercolor="#e0f2fe")
        self.roof.text_disp.set(color="#0f172a", fontsize=12*self.pt, parse_math=False)
        self.roof.on_submit(self._submit_roof)
        text(733, 57, plot.unit)
        self.roof_notice = text(755, 77, "", ha="right")
        self.roof_notice.set_fontsize(10*self.pt)
        if plot.data["global"]["min"] == plot.data["global"]["max"]:
            self.clip.set_active(False)
            self.roof.set_active(False)
        button("bands", "Edit bands", 649, 107, self.edit_bands, y=86)
        text(14, 87, "Tooltip decimals")
        self.decimals = Slider(axes(16, 101, 130, 18), "", -1, 6, valstep=1,
                               valinit=-1 if plot.tooltip_decimals is None else plot.tooltip_decimals,
                               valfmt="%d", color="#0284c7")
        self.decimals.on_changed(lambda v: plot.set_tooltip_decimals(None if v < 0 else int(v)))
        self.decimals.valtext.set(color="#334155", fontsize=12*self.pt)
        for slider in (self.clip, self.measure, self.decimals):
            slider.drawon = False
            slider.vline.set_visible(False)

        pooled = plot.data["global"]
        count = len(plot.data["devices"])
        self.summary = text(385, 101, f"{count} {'device' if count == 1 else 'devices'}    ·    "
                            f"{pooled['n']:,} samples    ·    Pooled median "
                            f"{format_value(pooled['median'])} {plot.unit}", ha="center")
        self.hint = text(385, self.height-20,
                         "Wheel zooms values     ·     Shift + wheel zooms columns     ·     Drag the measuring line",
                         ha="center")

    def edit_bands(self):
        from matplotlib import pyplot as plt
        from ._bands import BandEditor
        if self.editor is None or not plt.fignum_exists(self.editor.figure.number):
            self.editor = BandEditor(self.plot)
        if self.editor.figure.canvas.required_interactive_framework:
            self.editor.figure.show()
        else:
            self.editor.figure.canvas.draw_idle()

    def close_editor(self):
        if self.editor is not None:
            from matplotlib import pyplot as plt
            plt.close(self.editor.figure)
            self.editor = None

    def _toggle_curve(self, name):
        plot = self.plot
        selected = set(plot._stats) ^ {name}
        plot._stats = tuple(k for k in CURVES if k in selected)
        if not selected:
            plot._only = False
        plot._redraw()

    def _toggle_only(self):
        plot = self.plot
        plot._only = not plot._only
        if plot._only and not plot._stats:
            plot._stats = tuple(CURVES)
        plot._redraw()

    def _active(self, name, active):
        control = self.buttons[name]
        control.color = "#e0f2fe" if active else "#f8fafc"
        control.ax.set_facecolor(control.color)
        control.label.set_color(CURVES.get(name, "#075985") if active else "#334155")

    @staticmethod
    def _sync(slider, value):
        # Updating a slider to reflect a drag or a zoom must not move the line.
        slider.eventson = False
        try:
            slider.set_val(max(slider.valmin, min(slider.valmax, value)))
        finally:
            slider.eventson = True

    def update_measure(self):
        lo, hi = self.plot.ax.get_ylim()
        if (lo, hi) != (self.measure.valmin, self.measure.valmax):
            self.measure.valmin, self.measure.valmax = lo, hi
            self.measure.ax.set_xlim(lo, hi)
        self._sync(self.measure, self.owner.measure_value)
        self._active("measure", self.owner.measure_visible)
        self.measure.ax.set_visible(self.owner.measure_visible)
        self.reading.set_visible(self.owner.measure_visible)
        self.reading.set_text(f"{format_value(self.owner.measure_value)} {self.plot.unit}")

    def _submit_roof(self, text):
        if text == self._roof_display:
            return
        try:
            self.plot.set_roof(float(text))
        except ValueError:
            self.roof_notice.set_text("Enter a positive limit that leaves a visible range.")
            self.roof_notice.set_color("#b91c1c")
            self.roof.text_disp.set_text(self._roof_display)
        else:
            self.update_roof()
        self.figure.canvas.draw_idle()

    def update_roof(self):
        multiple = self.plot.clip_multiple
        # A typed limit can extend the slider. Keep its range stable while dragging.
        if not self.clip.valmin <= multiple <= self.clip.valmax:
            self.clip.valmin = min(self.clip.valmin, multiple)
            self.clip.valmax = max(self.clip.valmax, multiple)
            self.clip.ax.set_xlim(self.clip.valmin, self.clip.valmax)
        self._sync(self.clip, multiple)
        pooled = self.plot.data["global"]
        requested = self.plot._roof
        limit = requested if requested is not None else multiple * _clip_scale(pooled)
        self._roof_display = (str(requested).removesuffix(".0") if requested is not None
                              else f"{limit:.9g}")
        # Do not submit an automatically formatted reading as a new exact limit.
        self.roof.text_disp.set_text(self._roof_display)
        self.roof.cursor_index = min(self.roof.cursor_index, len(self._roof_display))
        self.roof_notice.set_color("#475569")
        lo, hi = self.plot.limits
        self.roof_notice.set_text(f"Limits {lo:.6g} to {hi:.6g} {self.plot.unit}"
                                  if hi != limit or lo < 0 else "")

    def update_decimals(self):
        value = self.plot.tooltip_decimals
        self._sync(self.decimals, -1 if value is None else value)
        if value is None:
            self.decimals.valtext.set_text("Auto")

    def refresh(self):
        for name in ("width", "colour"):
            self._active(name, self.plot.profile == name)
        for name in CURVES:
            self._active(name, name in self.plot._stats)
        self._active("only", self.plot._only)
        self._active("reset", False)
        self._active("bands", self.plot.band_offsets is not None)
        self.update_roof()
        self.update_decimals()
        self.summary.set_visible(self.plot.profile == "width")
        self.hint.set_visible(self.plot.data["global"]["min"] >= self.plot.limits[0])

    def _widgets(self):
        return (*self.buttons.values(), self.clip, self.roof, self.measure, self.decimals)

    def artists(self):
        yield from self.texts
        for widget in self._widgets():
            yield widget.ax

    def disconnect(self):
        self.close_editor()
        if self.roof.capturekeystrokes:
            self.roof.eventson = False
            self.roof.stop_typing()
        for widget in self._widgets():
            widget.disconnect_events()
            widget.ax.remove()
        for text in self.texts:
            text.remove()
