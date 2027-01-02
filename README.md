# swi_iceberg — Iceberg Fleet

Iceberg Fleet is a statistical tool for comparing many distributions in one chart. In the default view, each column resembles a sideways histogram with the pooled distribution in the background. A conventional histogram draws each bar from one bin boundary to the next. Iceberg Fleet draws each band from the smallest to the largest observed value within that bin. Engineers can set band boundaries relative to each device's median to reflect the application's tolerances.

[Open the interactive chart](https://swi-iceberg.swi-energy.com/fleet/) · [Compare histograms and iceberg glyphs](docs/figures/swi_iceberg_vs_distribution.svg) · [Python user manual](docs/swi_iceberg_User_Manual.md)

## What the bands show

Each distribution fits in a single column, called an **iceberg glyph**, so hundreds of groups can share the same vertical scale.

Two groups can have the same median and maximum even when high values are rare in one and frequent in the other. Iceberg Fleet shows **what percentage of each group falls within a given range**. Using percentages makes it possible to compare groups with different sample counts.

Three bands cover intervals below the median and three cover intervals above it. There are two ways to choose their boundaries.

- **Use each group’s spread.** By default, Iceberg Fleet calculates the normalized median absolute deviation (Δ) for each group. It places boundaries at 1Δ, 2Δ and 3Δ on either side of that group’s median.
- **Set distances in the measurement unit.** Supply three negative and three positive offsets from each median. The intervals can differ in size on either side. For example, offsets of −5, −2, −1, +1, +3 and +10 ms put the outer limits 5 ms below and 10 ms above each median.

### A gap between two populated bands

In this example from the 100 MW PV section, the orange and red intervals meet 500 ms above controller `.16`’s median. Both contain replies. The full bins touch on the left. On the right, the gap between the longest delay in the orange band and the shortest in the red band is visible. Each band keeps the same width in both views.

![Controller .16. Full bins meet at 690.078 ms. Drawing the observed ranges reveals a 54.758 ms gap between the orange and red bands.](docs/figures/visual_v14_band_gap.svg)

[Reproduce the gap in the web viewer or Python](docs/swi_iceberg_User_Manual.md#25-reading-a-gap-between-bands)

## Why the choice of bands matters

**Photovoltaic (PV) plants.** A large plant can have hundreds of array controllers. Each latency sample measures the time from sending a command to receiving the controller’s reply. The default bands let engineers compare how often latency exceeds each controller’s median by more than 3Δ. The shared axis shows the actual latencies in milliseconds.

**Real-time control.** When a controller steers a particle beam, one long cycle can delay a critical correction. Smaller, frequent timing errors can also push the beam off course. Because timing tolerances depend on the application, Iceberg Fleet lets you **set the range of each band manually**. For example, an engineer might place boundaries at 5, 10 and 50 µs on either side of the median cycle time to see how often deviations fall in each range.

## How an iceberg glyph is built

This glyph shows **5,138 latency samples** from one PV array controller, labelled C19.

![Controller C19’s latency distribution. The black line marks the median at 1.15 ms. The narrow lower mid band holds 15 samples and the upper cap holds 1,034.](docs/figures/swi_iceberg_glyph_v15.png)

1. **Median.** The black line marks the median of the samples, shown here as 1.15 ms.
2. **Boundaries.** Find each sample’s absolute distance from the median. Multiply the median of those distances by 1.4826 to get the default step Δ, about 0.86 ms here. For custom bands, add the six signed offsets directly to the median.
3. **Height.** Each band extends from the smallest to the largest value observed in its interval. The *Lower mid* band spans about 0.20 ms. The interval below it contains no samples, so it stays blank.
4. **Width or colour.** The *Lower mid* band is narrow because it contains only 15 of 5,138 samples (0.29%). The band immediately above it contains 49.71%. A larger share makes a band wider in the width view or darker in the heat map.
5. **Caps.** The upper and lower caps show the shares beyond the outer boundaries. Here the upper cap represents 1,034 samples (20.12%) above the upper boundary, shown as 3.73 ms. The maximum latency of 11.99 ms exceeds the display limit of 4.28 ms. The strip above the roof represents the 760 samples (14.79%) that exceeded 4.28 ms.

## From one controller to 72

C19 is one of **72 array controllers** at a 250 MW PV plant. Each contributed just over 5,000 samples, for a total of **371,650 latency samples**. The two rows of glyphs show the same controllers in the same order.

The dots above the glyphs mark individual samples of at least 11.545 ms. This threshold is ten times C19’s median latency of 1.1545 ms. The red dots are C19’s samples.

The solid line in each glyph marks that controller’s median latency. The dashed line marks the median of all samples combined. The width view shows the combined distribution in the background. The heat map shows it in the **Pooled** column.

![Latency across 72 PV array controllers. Dots mark 58 samples of at least 11.545 ms. The two rows below show all 371,650 latency samples by band width and by colour.](docs/figures/swi_iceberg_display_profiles_v15.png)

Choose **Population by width** when there is room to see differences in width. Switch to **Population by colour** when columns grow narrow. In the [interactive chart](https://swi-iceberg.swi-energy.com/fleet/?data=array_controllers.json&ultra=1&slot=8&clip=5), hover over a band or focus it with Tab to read its observed range, count and percentage.

[Six controllers with default bands](https://swi-iceberg.swi-energy.com/fleet/?data=devices.json&clip=5) · [The same six with bands in milliseconds](https://swi-iceberg.swi-energy.com/fleet/?data=band-offsets.json&clip=5) · [Set the boundaries in Python](docs/swi_iceberg_User_Manual.md#24-setting-band-boundaries-in-the-measurement-unit)

[100 MW PV section](https://swi-iceberg.swi-energy.com/fleet/?data=100MW.json&profile=colour) · [250 MW PV plant](https://swi-iceberg.swi-energy.com/fleet/?data=250MW.json&profile=colour) · [300 columns](https://swi-iceberg.swi-energy.com/fleet/?data=devices300.json&ultra=1&slot=2&profile=colour) · [Counts and percentages](docs/figures/swi_iceberg_display_profiles.csv) · [How the measurements were collected](docs/swi_iceberg_User_Manual.md#21-measuring-confirmation-time)

## Install and use

Install [swi_iceberg](https://pypi.org/project/swi-iceberg/) from PyPI with Python 3.10 or later. For fleet plots, include the `plot` extra to install Matplotlib.

```bash
python -m pip install "swi_iceberg[plot]"
```

For statistics and single-object rasters only, use the base package.

```bash
python -m pip install swi_iceberg
```

With the `plot` extra installed, pass a mapping of labels to measurements in display order. Each group needs at least 100 samples. This example generates 500 latency samples for each of five devices, draws a heat map and writes the counts and percentages to `delays.csv`.

```python
import numpy as np
from swi_iceberg import plot_fleet

rng = np.random.default_rng(10)
delays = {f"Device {i}": rng.lognormal(mean, 0.35, 500)
          for i, mean in enumerate([0, 0.1, 0.8, 0.05, 0.1], 1)}
plot = plot_fleet(delays, profile="colour", unit="ms")
plot.savefig("delays.pdf")
```

In [the viewer](https://swi-iceberg.swi-energy.com/fleet/) or an interactive Python chart, select **Edit bands**. Keep **MADN** for the default intervals or choose **Custom** to enter six offsets from each median. Choose a colour for each band and select **Apply**. The heat map keeps its scale for sample shares.

With `swi_iceberg` 1.6.0 or later, pass [the six offsets](docs/swi_iceberg_User_Manual.md#24-setting-band-boundaries-in-the-measurement-unit) in the original measurement unit and the six colours in order from low to high. The [millisecond example](https://swi-iceberg.swi-energy.com/fleet/?data=band-offsets.json&clip=5) uses these offsets.

```python
plot = plot_fleet(
    delays, unit="ms",
    band_offsets=(-1, -0.5, -0.25, 0.5, 1, 2),
    band_colors=("#234d71", "#377eb8", "#9ecae1", "#fee08b", "#f46d43", "#a50026"),
)
plot.savefig("custom-bands.svg")
```

For versions 1.9.0 and later, remove the `interactive` keyword from `plot_fleet` calls. Omit `profile` for Population by width. Call `matplotlib.pyplot.show()` to open the controls. Every fleet plot supports inspection, zoom and the measuring line. Use `chart.savefig("fleet.pdf")` to export the chart without the controls. Hover or press Tab to inspect a region. Press T to switch profiles and M to toggle the measuring line. Roll the wheel to zoom the value axis or hold Shift and roll to zoom across devices. Press 0 to reset zoom.

To reproduce the plots from both plants, [download the example scripts and data](https://github.com/2makeitwork/swi_cake/archive/refs/heads/main.zip) and unzip the archive. With the `plot` extra installed, run this command from the extracted folder.

```bash
python examples/plot_fleet.py figures
```

The [script](examples/plot_fleet.py) reads the published latency summaries and sorted samples for the 250 MW plant and the 100 MW PV section. It draws one enlarged glyph and three views of each fleet, one by width, one by colour and one with curves only. It saves each plot as an SVG and writes a CSV of counts and percentages for each heat map.

The base package requires only NumPy. The default bands use JSON schema 1.1. Summaries with manual boundaries use schema 1.2. `swi_iceberg` 1.6.0 uses [visual specification 1.3.3](specification_swi_iceberg_visual.md).

`swi_iceberg` 1.10.0 and the online demo implement [visual specification 1.5](specification_swi_iceberg_visual_v1.5.md). It defines the roof and basement carpets as the shares of samples above and below the shared display limits. Values exactly on either limit stay inside. The topping and seat pad still use each object's own band boundaries.

The red numbers give the maxima above the roof and minima below the basement. Removing the triangles keeps nearby observations visible. In a compact view, a short tick outside the plot marks a crossed limit only when both the number and the carpet are hidden. The [v1.4 specification](specification_swi_iceberg_visual_v1.4.md) documents the earlier drawing rules.

Drag **Roof** continuously or enter a limit in milliseconds and press Enter. In the [100 MW example with a 1,000 ms roof](https://swi-iceberg.swi-energy.com/fleet/?data=100MW.json&profile=width&roof=1000), the strip above `.15` represents the 49 of 494 samples that exceeded 1 s. Use `plot_fleet(delays, roof=1000)` for the same limit in Python. Moving the measuring line leaves both display limits unchanged.

Pass the original samples to `plot_fleet`. To plot a saved v1.5 summary, use `plot_fleet(summary, samples=observations)` with the observations keyed by device label. A question mark indicates that the exact share is unavailable.

[User manual and Python examples](docs/swi_iceberg_User_Manual.md) · [Statistical specification](specification_swi_iceberg.md)

For a custom heat map, pass a light-to-dark RGB `palette` to Python’s `plot_fleet` or `to_raster`, or to the SVG module’s `renderDevices` with the colour profile. Python fleet plots and the web viewer share a palette. Single-glyph rasters default to blue. [Python and JavaScript examples](docs/swi_iceberg_User_Manual.md#31-choosing-heat-map-colours)

© 2026 Sven Pauline, associated with Sheer Will Industry (SWI). [Citation](CITATION.cff) · [Specification and figures (CC BY 4.0)](LICENSE-SPEC) · [Code (Apache-2.0)](LICENSE-CODE)
