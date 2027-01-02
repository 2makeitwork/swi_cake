# swi_iceberg

Iceberg Fleet compares distributions on a shared vertical scale. Each column
shows one group of samples. By default, three bands lie on either side of
the group’s median. The height of each band shows the range of values
observed in it. Its width or colour shows the percentage of samples in it.
The pooled distribution combines all groups.

[Try the interactive demo](https://swi-iceberg.swi-energy.com/fleet/) ·
[Read the user manual](https://github.com/2makeitwork/swi_cake/blob/main/docs/swi_iceberg_User_Manual.md) ·
[View the source](https://github.com/2makeitwork/swi_cake)

In the example below, latency is the time from sending a command to receiving
the controller’s matching reply. The labels C01 through C72 identify the
72 array controllers at a 250 MW photovoltaic (PV) plant. Each dot in the
top panel marks a latency sample of at least 11.545 ms. The two charts below
it show all 371,650 latency samples grouped by controller.

![Latency distributions for the same 72 controllers, shown by band width and by colour](https://raw.githubusercontent.com/2makeitwork/swi_cake/main/docs/figures/swi_iceberg_display_profiles_v15.png)

## Install

Use Python 3.10 or later. For Matplotlib charts, install the plot extra.

```sh
python -m pip install "swi_iceberg[plot]"
```

For statistics alone, run `python -m pip install swi_iceberg`.

## Explore latency at a 100 MW PV section in Python

This example downloads [23,705 sorted latency samples in milliseconds](https://raw.githubusercontent.com/2makeitwork/swi_cake/main/docs/samples/100MW.json)
from 48 array controllers in a 100 MW PV section. It opens an interactive
chart with one column per controller. Labels such as `.2` and `.15` identify
controllers. Run the example with an internet connection and an interactive
Matplotlib backend.

```python
import json
from urllib.request import urlopen

from matplotlib import pyplot as plt
from swi_iceberg import plot_fleet

url = "https://raw.githubusercontent.com/2makeitwork/swi_cake/main/docs/samples/100MW.json"
with urlopen(url, timeout=30) as source:
    delays = json.load(source)

chart = plot_fleet(delays)
plt.show()
```

Controls are automatic from version 1.9.0 onward. Remove the `interactive`
keyword from earlier calls to `plot_fleet`. Use `chart.savefig("fleet.pdf")`
to save the chart without controls or the measuring line.

Compare the [same controllers in the web viewer](https://swi-iceberg.swi-energy.com/fleet/?data=100MW.json&profile=width&ultra=1&slot=16&clip=3).
Hover over a band to read its range, sample count and percentage. Press
**T** to switch between width and heat map or **M** to toggle the measuring
line. Roll the wheel to zoom around a value. Hold **Shift** and roll to
zoom across devices. Press **0** to reset zoom.

## Set an exact roof

In `swi_iceberg` 1.10.0 and the [online demo](https://swi-iceberg.swi-energy.com/fleet/?data=100MW.json&profile=width&roof=1000),
drag the roof slider continuously or enter `1000` in **Roof** and press
Enter. At this limit, 49 of the 494 samples at `.15` exceed 1 s. The
measuring line moves independently.

For the same setting in Python, use `plot_fleet(delays, roof=1000)`
or call `chart.set_roof(1000)` on an existing plot. The limit uses the
sample units. Use either `roof` or `clip_multiple`. Both set paired limits
around zero, each capped at the observed extreme.

## Read the strips at the display limits

Starting with `swi_iceberg` 1.7.0, the **roof carpet** shows the share of a
controller’s samples strictly above the common roof. The **basement carpet**
shows the share strictly below the common basement. Values exactly on either
limit stay inside. The upper and lower caps use each controller’s own band
boundaries. Changing the display limits leaves those caps’ counts unchanged.

Version 1.10.0 removes the triangles that could cover samples near either
limit. Red numbers give the maxima above the roof and minima below the
basement. A short tick outside the plot appears only when neither the
number nor the carpet is visible. Saved v1.4 summaries still load with
a warning about this display change.

In the example above, hover over the strip above `.15`. At the default roof,
181 of 494 replies took longer than 560.292 ms. Its upper tail is empty.

For a saved v1.5 summary, use `plot_fleet(summary, samples=delays)` with the
original observations keyed by the same labels. When the summary alone
cannot determine a share, the plot keeps the extreme and marks the missing
share with a question mark.

## Choose ranges and colours

In the web demo or the interactive Python window, select **Edit bands**.
The default **MADN** uses one normalized median absolute deviation per band.
Choose **Custom** for offsets in the measurement unit. Enter three increasing
negative values followed by three increasing positive values. The median
separates the two groups. Choose a colour for each band and select **Apply**.

For example, with the plant samples above, the first band above each
controller’s median covers the next 50 ms. The last one covers 100 to 150 ms
above its median.

```python
chart = plot_fleet(
    delays,
    band_offsets=(-150, -100, -50, 50, 100, 150),
    band_colors=("#234d71", "#377eb8", "#9ecae1", "#fee08b", "#f46d43", "#a50026"),
)
plt.show()
```

Each colour identifies a range in **Population by width**. The heat map
uses the same boundaries and colours each band by its share of samples.
Use `chart.set_bands(band_offsets=None, band_colors=None)` to restore the defaults.
Changing ranges requires the original samples. Saved summaries can be recoloured.

## Draw a heat map with simulated data

Pass a mapping of labels to samples in the same unit. Each series needs at
least 100 finite values. This example uses simulated latency samples in milliseconds.

```python
import numpy as np
from swi_iceberg import plot_fleet

rng = np.random.default_rng(10)
delays = {f"Device {i}": rng.lognormal(mean, 0.35, 500)
          for i, mean in enumerate([0, 0.1, 0.8, 0.05, 0.1], 1)}
plot = plot_fleet(delays, profile="colour", unit="ms")
plot.savefig("delays.pdf")
```

The heat map also writes the counts and percentages to `delays.csv`. Omit
`profile` for Population by width. The CSV identifies carpet rows by their
comparison and limit. These samples already contribute to the bands and
tails, so exclude carpet rows when summing counts.

[Reproduce the two plant examples](https://github.com/2makeitwork/swi_cake/blob/main/examples/plot_fleet.py) ·
[Visual specification](https://github.com/2makeitwork/swi_cake/blob/v1.5/specification_swi_iceberg_visual_v1.5.md) ·
[Licences for code and documentation](https://github.com/2makeitwork/swi_cake/blob/main/LICENSE)
