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

![Latency distributions for the same 72 controllers, shown by band width and by colour](https://raw.githubusercontent.com/2makeitwork/swi_cake/main/docs/figures/swi_iceberg_display_profiles.png)

## Install

Use Python 3.10 or later. For Matplotlib charts, install the plot extra.

```sh
python -m pip install "swi_iceberg[plot]"
```

For statistics alone, run `python -m pip install swi_iceberg`.

## Explore latency at a 100 MW PV section in Python

This second example downloads [summaries of 23,705 latency samples](https://raw.githubusercontent.com/2makeitwork/swi_cake/main/docs/fleet/100MW.json)
from 48 array controllers in a 100 MW PV section. It opens an interactive
chart with one column per controller. Labels such as `.2` and `.15` identify
controllers. Run the example with an internet connection and an interactive
Matplotlib backend.

```python
import json
from urllib.request import urlopen

from matplotlib import pyplot as plt
from swi_iceberg import plot_fleet

url = "https://raw.githubusercontent.com/2makeitwork/swi_cake/main/docs/fleet/100MW.json"
with urlopen(url, timeout=30) as source:
    fleet = json.load(source)

chart = plot_fleet(fleet, interactive=True)
plt.show()
```

Compare the [same controllers in the web viewer](https://swi-iceberg.swi-energy.com/fleet/?data=100MW.json&profile=width&ultra=1&slot=16&clip=3).
Hover over a band to read its range, sample count and percentage. Press
**T** to switch between width and heat map or **M** to toggle the measuring
line. Roll the wheel to zoom around a value. Hold **Shift** and roll to
zoom across devices. Press **0** to reset zoom.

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
`profile` for Population by width.

[Reproduce the two plant examples](https://github.com/2makeitwork/swi_cake/blob/main/examples/plot_fleet.py) ·
[Visual specification](https://github.com/2makeitwork/swi_cake/blob/main/specification_swi_iceberg_visual.md) ·
[Licences for code and documentation](https://github.com/2makeitwork/swi_cake/blob/main/LICENSE)
