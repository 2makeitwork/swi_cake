# swi_iceberg — User Manual

Iceberg Fleet compares distributions of numerical measurements on a shared
vertical scale. Each group of samples forms one column, called an **iceberg
glyph**. The **fleet** is the set of columns. The **pooled distribution**
combines all the samples, so groups with more samples contribute more to it.

This manual covers `swi_iceberg` 1.10.0 and the [interactive viewer](#7-iceberg-fleet-viewer).
Use **Edit bands** to [change the ranges and colours](#24-setting-band-boundaries-in-the-measurement-unit)
or keep the default MADN intervals.

## How to read a column

The examples use **latency** at photovoltaic (PV) plants. One latency sample
measures the time from sending a command to receiving an array controller’s
matching positive reply. The same functions accept other quantities, such as
cycle times measured in microseconds. Use one measurement unit across all
columns of a chart.

The column below shows 5,138 latency samples for one controller, labelled
C19 in the example data. The dashed line marks the pooled median across
all 72 controllers at the plant.

![C19’s median latency is 1.15 ms. The widest band contains 2,554 samples and the upper cap represents 1,034 samples.](figures/swi_iceberg_glyph_v15.png)

The solid line marks the group’s median. By default, the library divides the
values around it into three intervals below and three above. To calculate the
step between boundaries, find each sample’s absolute distance from the median.
The median of those distances is the **median absolute deviation (MAD)**.
Multiplying MAD by 1.4826 gives the **normalized median absolute deviation
(MADN)**, written as Δ. The default boundaries lie at 1Δ, 2Δ and 3Δ on each
side of the median. Custom boundaries can be unevenly spaced.

- Each occupied interval appears as a **band** extending from its smallest
  to its largest observed value. Empty intervals stay blank. A
  [gap between two populated bands](#25-reading-a-gap-between-bands) can
  also appear when no samples lie near their shared boundary.
- The **share** of a band is its sample count divided by the group’s total
  sample count. Larger shares make bands wider in the width view or darker
  in the heat map.
- Samples below the lowest boundary form the **lower tail**. Those above
  the highest boundary form the **upper tail**. The lower and upper caps
  show their shares. The viewer calls these regions *seat pad* and *topping*.
- The chart has separate display limits, called the *roof* and *basement*.
  The *roof carpet* shows the share of samples strictly above the roof.
  The *basement carpet* shows the share strictly below the basement. Values
  on either limit stay inside. Both shares use all samples in the column.
  Moving a limit changes which samples the carpet counts. Changing the band
  boundaries leaves the carpet counts unchanged.

For C19, the lower middle band spans 0.002 to 0.199 ms and contains
15 of 5,138 samples (0.29%). The adjacent band just below the median
contains 2,554 samples (49.71%). The lowest interval is empty, so only
five of the six bands appear.

See the [statistical specification](../specification_swi_iceberg.md) for the
calculations and the [visual specification](../specification_swi_iceberg_visual_v1.5.md)
for the drawing rules.

---

## 1. Install

Install [swi_iceberg](https://pypi.org/project/swi-iceberg/) from PyPI with Python 3.10 or later. For fleet plots, include the `plot` extra to install Matplotlib.

```bash
python -m pip install "swi_iceberg[plot]"
```

The base package uses NumPy and can calculate statistics and draw a single
distribution as text or an array of pixels.

```bash
python -m pip install swi_iceberg
```

```python
from swi_iceberg import build_iceberg, IcebergFeed, IcebergPipeline
from swi_iceberg import to_ascii, to_json, to_raster, global_zone_index
```

### 1.1 Plot a fleet in Python

`plot_fleet` accepts a mapping of labels to one-dimensional arrays. The columns
follow the order of the labels. Each group needs at least 100 finite samples.
`build_fleet` computes a summary for each group and another for all samples
combined. Pass its result or a saved fleet summary loaded from JSON to draw
several views without recalculating the statistics.

This example downloads sorted latency samples in milliseconds from the
[2makeitwork/swi_cake repository](https://github.com/2makeitwork/swi_cake).
It covers 48 controllers in a 100 MW PV section.
Run it in any writable folder after installing `swi_iceberg[plot]`.

```python
import json
from urllib.request import urlopen
from matplotlib import pyplot as plt
from swi_iceberg import plot_fleet

url = "https://raw.githubusercontent.com/2makeitwork/swi_cake/main/docs/samples/100MW.json"
with urlopen(url, timeout=30) as source:
    fleet = json.load(source)
chart = plot_fleet(fleet, profile="colour", curves=("median",))
chart.savefig("plant.svg")
chart.set_profile("width")
chart.savefig("plant.pdf")
plt.close(chart.figure)
```

`chart.savefig` writes a CSV file beside each heat map. Each row gives the
band or tail, its count, the total sample count, its percentage and the
available observed limits. Carpet rows give the comparison and the display
limit. They overlap the bands and tails. Exclude them when summing counts.
`fleet_table(fleet)` returns the partition alone.

For a saved v1.5 summary, use `plot_fleet(summary, samples=fleet)` with
the original measurements in the same units, keyed by device label. This
also works when the summary shows a subset of a larger pooled fleet.
A question mark indicates that the summary alone cannot establish
the share. Saved v1.4 summaries load with a warning about the new
drawing rules. For earlier editions, rebuild from the original
observations with `build_fleet`.

The red numbers give the maximum above the roof and the minimum below
the basement. Both remain available in curves-only mode, which omits
the carpets. If a column is too narrow for a number and has no carpet
at that limit, a short tick outside the plot marks the crossing.
Version 1.5 of the visual specification removes the triangles so that
samples close to the limits remain visible.

- `profile="width"` shows the pooled distribution in the background.
  `profile="colour"` puts it in a separate Pooled column. A custom
  `palette` uses the same RGB format as `to_raster` in section 3.1.
- With raw samples, `band_offsets` sets three boundaries below and three
  above each median. Omit it for the default steps of one MADN.
- For these distributions with positive medians, `clip_multiple=3` sets the upper
  display limit to three times the pooled median, capped at the observed
  maximum. The 250 MW plant example uses 5 to keep every upper cap visible.
- To set an exact limit, pass `roof=1000` for samples in milliseconds or use
  `chart.set_roof(1000)` on an existing chart. Use either `roof` or
  `clip_multiple`. The roof and basement stop at the smaller of the given
  magnitude and the observed extreme on each side. For example, the range
  for the 100 MW data becomes 1.142 to 1,000 ms.
- `unit` labels the value axis and defaults to `"ms"`. It performs no conversion.
- `curves` accepts `"median"`, `"max"` and `"min"`. Set `curves_only=True`
  to show the pooled distribution, the curves and labels for values outside
  the display limits while hiding individual columns and carpets. In this
  mode all three curves appear if none are named.
- `slot_px` sets the horizontal space per column in pixels. Pass `ax`
  to draw inside a Matplotlib `Axes` object. The result exposes `ax`, `figure`,
  `regions` (including their Matplotlib objects and counts) and `curves`.
  With `decorate=False`, the caller supplies outer labels, extreme values and legends.

### 1.2 Inspect a band or measure latency

Continue with the `fleet` samples from section 1.1 in an interactive
Matplotlib window. A static notebook image or a saved PDF only shows
the exported view.

```python
settings = {}
chart = plot_fleet(fleet, settings=settings,
                   view_id="100MW/confirmation-time")
plt.show()
```

Starting with 1.9.0, omit the former `interactive` keyword. The controls
are always available in a standalone Matplotlib window with a GUI backend.
Use `chart.savefig("fleet.pdf")` to save the chart without the controls,
tooltip or measuring line. The open window keeps its current settings.

In a standalone window, select **Edit bands** to change the intervals or colours.
You can also adjust the profile, curves, measuring line and display limits. If you supply your own axes, the keyboard and pointer
controls work inside those axes.
The [100 MW web example](https://swi-iceberg.swi-energy.com/fleet/?data=100MW.json&profile=width&ultra=1&slot=16&clip=3)
uses 16 pixels per column and a display limit of three times the pooled median.
For the 250 MW example,
use `slot_px=12, clip_multiple=5`. The Python library chooses the initial
spacing from the number of columns. It defaults to a multiplier of 3
regardless of the input file.

In the web viewer and the standalone Python window, drag the roof slider
to vary the multiplier continuously. For an exact limit, enter `1000` in
**Roof** and press Enter. A positive limit must leave a visible range.
The [100 MW example at 1,000 ms](https://swi-iceberg.swi-energy.com/fleet/?data=100MW.json&profile=width&roof=1000)
shows 49 of 494 samples above the roof at `.15`. Moving the measuring line
leaves the roof and the counts unchanged. A web link can specify the
limit in milliseconds with `roof=1000` or a multiplier with `clip=5.25`.

Hover over a band, cap or carpet, or use Tab and Shift+Tab to move between
regions. Even a narrow band responds across its column at that height.
The tooltip reports the observed range for a band and the cutoff for a tail.
It also shows the count, percentage, median and full range. For MADN
bands, `z` is the value at the pointer minus the group median, divided
by the group’s MADN. With `band_offsets`, the tooltip gives that difference
in the measurement unit. Press Escape to dismiss the tooltip.

Use **Tooltip decimals** in the standalone window or pass
`tooltip_decimals=3` to `plot_fleet(...)` to display
measurements with three decimal places. Choose any integer from 0 to 6.
To change an open plot, call `chart.set_tooltip_decimals(4)`.
Use `chart.set_tooltip_decimals(None)` to return to **Auto**.

Roll the wheel to zoom around the value under the pointer. Hold Shift and roll to zoom
across columns. Use the Matplotlib pan tool to move the view. Press 0 or
choose **Reset zoom** to show the full display range.

Press T to switch profiles. Press M to show or hide the measuring line.
Drag the line or press + or − to move it by one percent of the visible range.
A reading outside the current axis limits remains available above or below
the view. Reuse the same settings mapping and view ID to restore the profile,
band colours and offsets, tooltip decimals, curves, roof or clip multiplier, axis limits,
measurement and visibility.
To retain settings across restarts, have your application save and reload
this mapping. Use a separate ID for each view and measurement source.

### 1.3 Reproduce the plant plots

The example scripts and data are separate from the installed package.
[Download the current swi_cake source archive](https://github.com/2makeitwork/swi_cake/archive/refs/heads/main.zip)
and unzip it. With the `plot` extra installed, run this command from the
extracted `swi_cake-main` folder.

```bash
python examples/plot_fleet.py figures
```

The [script](../examples/plot_fleet.py) uses [250MW.json](fleet/250MW.json)
and [100MW.json](fleet/100MW.json). These summaries identify controllers
by the last part of their network address. The first plot enlarges the
column labelled `.21` at the 250 MW plant and keeps the pooled distribution
of all 72 controllers. For each plant the script also writes three SVG files
showing Population by width, Heat map and Curves only, plus a CSV file
for the heat map.

---

## 2. Summarize one group with `build_iceberg`

The [sample file](../examples/array_controller_confirmation_times_us.json.gz)
uses anonymous labels `C01` through `C72` for the 72 array controllers at the
250 MW plant. Each label identifies an array of recorded latencies in
microseconds. This example selects one controller, `C64`, and converts its
samples to milliseconds.

Run the Python examples in order from the folder in section 1.3, starting
with the imports in section 1.

```python
import gzip
import json
import numpy as np

with gzip.open("examples/array_controller_confirmation_times_us.json.gz", "rt") as source:
    confirmation_times_us = json.load(source)

values = np.asarray(confirmation_times_us["C64"]) / 1000
glyph = build_iceberg(values, resolution=1.0, z_min=-3.0, z_max=3.0)
print(glyph.n, glyph.median, glyph.population.tolist(), glyph.topping)
# 5168 0.633 [0, 7, 2576, 352, 234, 226] 1773
```

| Argument | Meaning | Default |
|---|---|---|
| `values` | numerical samples, including negative values | — |
| `resolution` | interval size in MADN (Δ) units | `1.0` gives six bands from −3Δ to +3Δ |
| `z_min`, `z_max` | outer boundaries relative to the median in MADN units | `-3.0`, `3.0` |
| `band_offsets` | six increasing signed distances from the median in the measurement unit | `None` uses MADN |

The returned `IcebergGlyph` contains these statistics.

| Field | Meaning |
|---|---|
| `n` | sample count |
| `median`, `madn` | sample median and normalized median absolute deviation (1.4826 × MAD) |
| `population` | `uint32` counts per band, from lowest to highest |
| `edges`, `edge_unit` | boundaries relative to the median in MADN units (`"madn"`) or measurement units (`"sample"`) |
| `band_limits` | seven absolute boundaries for `band_offsets`, otherwise `None` |
| `band_lo`, `band_hi` | smallest and largest sample in each band, or NaN for an empty band |
| `lower`, `upper` | outer limits in the measurement unit |
| `topping`, `bottoming` | counts strictly above the upper limit and below the lower limit |
| `mode`, `value` | `"collapsed"` and the median for MADN bands with zero MADN, otherwise `"normal"` and `None` |
| `.normalized` | `population / n` |

With the default boundaries, zero MADN leaves no intervals of positive
length. The column collapses to a line at the median. The two tail counts
still record samples strictly above and below it.

The function raises `InsufficientDataError` below 100 samples and `ValueError`
for nonfinite parameters, nonpositive resolution, `z_max <= z_min` or invalid
[custom boundaries](#24-setting-band-boundaries-in-the-measurement-unit).

### 2.1 Measuring confirmation time

At the 250 MW plant, the automatic generation control system sends each array
controller its own active power target. The latency measured here is the
**confirmation time**. It includes communication and processing at the array
controller. Determining when the array reached the requested power requires
separate power measurements.

For each command, subtract the time the system sent the command from the time
it received the matching positive reply. Starting each measurement separately
matters because commands leave at different times. In one group of 72 commands,
the system sent controller C64 its target 217.972 ms after it sent controller
C19 its target. C64 replied last and had the shortest latency in that group,
**0.309 ms**. C19’s latency was **10.602 ms**.

The [compressed JSON file](../examples/array_controller_confirmation_times_us.json.gz)
stores integer microseconds in command order. The anonymous identifiers
follow numeric endpoint order. The file omits network addresses, command
values, individual timestamps, site names and packet filenames.

SWI View supplied the samples for 7 December 2026. The first and last
included commands occurred at 00:03:09 and 05:00:07 UTC, respectively
(times shown to whole seconds). The selection includes only downstream
active power commands sent to the array controllers. They use the
IEC 60870-5-104 protocol, command type 50, information object address 25099.
A matching reply is a positive activation confirmation for the command.

| Selection | Count |
|---|---:|
| Downstream commands | 371,677 |
| No confirmation within the matching window | 27 |
| Ambiguous matches | 0 |
| Latency samples used in the full fleet | 371,650 |

The SWI View export used the `swiBeta` storage engine with `anchor=actcon`
and `sampleSet=unambiguous`. Each exported latency (`h1Ms`) matched the
difference between the confirmation and command timestamps at microsecond precision. The
individual and pooled distributions agree with the separate SWI View fleet
query over the same selection.

**Clock alignment.** SWI View flagged latencies below 1 ms when the command
and reply came from different capture files. Clock alignment has not been
verified for those pairs. The examples retain all 41 zero values. Equal
timestamps do not establish an instantaneous response.

The first calculation below pools all 72 controllers. The second compares
two counts for C64, using the upper display limit of **2.631 ms** from the
[six-controller chart](#71-six-selected-array-controllers) and C64’s own
upper band boundary of about **2.03 ms**.

```python
pooled = np.concatenate(list(confirmation_times_us.values())) / 1000
fleet = build_iceberg(pooled)
print(fleet.n, fleet.median, fleet.topping)
# 371650 0.856 97564
print(np.count_nonzero(values > 2.631), np.count_nonzero(values > glyph.upper))
# 1455 1773
```

### 2.2 Counting latency samples at or above a common threshold

The histogram groups all 371,650 latency samples into intervals of 0.1 ms.
Its tallest bar contains **71,110 samples** from 0.4 ms up to, but excluding,
0.5 ms. At the smaller peak, **1,695 samples** fall between 10.4 ms
and 10.5 ms, excluding 10.5 ms. The inset shows the bars from 10 ms onwards
on a larger scale.

![Latency samples from all 72 array controllers. The inset expands the count scale for latencies of at least 10 ms.](figures/swi_iceberg_confirmation_times.svg)

To count samples at or above a common threshold, apply the same value to
every controller. The [fleet figure](figures/swi_iceberg_display_profiles_v15.png)
uses **11.545 ms**, ten times C19’s median of 1.1545 ms. Its dots mark
58 samples from 27 controllers. Three belong to C19 and measure 11.754,
11.781 and 11.986 ms. The code also counts samples at or above ten times
each controller’s own median, then finds the smallest of those 72 counts.

```python
by_controller = {k: np.asarray(v) for k, v in confirmation_times_us.items()}
cutoff_us = 10 * np.median(by_controller["C19"])
counts = [np.count_nonzero(t >= cutoff_us) for t in by_controller.values()]
print(cutoff_us, sum(counts), np.count_nonzero(counts))  # 11545.0 58 27
print(min(np.count_nonzero(t >= 10 * np.median(t)) for t in by_controller.values()))  # 3
all_us = np.concatenate(list(by_controller.values()))
bars = np.bincount(all_us // 100)  # Each bar spans 100 microseconds.
print(bars[4], bars[104])                                    # 71110 1695
print(np.count_nonzero((7000 <= all_us) & (all_us < 10000)))  # 71
print(np.count_nonzero(all_us >= 10000))                     # 4901
```

At a threshold of **10 ms**, the count is 4,901 samples across the fleet.
All 72 controllers had samples at or above this threshold in each of the
five clock hours starting at 00:00 UTC.
This hourly check used the original command timestamps, which the anonymous
file omits. The full distribution also includes 155 matches from the first
few seconds after 05:00 UTC. Both thresholds illustrate counting methods.
The project’s timing requirements would have to be specified separately.

### 2.3 Counting samples in command order

Shuffling the latency samples leaves each column unchanged. Calculations
that depend on the sequence require the original command order. For C64,
1,773 of 5,168 samples (34.31%) exceed its upper boundary of about 2.03 ms.
For each of those 1,773 samples, look two matched commands ahead. In 172
cases (9.70%), the later sample also exceeds the boundary.

```python
above = values > glyph.upper
print(values.mean().round(3), values.max())  # 1.737 11.211
print(above.sum(), len(above))              # 1773 5168
print((above[:-2] & above[2:]).sum(), above[:-2].sum())  # 172 1773
```

These percentages describe the recorded sequence. They do not establish
how often the same pattern will occur in future operation.

### 2.4 Setting band boundaries in the measurement unit

Use `band_offsets` when a particular distance from the median matters to
the application. Pass six finite, increasing values in the measurement
unit. The first three must be negative and the last three positive.
The library inserts zero for the median. The distances can differ on
the two sides.

For example, to compare the variability of real-time controllers, measure
each cycle in microseconds. Setting `band_offsets=(-50, -10, -5, 5, 10, 50)`
puts each outer boundary 50 µs from that controller’s median cycle time.
The two tail counts give the number of cycles more than 50 µs below or
above that median. If the application specifies a fixed target cycle time,
compare samples directly with the limits around that target. A controller’s
observed median can differ from its target.

Select **Edit bands** in the interactive chart. In **MADN** mode you can edit
colours while keeping the default ranges. **Custom** starts with suggested
offsets based on the pooled MADN. Set the three lower and three upper offsets
in increasing order, then select **Apply**. For each band the editable
boundary is the one farther from the median. Adjacent bands share the
other boundary. The median itself stays fixed.

In Python, pass six opaque Matplotlib colours to `band_colors` in order from
the lowest interval to the highest. You can also change an existing plot.

```python
import json
from urllib.request import urlopen
from matplotlib import pyplot as plt
from swi_iceberg import plot_fleet

url = "https://raw.githubusercontent.com/2makeitwork/swi_cake/main/docs/samples/100MW.json"
with urlopen(url, timeout=30) as source:
    delays = json.load(source)
chart = plot_fleet(delays)
chart.set_bands(
    band_offsets=(-150, -100, -50, 50, 100, 150),
    band_colors=("#234d71", "#377eb8", "#9ecae1", "#fee08b", "#f46d43", "#a50026"),
)
plt.show()
```

This example uses the 100 MW samples from section 1.1. In **Population by
width**, the first band above each median is pale yellow. The heat map uses
the same ranges and encodes sample share by colour. Use
`chart.set_bands(band_offsets=None)` to restore MADN and
`chart.set_bands(band_colors=None)` to restore the original colours.
Omitted options retain their current values. You can recolour a saved
summary. To change ranges, pass the original samples to `plot_fleet`.

For the next example, download the repository as in section 1.3 and run the
code from its root with `swi_iceberg[plot]` installed. This example selects six
PV array controllers from the sample file and sets the upper boundary
**2 ms above each controller’s median latency**. Compare the result with the
[same controllers using default boundaries](https://swi-iceberg.swi-energy.com/fleet/?data=devices.json&clip=5).

```python
import gzip
import json
import numpy as np
from swi_iceberg import build_fleet, build_iceberg, fleet_table, plot_fleet

with gzip.open("examples/array_controller_confirmation_times_us.json.gz", "rt") as source:
    times_us = json.load(source)
labels = ("C10", "C18", "C19", "C54", "C59", "C64")
times_ms = {name: np.asarray(times_us[name]) / 1000 for name in labels}
offsets = (-1, -0.5, -0.25, 0.5, 1, 2)

c19 = build_iceberg(times_ms["C19"], band_offsets=offsets)
print(c19.band_limits.tolist())
# [0.1545, 0.6545, 0.9045, 1.1545, 1.6545, 2.1545, 3.1545]
print(c19.bottoming, c19.population.tolist(), c19.topping)
# 11 [1654, 692, 212, 405, 282, 550] 1332

summary = build_fleet(times_ms, band_offsets=offsets)
rows = fleet_table(summary, unit="ms")
chart = plot_fleet(summary, samples=times_ms, unit="ms", clip_multiple=5)
chart.savefig("bands-in-ms.svg")
```

For C19 the upper limit is **1.1545 + 2 = 3.1545 ms**. For C64 it is
**0.633 + 2 = 2.633 ms**. The pooled column uses all 30,994 samples and its
own median of 0.877 ms. [Compare the columns in the viewer](https://swi-iceberg.swi-energy.com/fleet/?data=band-offsets.json&clip=5).
For a fixed deadline of 2 ms from the command, count latency samples
above 2 ms directly. For C19, `np.count_nonzero(times_ms["C19"] > 2)` gives
1,956 samples (38.07%). The upper tail above 3.1545 ms contains 1,332 (25.92%).

- A sample on a shared boundary enters the higher band. A sample equal
  to either outer limit stays inside. Only values strictly outside count
  towards the tails. Empty bands have a count of zero.
- The offsets use the same unit as the input. For microsecond samples the
  equivalent offsets are `(-1000, -500, -250, 500, 1000, 2000)`. The `unit`
  label performs no conversion. Changing `clip_multiple` affects the visible
  range and leaves the counts unchanged.
- Keep `resolution`, `z_min` and `z_max` at their defaults when supplying
  offsets. The library still measures MADN. Even when MADN is zero, the
  supplied distances define all six intervals.
- `plot_fleet` and `fleet_table` also accept `band_offsets` directly with
  raw samples. A saved summary already contains its boundaries. Changing
  them requires the original samples.
- `IcebergFeed(band_offsets=offsets)` and `IcebergPipeline(band_offsets=offsets)`
  retain the six distances and apply them to the current median each time
  you call `glyph()`. For a pooled zone lookup, pass the same `band_offsets`
  to `global_zone_index`.

In **Six array controllers · bands in milliseconds**, set **Roof / basement clip**
to **×5**. C19’s upper cap counts **1,332 of 5,138 samples (25.92%)**
above 3.1545 ms. The roof carpet counts **693 (13.49%)** above 4.385 ms.
The two readings exactly at the roof stay inside.

At **×3** the roof drops to 2.631 ms. The upper cap is now beyond the
visible range. The carpet counts **1,628 (31.69%)** above the new roof,
including some samples from the upper outer band.

At **×5**, set **Tooltip decimals** to **3** to display the cap boundary
as **3.155 ms**. Choose **4** or **Auto** to see **3.1545 ms**. Only the
printed precision changes.

![C19’s roof carpet shows 693 of 5,138 samples above 4.385 ms.](figures/manual_band_offsets.png)

### 2.5 Reading a gap between bands

In the [100 MW PV section](samples/100MW.json), controller `.16` has a
median delay of 190.078 ms. Two intervals meet at 690.078 ms, exactly
500 ms above that median. The longest delay in the lower interval was
674.432 ms. The shortest in the next was 729.190 ms.

![Both intervals contain samples. Their observed ranges leave a 54.758 ms gap around the shared boundary.](figures/visual_v14_band_gap.svg)

The gap shows a range of delay values with no observations. It says
nothing about when the controller sent its replies. A band shows only
its two endpoints and sample share, so a gap entirely inside one band
will not appear.

**In the web viewer**

1. Open the [100 MW chart with a 1,000 ms roof](https://swi-iceberg.swi-energy.com/fleet/?data=100MW.json&profile=width&roof=1000&tooltipDecimals=3).
2. Select **Edit bands** and **Custom (ms)**. Enter `-1000`, `-500`, `-100`
   below the median and `100`, `500`, `1000` above it. Select **Apply**.
3. At `.16`, inspect the **Upper middle** and **Upper outer** bands.
   With the default colours these are orange and red. Compare the top
   of the orange band with the bottom of the red band.

**In Python**

Run this example from the repository root with `swi_iceberg[plot]`
installed. The two counts refer to the entire intervals, including
samples above the roof.

```python
import json
from pathlib import Path
from matplotlib import pyplot as plt
from swi_iceberg import build_iceberg, plot_fleet

delays = json.loads(Path("docs/samples/100MW.json").read_text())
offsets = (-1000, -500, -100, 100, 500, 1000)
glyph = build_iceberg(delays[".16"], band_offsets=offsets)
print(glyph.population[4:6].tolist())  # [73, 3]
print(f"{glyph.band_lo[5] - glyph.band_hi[4]:.3f} ms")  # 54.758 ms

chart = plot_fleet(delays, band_offsets=offsets, profile="width", roof=1000)
plt.show()
```

---

## 3. Rendering helpers

These examples use the C64 summary (`glyph`) and latency samples (`values`)
from section 2.

```python
print(to_ascii(glyph))
record = to_json(glyph, data_min=values.min(), data_max=values.max())
image = to_raster(glyph, height_px=120, width_px=24, profile="colour")
```

- `to_ascii(glyph, width=40, profile="width")` draws the bands as text from
  highest to lowest. Longer rows indicate larger sample shares. Each row
  gives the observed range for that band. In collapsed mode the function
  draws the median line without displaying the tail counts. For an equal-width
  text rendering, use `profile="colour"`. Character shade represents the share,
  and each body band and tail is labelled with its count and percentage.
- `to_json(glyph, data_min=..., data_max=...)` returns a dictionary of
  statistics suitable for saving as JSON. Supply the observed minimum and
  maximum so the viewer can mark values beyond the display limits.
  Omitted extremes become `null` in JSON. The default summary contains
  `mode, n, median, madn, resolution, z_min, z_max, lower, upper, edges, population,
  normalized, band_lo, band_hi, topping, bottoming, value, min, max, spec_version,
  display_version`.
  NaN ranges serialize to `null`. Default MADN summaries retain JSON schema
  1.1 (`SPEC_VERSION`). Summaries made with `band_offsets` use schema 1.2
  (`OFFSET_SPEC_VERSION`). These carry `edge_unit="sample"`, the seven signed
  `edges` including zero, and the seven absolute `band_limits`. The three
  MADN settings `resolution`, `z_min` and `z_max` are `null`. Both schemas
  use display version 1.5 (`DISPLAY_VERSION`). Use a reader that supports
  the schema in the file. The SVG module accepts `unit` for labelling
  measurements and defaults to milliseconds. The web viewer uses milliseconds.
- `to_raster(glyph, height_px, width_px)` returns a two-dimensional `uint8`
  array of pixels in the width profile. With `profile="colour"` it returns an RGB `uint8` array of shape
  `(height_px, width_px, 3)` on a white background. Occupied bands span their
  observed values vertically, higher values at the top. Tail caps use the same
  square-root percentage scale as the fleet viewer. Use the text rendering
  alongside a colour bitmap for the sample counts and percentages.

### 3.1 Choosing heat map colours

Python fleet plots, their exports and the web viewer share a yellow, teal
and navy scale. Single-glyph rasters default to blue. To use the fleet
colours for a raster, pass `palette=FLEET_PALETTE` to `to_raster`.

Pass `palette` with `profile="colour"` to set the colours for one drawing.
Supply at least two RGB triples with integer channels from 0 to 255.
Choose colours from light to dark so larger shares appear darker. Keep the
lightest colour visible on white. Use the same palette for all groups you
want to compare. The width profile ignores this option.

```python
palette = [(246, 230, 140), (106, 202, 136), (15, 143, 135),
           (10, 75, 132), (9, 25, 66)]
image = to_raster(glyph, 120, 24, profile="colour", palette=palette)
```

The [SVG drawing module](fleet/devices-svg.mjs) takes the same RGB values
in `renderDevices`. Run this example as an ES module in the repository root
with Node.js 24. The renderer reads the fleet data and returns SVG text.

```js
import { readFileSync, writeFileSync } from "node:fs";
import { renderDevices } from "./docs/fleet/devices-svg.mjs";

const fleet = JSON.parse(readFileSync("docs/fleet/devices.json", "utf8"));
const palette = [[246,230,140], [106,202,136], [15,143,135], [10,75,132], [9,25,66]];
const plant = JSON.parse(readFileSync("docs/samples/250MW.json", "utf8"));
const samples = Object.fromEntries(Object.values(plant).map((values, i) =>
  ["C" + String(i+1).padStart(2, "0"), values]));
const svg = renderDevices(fleet, { samples, profile: "colour", palette });
writeFileSync("heat-map.svg", svg);
```

The renderer interpolates the colours at equal intervals along the square
root of the sample share. For five colours the stops represent 0%, 6.25%,
25%, 56.25% and 100%. Bands, caps, carpets, the Pooled column and
the legend all use that mapping. The palette leaves the JSON data unchanged.

For a separate legend, pass `externalLegend: true` and import `shareScale`
from the same module. Each entry in `shareScale(palette).stops` gives a
gradient `offset` from 0 to 1 and a CSS `colour`. Place a tick for a percentage
`p` at `Math.sqrt(p / 100)`. Use `shareColour(share, palette)` to look up
one colour for a share between 0 and 1.

---

## 4. Add samples one at a time with `IcebergFeed`

Start with 100 samples, then add each new value as it arrives. This example
uses the same C64 samples as the batch calculation in section 2.

```python
feed = IcebergFeed()
feed.feed_batch(values[:100])
for confirmation_ms in values[100:]:
    feed.feed_one(confirmation_ms)
assert feed.n == 5168 and feed.glyph().topping == 1773
feed.reset()
```

`IcebergFeed` stores all samples in sorted order. It reads the middle value
or averages the middle pair to find the median. Calling `glyph()` recalculates
MADN, boundaries and counts using the current samples. Calling `reset()`
clears the samples.

---

## 5. Process samples at intervals with `IcebergPipeline`

`submit()` accepts a single sample or a batch and keeps it in a buffer.
After `start()`, a background thread processes all waiting samples every
`flush_interval` seconds (default 2). Call `flush()` to process them immediately.

```python
pipe = IcebergPipeline(flush_interval=2.0)
pipe.start()
try:
    pipe.submit(values[:100])
    pipe.submit(values[100:])
    pipe.flush()
    print(pipe.n, pipe.glyph().median)  # 5168 0.633
finally:
    pipe.stop()
```

`pipe.n` counts processed samples. `pipe.pending` counts samples waiting in the
buffer. `glyph()` uses only the processed samples. Calling `stop()` leaves
buffered samples in place. Calling `reset()` clears both sets.

---

## 6. Zone helper

The viewer can filter columns by where their medians fall among the six
bands of the pooled distribution. Each filter corresponds to a **zone**,
numbered 0 to 5 from lowest to highest. This example uses the C64
summary from section 2 and the pooled summary from section 2.1.

```python
print(global_zone_index(glyph.median, fleet.median, fleet.madn))  # 2
```

C64’s median is in zone 2, immediately below the full fleet median.
The default filter includes the lower edge and excludes the upper edge of
each zone. The helper returns `None` outside the zones or when MADN is zero. With
`band_offsets`, both outer limits are included and the filter works even
when MADN is zero. Filtering determines which columns appear. The sample
counts remain unchanged.

---

## 7. Iceberg Fleet viewer

Open the [fleet viewer](https://swi-iceberg.swi-energy.com/fleet/) or
serve the checked-out `docs/` folder locally. Run this command from the
repository root, then open <http://127.0.0.1:8123/fleet/>.

```bash
python -m http.server 8123 --bind 127.0.0.1 --directory docs
```

The viewer opens on the **100 MW PV section** with 48 controllers and 23,705
latency samples. Select **250 MW PV plant** for 72 controllers and 371,650
latency samples. In these two examples the last part of each controller’s
network address identifies its column. Under
**Display profile**, choose **Population by width** or **Heat map**.
The two plants use the same colour scale. Each percentage uses the sample
count for that controller. The **Pooled** column uses all samples in that fleet.

With the default MADN intervals in the [100 MW heat map](https://swi-iceberg.swi-energy.com/fleet/?data=100MW.json&profile=colour&clip=3),
compare controller `.2`’s upper cap, which contains 94 of 493 samples,
with its roof carpet, which contains 90. For `.15`, the upper tail is empty
and the carpet shows the 181 of 494 samples above 560.292 ms. All of those
samples fall inside the controller’s own bands.

Hover, tap or use Tab to read a band’s observed range or a cap’s cutoff.
The full range and median refer to all samples in the selected column.
Over a band, the pointer reading gives the value at the cursor and its
distance from the median in MADN units. With custom boundaries this distance
is in milliseconds. The band count and share stay the same when you zoom.
**Edit bands** opens six fields and six colour swatches. Choose **Custom (ms)**
to edit offsets. Select **Apply** to recount the samples and redraw the chart.
Choose **MADN** and **Default colours**, then **Apply**, to reset both.
The viewer saves the choices separately for each dataset in this browser.

The chart reads the saved summary and loads sorted samples in milliseconds
to count values beyond the display limits. For example, see the
[100 MW section](samples/100MW.json) or [250 MW plant](samples/250MW.json).
Each file contains controller labels and sorted values without timestamps or
command order. The viewer reuses the samples while the page stays open.

### Viewing individual latency samples

The [example with all 72 array controllers](https://swi-iceberg.swi-energy.com/fleet/?data=array_controllers.json&ultra=1&slot=8&clip=5)
uses the anonymous labels C01–C72 from the [sample file](../examples/array_controller_confirmation_times_us.json.gz).
The upper chart shows **58 samples from 27 array controllers**. Each dot
marks a latency of at least **11.545 ms**, ten times C19’s median. The
three red dots belong to C19. Hover over a dot or focus it with Tab to
read the controller identifier and latency to three decimal places.
The highlighted column below shows the same controller’s distribution.

![Latency samples of at least 11.545 ms above the heat map of all 72 controllers. The highlighted column follows the dot under the pointer.](figures/manual_fleet_replies.png)

The two charts share their horizontal positions. Changing the display
profile, column width or horizontal zoom moves the dots with their columns.
Hiding a controller also hides its dots and updates the sample count in
the upper chart. Vertical zoom, the measuring line and the display limits
apply to the lower chart. The upper chart keeps its own latency scale.

The [full fleet file](fleet/array_controllers.json) and its subsets include
the selected samples in `long_replies.times_us`, grouped by column label in
integer microseconds. The 300-column view places each dot above its group.
The charts of changes and offsets show derived values and omit the dots.

**Random subset** chooses one of [15 saved subsets](fleet/fleets/index.json).
Twelve files each contain six consecutive array controllers. The other three
each omit a different group of 24 from the full fleet. Each subset keeps the
controller labels and has its own pooled distribution. The page reports
the results of its consistency checks in `window.__SWI_VERIFY__`.

To regenerate these summaries, install `swi_iceberg` 1.7.0 or later.
Run the [example script](../examples/array_controllers.py) from the repository root.

```bash
python examples/array_controllers.py build/recorded
```

The script writes the JSON files under `build/recorded/fleet/`. It saves
the CSV of counts and percentages and an SVG histogram of all latencies
under `build/recorded/figures/`. The viewer and the script work without
a running SWI View service.

### 7.1 Six selected array controllers

![The default width profile shows six array controllers, a pooled median of 0.877 ms and six maxima above 2.631 ms.](figures/manual_fleet_default.png)

The [six-controller example](https://swi-iceberg.swi-energy.com/fleet/?data=devices.json&clip=3&profile=width)
selects the controllers with the highest and lowest median latencies
(C19 and C64), the highest and lowest maxima (C18 and C54), and the
medians just above and below the full fleet median (C10 and C59).
These controllers contributed 30,994 of the 371,650 latency samples.
Seven samples reached at least 11.545 ms. Two came from C10, two from
C18 and three from C19.

The chart rounds ordinary millisecond readings to two decimals. The file
and the calculations retain the original precision. For example, C18’s
maximum of 12.262 ms appears as 12.26 ms.

The solid lines mark individual medians. The dashed line and faint background
use the pooled sample for these six array controllers. All six maxima appear in red
above the default upper limit of 3 × 0.877 = 2.631 ms.

The cap above C64 is 4 pixels high. Its width represents the 1,773 samples
above C64’s own upper boundary, or 34.31% of 5,168. The roof carpet shows
the 1,455 samples (28.15%) above 2.631 ms. The two samples exactly at
2.631 ms count towards the topping alone. See the
[worked comparison](../specification_swi_iceberg_visual_v1.5.md#93-worked-examples).

### 7.2 Choosing a display profile and reading tooltips

On a 32-inch 4K monitor, try **Population by width** (the default) for about
10 array controllers side by side. For around 100 in the same space, try the
heat map. Your window size and zoom determine how much room each column has.
Switch when different shares start to look equally wide.

For example, open [all 72 array controllers at eight pixels per column](https://swi-iceberg.swi-energy.com/fleet/?data=array_controllers.json&ultra=1&slot=8&clip=5&profile=width).
At the initial horizontal zoom, C64’s lowest occupied band contains 7 samples
(0.14%) and the band just above the median contains 352 (6.81%). Both are
one pixel wide.
Switch **Display profile** to **Population by colour**. The heat map draws
each occupied band at the same width, and the band with 352 samples appears
darker. Use the percentage legend to compare columns, including **Pooled**.
Hover over a band or cap, or use Tab to focus it, to read the count and share.

The viewer saves the profile and **Tooltip decimals** for each dataset.
Select **Auto** or **0** through **6** beside **px per object**. The choice
applies to measurements in band, cap and carpet tooltips. Axis labels,
interval names, counts, percentages and the MADN score `z` keep their own
formats. Switching profiles preserves the visible range, horizontal
position, filters, curves and measuring line.
Links can select a profile explicitly with `profile=width` or `profile=colour`.

In the width profile, hover over a column to read the band at the pointer.
To inspect the pooled upper tail of the [six-controller example](https://swi-iceberg.swi-energy.com/fleet/?data=devices.json&profile=colour&clip=4),
switch to **Population by colour** and
set **Roof / basement clip** to **×4**. This raises the display limit to
3.508 ms, so the pooled upper cap at approximately 3.128 ms is visible.
Hover over that cap to read 7,598 samples, 24.51% of 30,994.

![Tooltip on the upper cap of the Pooled column showing 7,598 of 30,994 samples.](figures/manual_tooltip.png)

### 7.3 Vertical zoom and panning

Roll the mouse wheel over the chart to zoom around the pointer. Use the
vertical scrollbar to pan. With the chart focused, press 0 to reset zoom,
T to switch profiles, M to toggle the measuring line or + and − to move it.
The axis here shows 0.46 to 1.72 ms.
The red numbers continue to show the recorded maxima.

![Zooming around the median range makes differences between the six array controllers more visible.](figures/manual_vzoom.png)

### 7.4 Curves only

Select **median curve**, **min curve** and **curves only** to hide the
individual columns and dots. The curves show medians in blue and minima
in green. The minima range from 0 to 0.004 ms,
so the green curve runs along the bottom edge. The red labels still give the
maxima. Each curve changes value at the next array controller’s position.

![With curves only selected, the median and minimum curves appear over the pooled distribution.](figures/manual_curves_only.png)

### 7.5 Ultra compact view (large fleets)

Both plant views show the controls above the chart. Enable
**ultra compact view** and set **px per object** from 1 to 100.
The number beside the slider includes horizontal zoom. Use the horizontal
scrollbar to reach devices beyond the right edge. Under
**Display profile**, switch between **Population by width** and **Heat map**
without changing the spacing.

Select [300 groups from six array controllers](https://swi-iceberg.swi-energy.com/fleet/?data=devices300.json&ultra=1&slot=2&profile=colour).
Each array controller contributes 50 consecutive groups of 102 to 104 samples.
For example, `C10/01` contains C10’s first 104 latency samples. The groups
divide the data by count. Their time spans can differ. Pooling the 300
columns recovers the same 30,994 samples and median of 0.877 ms.

Enable **ultra compact view** and set **px per object** to 2. Use Shift
and the mouse wheel to widen individual columns for inspection. The horizontal
scrollbar moves across the groups.

![The colour profile with six sets of 50 groups at two pixels per group.](figures/manual_fleet_300_ultra.png)

### 7.6 Median above the display limit

Open [Offsets from the fleet median](https://swi-iceberg.swi-energy.com/fleet/?data=overshoot.json&curve=median).
The example subtracts the full fleet median of 0.856 ms from each latency
sample for controllers C14 through C21. A negative offset means the
latency was below the full fleet median.

The 41,238 offsets have a pooled median of +0.082 ms. At **×3**, the display
limits are −0.246 and +0.246 ms. C19’s median offset is +0.2985 ms. The blue
step rises above the plot at C19 and returns at C20. Raising the multiplier
to **×4** brings the C19 median inside the plot.

Look below the plot at **×3**. All eight minima fall below the fleet basement of
−0.246 ms. For example, C14’s minimum is −0.856 ms, well above its own lower
boundary of −1.887 ms. All eight seat pads are empty, yet all eight
controllers have basement carpets. For C19, 1,079 of 5,138 samples fall
below the basement. The 17 samples exactly at −0.246 ms stay inside.

![C19’s median offset is above the upper display limit.](figures/visual_v15_overshoot.svg)

### 7.7 Changes in latency

[Changes in latency](https://swi-iceberg.swi-energy.com/fleet/?data=signed.json)
uses the same six array controllers as section 7.1. For each array controller,
subtract each latency sample from the next one in command order.
The first command in each sequence has no predecessor, leaving
30,994 − 6 = 30,988 changes. Subtract the pooled median change of −0.168 ms from each
change to place the dashed line at zero.

For example, C64’s first two latency samples were 1.316 and 0.353 ms. Their
change was −0.963 ms. The plotted deviation is −0.963 − (−0.168) =
−0.795 ms. At a pooled median of zero the viewer uses the pooled MADN
to set the limits. Select **×4** to see both pooled tail caps.

![Changes relative to the pooled median change have both negative and positive extremes.](figures/swi_iceberg_signed_example.svg)

### 7.8 Histograms and icebergs

Each histogram groups the latency samples within three MADN of the array
controller’s median into 36 equal intervals. The adjacent iceberg glyph
shows each band and tail as a share of all that controller’s samples.
Each pair uses its own vertical range. Use the fleet chart to compare
latencies across array controllers on a shared scale.

![The six selected array controllers with histograms and icebergs on matching axes.](figures/swi_iceberg_vs_distribution.svg)

---

## 8. Tests

From the repository root, run `PYTHONPATH=src python -m pytest tests -q` to check
the recorded examples, cases where MAD is zero, JSON versions and the two
ways of drawing sample shares.
Run `node --test tests/roof-carpet.mjs tests/basement-carpet.mjs tests/band-offsets.mjs`
to check empty and occupied tails, custom limits and filters in both profiles.
Run `node --test tests/fleet-profiles.mjs` to check the built viewer, including
profile selection, saved view settings and switching datasets. The browser test
uses Chrome. Set `CHROME_BIN` to use another Chromium executable.

Additional checks cover the median and MADN, the six intervals, agreement
between the total sample count and the sum of the band and tail counts,
and rejection of groups with fewer than 100 samples. Tests also compare
batch results with results from `IcebergFeed` and `IcebergPipeline`.

---

## 9. License

The executable code uses [Apache-2.0](../LICENSE-CODE). The specification,
figures and documentation use [CC BY 4.0](../LICENSE-SPEC). The repository’s
[LICENSE](../LICENSE) lists the files covered by each license.
