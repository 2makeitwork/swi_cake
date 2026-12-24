# swi_iceberg — the iceberg fleet

[Open Iceberg Fleet](https://swi-iceberg.swi-energy.com/fleet/) or go straight to the heat map for the [100 MW PV section](https://swi-iceberg.swi-energy.com/fleet/?data=100MW.json&profile=colour) or the [250 MW plant](https://swi-iceberg.swi-energy.com/fleet/?data=250MW.json&profile=colour). Hover over a band or use Tab to read its delay range, count and percentage.

**Should I send someone to service array controller C19?** In five hours I recorded 5,138 replies from C19. Three took more than ten times its median confirmation time.

At this photovoltaic (PV) plant, the automatic generation control system sends each of **72 array controllers** its own power target. Think of a ping. I measure **confirmation time** from the moment each command goes out until the matching positive reply comes back.

C19 had the highest median at **1.1545 ms**. I used ten times that median, **11.545 ms**, to compare all 72 controllers. The three red dots above C19 show the replies that prompted my question. **26 other controllers** took at least 11.545 ms to confirm **55 more commands**.

![Each dot marks one of the 58 replies that took at least 11.545 ms. Three came from C19. Below the dots, the same 72 array controllers appear in the same order, first by band width and then as a heat map.](docs/figures/swi_iceberg_display_profiles.png)

[Explore the 58 replies in the fleet viewer](https://swi-iceberg.swi-energy.com/fleet/?data=array_controllers.json&ultra=1&slot=8&clip=5). Hover over a dot or focus it with Tab to see the exact time and highlight its array controller below.

When I used each controller’s **own** median, all 72 took at least ten times that long on three or more occasions. I’d investigate what the controllers have in common first. I’d also check whether the plant can tolerate the longest wait I recorded, **12.262 ms** from C18.

## When to use the heat map

Each column shows one controller’s confirmation times. The solid line marks its median. The dashed line marks the median of all **371,650** measurements, **0.856 ms**. A band containing a larger share of a controller’s replies is **wider** in the first fleet chart and **darker** in the heat map. The **Pooled** column combines all 72 controllers.

On a 32-inch 4K monitor, try **Population by width** for about **10 array controllers** side by side. With **100** in the same space, bands with different shares can both shrink to a single pixel. When widths become hard to distinguish, choose **Population by colour** under **Display profile**.

[Open the heat map for all 72 array controllers](https://swi-iceberg.swi-energy.com/fleet/?data=array_controllers.json&ultra=1&slot=8&clip=5&profile=colour) · [Compare by width](https://swi-iceberg.swi-energy.com/fleet/?data=array_controllers.json&ultra=1&slot=8&clip=5&profile=width) · [Full-size chart](docs/figures/swi_iceberg_display_profiles.png) · [Counts and percentages](docs/figures/swi_iceberg_display_profiles.csv)

## What does the upper cap hide?

The cap at the top of each column groups all replies above that controller’s upper boundary. A histogram of the full range reveals a **large peak near 0.5 ms** and a **smaller peak near 10.5 ms**. Both peaks appear even when I look at each controller separately.

![Histogram of all 371,650 confirmation times. The inset enlarges the second peak near 10.5 ms.](docs/figures/swi_iceberg_confirmation_times.svg)

Only **71 replies** took at least 7 ms but less than 10 ms. **4,901** took 10 ms or more. Every controller had replies in this second group in each of the five hours. The gap makes 10 ms a useful cutoff for counting these replies. The plant’s timing requirements determine how long is too long.

The capture alone cannot tell us why the peaks are about 10 ms apart. [Reproduce the counts from the recorded times](docs/swi_iceberg_User_Manual.md#22-counting-slow-replies)

## How to read the fleet chart

Look at the rightmost column, `C64`. Its black line is the lowest of the six, yet its dark red bar at the top is the widest. What does that width tell us?

![Six array controllers on one time axis. C64 has a median of 0.63 ms and the widest upper cap. C19 has the highest median at 1.15 ms. C18 has the highest maximum at 12.26 ms.](docs/figures/swi_iceberg_example.svg)

**Start at the black line.** C64’s median is **0.63 ms**. The dashed line marks the median of all **30,994 confirmation times** from these six array controllers, **0.877 ms** (shown as **0.88**). The faint background shows their combined distribution.

**Read the bands like a sideways histogram.** Height shows the range of confirmation times in each band. Width shows its share of C64’s **5,168 measurements**. The green band just below the median and the gold band just above it are almost equally tall. The green band is much wider because it contains **2,576 measurements (49.85%)**, compared with **352 (6.81%)** in the gold band.

**Follow the column up to the dark red cap.** The bands cover three MADN on either side of the median. MADN is 1.4826 times the median absolute deviation from the median. For C64, **3,395** confirmation times fall inside those bands. The remaining **1,773 (34.31%)** exceed the upper boundary of about **2.03 ms**. The cap’s width shows that share.

**Look above the plot.** The chart stops at three times the pooled median, **2.631 ms**. The red triangle marks a maximum beyond that limit. The number above it gives C64’s longest confirmation time, **11.21 ms**. The dark red bar at the top edge repeats the cap’s width. Both bars represent the same 1,773 replies. When a maximum exceeds the roof but the topping is empty, the triangle and maximum remain and the roof carpet is blank. [See both limits](docs/figures/visual_v11_roof_breach.svg)

**Look below the plot** in the [offset example](docs/figures/visual_v11_overshoot.svg). All eight minima fall below the fleet basement, yet each seat pad is empty. The downward triangles and minima remain visible and the basement carpets are blank.

### Why is C64’s bar wider than C19’s?

C64 has the larger share above its own upper boundary. C19’s boundary lies beyond the plot at **3.73 ms**, so its cap appears only at the top edge. When we count replies that took longer than **2.631 ms** for both controllers, C19 has the larger share.

| Confirmation times | C64 | C19 |
|---|---:|---:|
| Above each controller’s own median + 3 MADN | 1,773 (34.31%) | 1,034 (20.12%) |
| Above the shared display limit of 2.631 ms | 1,455 (28.15%) | 1,628 (31.69%) |

The chart shows how often slow replies occurred. To see whether one slow reply tended to follow another, we need the [measurements in command order](docs/swi_iceberg_User_Manual.md#23-do-slow-replies-follow-one-another).

[Explore the six array controllers](https://swi-iceberg.swi-energy.com/fleet/?data=devices.json) · [Worked comparison](specification_swi_iceberg.md#131-six-pv-array-controllers)

[View the heat map of 50 consecutive groups per array controller (300 columns)](https://swi-iceberg.swi-energy.com/fleet/?data=devices300.json&ultra=1&slot=2&profile=colour) · [Compare successive confirmation times](https://swi-iceberg.swi-energy.com/fleet/?data=signed.json) · [Visual specification](specification_swi_iceberg_visual.md#02-display-profiles)

## What the capture measures

The capture covers about five hours on 7 December 2026 UTC. Each measurement pairs an IEC 60870-5-104 setpoint command with its positive activation confirmation. The wait includes communication and processing at the array controller. Determining when power output settled would require separate power measurements.

For 27 other commands, SWI View found no confirmation within the matching window. SWI View flagged confirmation times below 1 ms when the command and reply came from different capture files. Clock alignment for those pairs remains unverified. The calculations retain all recorded values, including 41 measurements of zero. [Data and selection method](docs/swi_iceberg_User_Manual.md#21-measuring-confirmation-time)

## Install and use

Install [swi_iceberg](https://pypi.org/project/swi-iceberg/) from PyPI with Python 3.10 or later. For fleet plots, include the `plot` extra to install Matplotlib.

```bash
python -m pip install "swi_iceberg[plot]"
```

For statistics and single-object rasters only, use the base package.

```bash
python -m pip install swi_iceberg
```

With the `plot` extra installed, pass a mapping of labels to measurements in display order. Each object needs at least 100 samples. This example draws a heat map and writes the counts and percentages to `delays.csv`.

```python
import numpy as np
from swi_iceberg import plot_fleet

rng = np.random.default_rng(10)
delays = {f"Device {i}": rng.lognormal(mean, 0.35, 500)
          for i, mean in enumerate([0, 0.1, 0.8, 0.05, 0.1], 1)}
plot = plot_fleet(delays, profile="colour", unit="ms")
plot.savefig("delays.pdf")
```

Omit `profile` for Population by width. For an interactive figure, pass `interactive=True` and call `matplotlib.pyplot.show()`. The interactive figure and the web viewer use the same heat map colours and measuring line. Hover or press Tab to inspect a region. Press T to switch profiles and M to toggle the measuring line. Roll the wheel to zoom the value axis or hold Shift and roll to zoom across devices. Press 0 to reset zoom.

To reproduce the plots from both plants, [download the example scripts and data](https://github.com/2makeitwork/swi_cake/archive/refs/heads/main.zip) and unzip the archive. With the `plot` extra installed, run this command from the extracted folder.

```bash
python examples/plot_fleet.py figures
```

The [example](examples/plot_fleet.py) uses the public summaries for the 250 MW plant and the 100 MW PV section. It writes a detail of .21 and all six panels as SVG files, plus a CSV for each heat map. It needs neither Node.js nor the original measurements.

The base package requires only NumPy. Version 1.5.0 uses JSON schema 1.1 and visual specification 1.3.3. [User manual and Python examples](docs/swi_iceberg_User_Manual.md) · [Statistical specification](specification_swi_iceberg.md)

For a custom heat map, pass a light-to-dark RGB `palette` to Python’s `plot_fleet` or `to_raster`, or to the SVG module’s `renderDevices` with the colour profile. Static plots and rasters default to the blue scale. Use `palette=swi_iceberg.FLEET_PALETTE` to give static Python plots the interactive colours. [Python and JavaScript examples](docs/swi_iceberg_User_Manual.md#31-choosing-heat-map-colours)

© 2026 Sven Pauline, associated with Sheer Will Industry (SWI). [Citation](CITATION.cff) · [Specification and figures (CC BY 4.0)](LICENSE-SPEC) · [Code (Apache-2.0)](LICENSE-CODE)
