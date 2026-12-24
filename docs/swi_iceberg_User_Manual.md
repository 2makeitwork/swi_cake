# swi_iceberg — User Manual

**Software package usage · library version 1.5.0 (display 1.3.3, JSON schema 1.1)**

**Package:** `swi_iceberg` (Python 3.10+, NumPy, optional Matplotlib for fleet plots)
**Code license:** Apache-2.0 ([LICENSE-CODE](../LICENSE-CODE))
**Design specification:** [specification_swi_iceberg.md](../specification_swi_iceberg.md)
(CC BY 4.0) — the *iceberg fleet* design lives there; this manual covers only how to
use the software.
**Verification harness:** local tooling, not part of this repository; the page it
builds is published under [fleet/](fleet/) — see section 7.

---

## 1. Install

Install [swi_iceberg](https://pypi.org/project/swi-iceberg/) from PyPI with Python 3.10 or later. For fleet plots, include the `plot` extra to install Matplotlib.

```bash
python -m pip install "swi_iceberg[plot]"
```

For statistics and single-object rasters only, use the base package.

```bash
python -m pip install swi_iceberg
```

```python
from swi_iceberg import build_iceberg, IcebergFeed, IcebergPipeline
from swi_iceberg import to_ascii, to_json, to_raster, global_zone_index
```

### 1.1 Plot a fleet in Python

`plot_fleet` accepts a mapping of labels to one-dimensional arrays in the same
unit. It uses their insertion order. Each object needs at least 100 finite samples.
`build_fleet` computes the pooled reference from the concatenated samples. Pass
its result or an existing fleet JSON payload to draw several views without
recomputing the statistics.

This example downloads the 100 MW PV section summary from the swi_cake repository on GitHub.
Run it in any writable folder after installing `swi_iceberg[plot]`.

```python
import json
from urllib.request import urlopen
from matplotlib import pyplot as plt
from swi_iceberg import plot_fleet

url = "https://raw.githubusercontent.com/2makeitwork/swi_cake/main/docs/fleet/100MW.json"
with urlopen(url, timeout=30) as source:
    fleet = json.load(source)
chart = plot_fleet(fleet, profile="colour", curves=("median",))
chart.savefig("plant.svg")
chart.set_profile("width")
chart.savefig("plant.pdf")
plt.close(chart.figure)
```

`chart.savefig` writes a CSV beside each colour chart. A row gives the region,
sample count, denominator, percentage and known observed limits. A carpet
repeats its tail's share, so the table counts that tail once. Use
`fleet_table(fleet)` for the same records in memory.

- `profile="width"` shows the pooled distribution in the background.
  `profile="colour"` puts it in a separate Pooled column. A custom
  `palette` uses the same RGB format as `to_raster` in section 3.1.
- `clip_multiple=3` sets the paired limits from the complete fleet. The
  250 MW example uses 5 to keep every upper cap visible. `unit` labels
  the value axis and defaults to `"ms"`. It performs no conversion.
- `curves` accepts `"median"`, `"max"` and `"min"`. Set `curves_only=True`
  to retain the reference, step curves and breach labels while hiding
  individual bars and carpets. All three curves appear if none are named.
- `slot_px` sets the nominal horizontal space for each object. Pass `ax`
  to use a dedicated Matplotlib axes. The result exposes `ax`, `figure`,
  `regions` (including their artists and counts) and `curves`.
  With `decorate=False`, the caller supplies outer labels, extrema and legends.

### 1.2 Inspect a region or measure a delay

Use an interactive Matplotlib backend. A static notebook image or a saved PDF
can only show the exported view.

```python
settings = {}
chart = plot_fleet(fleet, interactive=True, settings=settings,
                   view_id="100MW/confirmation-time")
plt.show()
```

A standalone window has controls for the profile, curves, measuring line and
paired display limits. If you supply your own axes, the keyboard and pointer
controls work inside those axes and the surrounding layout stays yours.
The [100 MW web example](https://swi-iceberg.swi-energy.com/fleet/?data=100MW.json&profile=width&ultra=1&slot=16&clip=3)
uses 16 pixels per device and a clip multiplier of 3. For the 250 MW example,
use `slot_px=12, clip_multiple=5`. The Python library chooses the initial
spacing from the number of devices. It defaults to a clip multiplier of 3
regardless of the input file.

Hover over a band, cap or carpet, or use Tab and Shift+Tab to move between
regions. Even a narrow band responds across its column at that height.
The tooltip reports the observed range for a band and the cutoff for a tail.
It also shows the count, percentage, median and full range. For a band with
nonzero MADN, the pointer score `z` is the distance from the device median
divided by its MADN. Press Escape to dismiss the tooltip.

Roll the wheel to zoom around the pointed value. Hold Shift and roll to zoom
across columns. Use the Matplotlib pan tool to move the view. Press 0 or
choose **Reset zoom** to show the full display range.

Press T to switch profiles. Press M to show or hide the measuring line.
Drag the line or press + or − to move it by one percent of the visible range.
A reading outside the current axis limits remains available above or below
the view. Reuse the same settings mapping and view ID to restore the profile,
curves, clip multiplier, axis limits, measurement and visibility. The application saves and reloads this mapping
if settings need to survive a restart. Use a separate ID for each view and
measurement source.

### 1.3 Reproduce the plant plots

The example scripts and data are separate from the installed package.
[Download the current swi_cake source archive](https://github.com/2makeitwork/swi_cake/archive/refs/heads/main.zip)
and unzip it. With the `plot` extra installed, run this command from the
extracted `swi_cake-main` folder.

```bash
python examples/plot_fleet.py figures
```

The [script](../examples/plot_fleet.py) uses [250MW.json](fleet/250MW.json)
and [100MW.json](fleet/100MW.json). It exports .21 with the full pooled reference,
then Population by width, Heat map and Curves only for each plant.
The paper uses its own typography and adds the table beside .21.

---

## 2. Batch API: `build_iceberg`

Run the Python examples in order from the folder in section 1.3. This one reads
the recorded confirmation times for array controller `C64` and converts microseconds to
milliseconds before calling `build_iceberg`.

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
| `values` | any array-like of numbers (signed domains allowed) | — |
| `resolution` | band width in MADN (Δ) units | `1.0` → six bands over ±3 |
| `z_min`, `z_max` | clipping envelope in MADN units | `-3.0`, `3.0` |

Returns an immutable `IcebergGlyph`:

| Field | Meaning |
|---|---|
| `n` | sample count |
| `median`, `madn` | robust center and scale (MADN = 1.4826 · MAD) |
| `population` | uint32 counts per band, low → high |
| `edges` | band edges in MADN units (len = bands + 1) |
| `band_lo`, `band_hi` | observed value range inside each band (**height** encoding); NaN when a band is empty |
| `lower`, `upper` | absolute ±3 MADN envelope |
| `topping`, `bottoming` | counts above / below the envelope; when MADN is zero, counts strictly above / below the median |
| `mode`, `value` | `"collapsed"` and the median when MADN = 0 |
| `.normalized` | `population / n` |

Errors: `InsufficientDataError` below 100 samples; `ValueError` for non-positive
resolution or `z_max <= z_min`.

### 2.1 Measuring confirmation time

At this photovoltaic (PV) plant, the automatic generation control system
sends each array controller its own active power target. Think of a ping.
We measure **confirmation time** from the moment each command goes out
until the matching positive reply comes back. This includes communication
and processing at the array controller. To find out when the array reached
the requested power, we would need separate power measurements.

Why start the clock separately for each controller? In one group of 72
commands, the system sent C64 its target 217.972 ms after it sent C19
its target. C64 replied last, yet it had the shortest confirmation time
in that group, **0.309 ms**. C19 took **10.602 ms**.

The [compressed JSON file](../examples/array_controller_confirmation_times_us.json.gz) contains
one array of integer microseconds per array controller, in command order. C01–C72
are anonymous identifiers assigned in numeric endpoint order. The file
omits network addresses, command values, individual timestamps, site names
and packet filenames.

SWI View supplied the measurements for 7 December 2026. The first and last
included commands occurred at 00:03:09 and 05:00:07 UTC, respectively
(times shown to whole seconds). The selection used the downstream PV
setpoint path, IEC 60870-5-104 type 50, information object address 25099.
It excludes the upstream command path. The matching reply is a positive activation
confirmation.

| Selection | Count |
|---|---:|
| Downstream commands | 371,677 |
| No confirmation within the matching window | 27 |
| Ambiguous matches | 0 |
| Confirmation times used in the full fleet | 371,650 |

The export used the `swiBeta` storage engine, `anchor=actcon` and
`sampleSet=unambiguous`. Each included `h1Ms` matched the difference between
the confirmation and command timestamps at microsecond precision. The
individual and pooled distributions agree with the separate SWI View fleet
query over the same selection.

**Clock alignment.** SWI View flagged sub-millisecond confirmation times whose packets
came from different capture files. Clock alignment has not been verified
for those pairs. The examples retain all 41 measurements of zero. Equal
timestamps do not establish an instantaneous response.

```python
pooled = np.concatenate(list(confirmation_times_us.values())) / 1000
fleet = build_iceberg(pooled)
print(fleet.n, fleet.median, fleet.topping)
# 371650 0.856 97564
print(np.count_nonzero(values > 2.631), np.count_nonzero(values > glyph.upper))
# 1455 1773
```

### 2.2 Counting slow replies

The histogram counts all 371,650 replies in steps of 0.1 ms. Its tallest
bar contains **71,110 replies** that took at least 0.4 ms but less than
0.5 ms. At the smaller peak, **1,695 replies** took at least 10.4 ms
but less than 10.5 ms. The inset shows the bars from 10 ms onwards
on a larger scale.

![Confirmation times for all 72 array controllers. The inset expands the count scale for replies that took at least 10 ms.](figures/swi_iceberg_confirmation_times.svg)

**Which replies should I investigate?** Three replies from C19 took
11.754, 11.781 and 11.986 ms. To check whether they set C19 apart, use
the same cutoff for every controller. The dots in the
[fleet figure](figures/swi_iceberg_display_profiles.png) mark all 58
replies that took at least ten times C19’s median of 1.1545 ms.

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

To count replies around the second peak, use **10 ms**. All 72 controllers
had such replies in each of the five clock hours starting at 00:00 UTC.
This hourly check used the original command timestamps, which the anonymous
file omits. The full distribution also includes 155 matches from the first
few seconds after 05:00 UTC. Neither cutoff specifies a project deadline.

### 2.3 Do slow replies follow one another?

Shuffling the measurements would leave each column unchanged. Command
order tells us more. For C64, 1,773 of 5,168 replies (34.31%) took longer
than its upper boundary of about 2.03 ms. For each of those 1,773 replies,
look two matched commands ahead. Only 172 of the later replies (9.70%)
also exceeded that boundary.

```python
above = values > glyph.upper
print(values.mean().round(3), values.max())  # 1.737 11.211
print(above.sum(), len(above))              # 1773 5168
print((above[:-2] & above[2:]).sum(), above[:-2].sum())  # 172 1773
```

These percentages describe this capture. They give evidence that the
measurements are related across commands. The data alone cannot establish
that the same percentages will hold during future operation.

---

## 3. Rendering helpers

```python
print(to_ascii(glyph))
record = to_json(glyph, data_min=values.min(), data_max=values.max())
image = to_raster(glyph, height_px=120, width_px=24, profile="colour")
```

- `to_ascii(glyph, width=40, profile="width")` — dependency-free text rendering (bands high → low,
  run length ∝ population, observed range printed per band). In collapsed mode it
  draws the median line without displaying the tail counts. For an equal-width
  text rendering, use `profile="colour"`. Character shade represents the share,
  and each body band and tail is labelled with its count and percentage.
- `to_json(glyph, data_min=..., data_max=...)` — the canonical handoff payload
  (statistics only, no pixels). Supply the observed raw extremes when the display
  needs roof and basement breach markers; omitted extremes serialize to `null`:
  `mode, n, median, madn, resolution, z_min, z_max, lower, upper, edges, population,
  normalized, band_lo, band_hi, topping, bottoming, value, min, max, spec_version,
  display_version`.
  NaN ranges serialize to `null`. This is what the browser harness consumes. The two
  version fields travel on independent axes: `spec_version` guards the handoff schema
  (which fields exist), `display_version` guards the drawing rules the renderer
  implements (visual spec §2). The package exports both as `SPEC_VERSION` and
  `DISPLAY_VERSION` constants from `swi_iceberg`.
- `to_raster(glyph, height_px, width_px)` returns the original 2D uint8 width
  bitmap. With `profile="colour"` it returns an RGB uint8 array of shape
  `(height_px, width_px, 3)` on a white background. Occupied bands span their
  observed values vertically, higher values at the top. Tail caps use the same
  square-root percentage scale as the fleet viewer. Use the text rendering
  alongside a colour bitmap for the sample counts and percentages.

### 3.1 Choosing heat map colours

Interactive Python plots and the web viewer share the same yellow, teal and
navy scale. Static plots and rasters default to blue. To use the interactive
colours in a static plot, import `FLEET_PALETTE` from `swi_iceberg` and pass
`palette=FLEET_PALETTE`.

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
const svg = renderDevices(fleet, { profile: "colour", palette });
writeFileSync("heat-map.svg", svg);
```

The renderer interpolates the colours at equal intervals along the square
root of the sample share. For five colours the stops represent 0%, 6.25%,
25%, 56.25% and 100%. Bands, caps, continuations, the Pooled column and
the legend all use that mapping. The palette leaves the JSON data unchanged.

For a separate legend, pass `externalLegend: true` and import `shareScale`
from the same module. Each entry in `shareScale(palette).stops` gives a
gradient `offset` from 0 to 1 and a CSS `colour`. Place a tick for a percentage
`p` at `Math.sqrt(p / 100)`. Use `shareColour(share, palette)` to look up
one colour for a share between 0 and 1.

---

## 4. Streaming feed: `IcebergFeed`

Initial batch, then **one value at a time**:

```python
feed = IcebergFeed()
feed.feed_batch(values[:100])
for confirmation_ms in values[100:]:
    feed.feed_one(confirmation_ms)
assert feed.n == 5168 and feed.glyph().topping == 1773
feed.reset()
```

Numerical stability: the median is maintained as an **order statistic** (sorted
container), so it is exact with no running-sum drift — the incremental analogue of
Welford's algorithm for the mean. MADN and the band binning depend on the current
median, so they are recomputed exactly on demand instead of accumulated.

---

## 5. Wait-out pipeline: `IcebergPipeline`

Batches of **1..N** samples, processed after a **2-second wait-out** (configurable),
no matter how many accumulated:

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

Updates are incremental (sorted-insert into the order statistics); a flush processes
whatever is buffered, even a single sample.

---

## 6. Zone helper

```python
print(global_zone_index(glyph.median, fleet.median, fleet.madn))  # 2
```

C64’s median is in the band immediately below the full fleet median.
The viewer uses the six band indices, 0 through 5, to filter columns by median.

---

## 7. Iceberg fleet viewer

Open the [fleet viewer](https://swi-iceberg.swi-energy.com/fleet/) or
serve the checked-out `docs/` folder locally. Run this command from the
repository root, then open <http://127.0.0.1:8123/fleet/>.

```bash
python -m http.server 8123 --bind 127.0.0.1 --directory docs
```

The viewer opens on the **100 MW PV section** with 48 devices and 23,705 samples.
Select **250 MW PV plant** for 72 devices and 371,650 samples. Under
**Display profile**, choose **Population by width** or **Heat map**.
The two plants use the same colour scale. Each percentage uses the sample
count for that device. The **Pooled** column uses all samples in that fleet.

In the [100 MW heat map](https://swi-iceberg.swi-energy.com/fleet/?data=100MW.json&profile=colour),
hover over the topping at .2 or its roof carpet. Both show 94 of 493 samples
(19.07%). The upper band below the gap has just two samples (0.41%).
At .15 the maximum exceeds the fleet roof, but the topping is empty.
Only the triangle and maximum appear there. The roof carpet stays blank.

Hover, tap or use Tab to read a band’s observed range. A topping or seat pad
shows its cutoff. The full range and median refer to the entire device or
pooled sample. In the body, the pointer reading gives the value at the
cursor and its distance from the median in MADN units. The band count and
share stay the same when you zoom. The plant files contain summaries only.

### Earlier examples with individual replies

The viewer reads static files. To reproduce the earlier examples, profile CSV
and full-range histogram from the saved confirmation times, use the installed
package and the [example script](../examples/array_controllers.py).

```bash
python examples/array_controllers.py build/recorded
```

The script writes the JSON files under `build/recorded/fleet/` and the CSV
and SVG under `build/recorded/figures/`. The viewer and
the script work without a running SWI View service.

Hosting: the publishing source is branch `main`, folder `/docs`, and
[`docs/.nojekyll`](.nojekyll) keeps the Jekyll step out of the build. The site root,
[`index.html`](index.html), is **generated from the repository README** by the harness
build — edit the README and rebuild rather than editing that HTML, or the landing page
and the repository front door will drift apart. The custom hostname lives in
[`CNAME`](CNAME) as `swi-iceberg.swi-energy.com`, which is a
`CNAME` record to `2makeitwork.github.io` in the `swi-energy.com` zone (Cloudflare
name servers). Only that one label is pointed at this site — `swi-energy.com` and
`www.swi-energy.com` serve the company site and must keep their own records. When the
record is proxied through Cloudflare, set SSL/TLS to "Full (strict)" and enable
"Always Use HTTPS"; GitHub issues its own certificate for the hostname, so leave the
record un-proxied until that certificate exists.

In the [earlier example with all 72 array controllers](https://swi-iceberg.swi-energy.com/fleet/?data=array_controllers.json&ultra=1&slot=8&clip=5),
the upper chart shows **58 individual replies from 27 array controllers**.
Each took at least **11.545 ms**, ten times C19’s median. The three red
dots belong to C19. Hover over a dot or focus it with Tab to read the
controller identifier and confirmation time to three decimal places.
The highlighted column below shows the same controller’s distribution.

![Individual replies above the same 72 array controllers in the heat map. The highlighted column follows the dot under the pointer.](figures/manual_fleet_replies.png)

The two charts share their horizontal positions. Changing the display
profile, column width or horizontal zoom moves the dots with their columns.
Hiding a controller also hides its dots and updates the reply count.
Vertical zoom, the measuring line and the display limits apply to the
lower chart. The upper chart keeps its own time scale.

The [earlier full fleet file](fleet/array_controllers.json) and its subsets include the qualifying replies in
`long_replies.times_us`, grouped by column label in integer microseconds.
The 300-column view places each reply above its group. The charts of
changes and offsets show derived values and omit the dots.

In these earlier examples, **Random subset** chooses one of the [15 saved subsets](fleet/fleets/index.json).
Twelve files each contain six consecutive array controllers. The other three each
omit a different group of 24 from the full fleet. All subsets keep the same
array controller identifiers and recalculate their pooled distribution. The page
reports the results of its consistency checks in `window.__SWI_VERIFY__`.

### 7.1 Six selected array controllers

![The default width profile shows six array controllers, a pooled median of 0.877 ms and six maxima above 2.631 ms.](figures/manual_fleet_default.png)

The [six-controller example](https://swi-iceberg.swi-energy.com/fleet/?data=devices.json) shows C19 and C64 at the two
extremes of the array controller medians, C18 and C54 at the extremes of the
maxima, and C10 and C59 on either side of the full fleet median. These six
array controllers contributed 30,994 of the 371,650 confirmation times.
Seven replies reached 11.545 ms, two from C10, two from C18 and three from C19.

The chart rounds ordinary millisecond readings to two decimals. The file
and the calculations retain the original precision. For example, C18’s
maximum of 12.262 ms appears as 12.26 ms.

The solid lines mark individual medians. The dashed line and faint background
use the pooled sample for these six array controllers. All six maxima appear in red
above the default upper limit of 3 × 0.877 = 2.631 ms.

The cap above C64 is 4 pixels high. Its width represents the 1,773 confirmation times
above C64’s own upper boundary, or 34.31% of 5,168. The dark red bar at the
plot edge repeats that share. See the [worked comparison](../specification_swi_iceberg.md#131-six-pv-array-controllers)
for the counts above a common time limit.

A maximum can exceed the fleet roof and still be within the controller’s own
upper boundary. In that case the topping is empty. The red triangle and the
maximum remain visible, and the space for the roof carpet is blank in both
profiles.

### 7.2 Choosing a display profile and reading tooltips

On a 32-inch 4K monitor, try **Population by width** (the default) for about
10 array controllers side by side. For around 100 in the same space, try the
heat map. Your window size and zoom determine how much room each column has.
Switch when different shares start to look equally wide.

For example, open [all 72 array controllers at eight pixels per column](https://swi-iceberg.swi-energy.com/fleet/?data=array_controllers.json&ultra=1&slot=8&clip=5&profile=width).
At the initial horizontal zoom, C64’s lowest occupied band contains 7 measurements
(0.14%) and the band just above the median contains 352 (6.81%). Both are
one pixel wide.
Switch **Display profile** to **Population by colour**. The heat map draws
each occupied band at the same width, and the band with 352 measurements appears
darker. Use the percentage legend to compare columns, including **Pooled**.
Hover over a band or cap, or use Tab to focus it, to read the count and share.

The viewer saves the profile for each dataset. Switching profiles preserves
the current axis window, horizontal position, filters, curves and measuring line.
Links can select a profile explicitly with `profile=width` or `profile=colour`.

In the width profile, hover over a column to read the band at the pointer.
To inspect the pooled upper tail, switch to **Population by colour** and
set **roof / basement clip** to **×4**. This raises the display limit to
3.508 ms, so the pooled upper cap at approximately 3.128 ms is visible.
Hover over that cap to read 7,598 measurements, 24.51% of 30,994.

![Tooltip on the upper cap of the Pooled column showing 7,598 of 30,994 measurements.](figures/manual_tooltip.png)

### 7.3 Vertical zoom and panning

Roll the mouse wheel over the chart to zoom around the pointer. Use the
vertical scrollbar to pan. With the chart focused, press 0 to reset zoom,
T to switch profiles, M to toggle the measuring line or + and − to move it.
The axis here shows 0.46 to 1.72 ms.
The red numbers continue to show the recorded maxima.

![Zooming around the median range makes differences between the six array controllers more visible.](figures/manual_vzoom.png)

### 7.4 Curves only

Select **median curve**, **min curve** and **curves only** to hide the
individual replies and show the
medians in blue and minima in green. The minima range from 0 to 0.004 ms,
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
Each array controller contributes 50 consecutive groups of 102 to 104 measurements.
For example, `C10/01` contains C10’s first 104 confirmation times. The groups
divide the data by count. Their time spans can differ. Pooling the 300
columns recovers the same 30,994 measurements and median of 0.877 ms.

Enable **ultra compact view** and set **px per object** to 2. Use Shift
and the mouse wheel to widen individual columns for inspection. The horizontal
scrollbar moves across the groups.

![The colour profile with six sets of 50 groups at two pixels per group.](figures/manual_fleet_300_ultra.png)

### 7.6 Median above the display limit

Open [Offsets from the fleet median](https://swi-iceberg.swi-energy.com/fleet/?data=overshoot.json&curve=median).
The example subtracts the full fleet median of 0.856 ms from each recorded
confirmation time for C14 through C21. A negative offset means a faster reply.

The 41,238 offsets have a pooled median of +0.082 ms. At **×3**, the display
limits are −0.246 and +0.246 ms. C19’s median offset is +0.2985 ms. The blue
step rises above the plot at C19 and returns at C20. Raising the multiplier
to **×4** brings the C19 median inside the plot.

Look below the plot at **×3**. All eight minima fall below the fleet basement of
−0.246 ms. For example, C14’s minimum is −0.856 ms, well above its own lower
boundary of −1.887 ms. Its seat pad is empty, so you see the downward triangle
and the minimum without a basement carpet. The same holds for the other seven
controllers in both profiles.

![C19’s median offset is above the upper display limit.](figures/visual_v11_overshoot.svg)

### 7.7 Changes in confirmation time

[Changes in confirmation time](https://swi-iceberg.swi-energy.com/fleet/?data=signed.json)
uses the same six array controllers as section 7.1. For each array controller,
subtract each confirmation time from the next one in command order.
The first command in each sequence has no predecessor, leaving
30,994 − 6 = 30,988 changes. Subtract the pooled median change of −0.168 ms from each
change to place the dashed line at zero.

For example, C64’s first two confirmation times were 1.316 and 0.353 ms. Their
change was −0.963 ms. The plotted deviation is −0.963 − (−0.168) =
−0.795 ms. At a pooled median of zero the viewer uses the pooled MADN
to set the limits. Select **×4** to see both pooled tail caps.

![Changes relative to the pooled median change have both negative and positive extremes.](figures/swi_iceberg_signed_example.svg)

### 7.8 Histograms and icebergs

Each histogram groups the confirmation times within three MADN of the array
controller’s median into 36 equal bins. Its paired iceberg shows each band and tail as a
share of all that array controller’s measurements. Each pair uses its own vertical
range. Use the fleet chart to compare absolute times across array controllers.

![The six selected array controllers with histograms and icebergs on matching axes.](figures/swi_iceberg_vs_distribution.svg)

---

## 8. Tests

From the repository root, run `PYTHONPATH=src python -m pytest tests -q` to check
the captured examples, the zero-MAD case, JSON versions and both single-object rendering profiles.
Run `node --test tests/roof-carpet.mjs tests/basement-carpet.mjs` to check empty
and occupied toppings and seat pads in both profiles.
Run `node --test tests/fleet-profiles.mjs` to check the built viewer, including
profile selection, saved view settings and switching datasets. The browser test
uses Chrome. Set `CHROME_BIN` to use another Chromium executable.

The broader local test suite covers the statistical invariants (median/MADN, six bands, count conservation,
observed-range-within-envelope, zero-MAD collapse, <100 rejection), the streaming
feed (streamed == batch), and the pipeline (1..N batches, wait-out flush,
incremental equality, reset).

---

## 9. License

Executable code: **Apache-2.0** ([LICENSE-CODE](../LICENSE-CODE)).
Specification text and figures: **CC BY 4.0** ([LICENSE-SPEC](../LICENSE-SPEC)).
The [LICENSE](../LICENSE) file at the repository root is the index naming which
path falls under which license.
