# swi_iceberg — the iceberg fleet

Which power converters usually respond slowly, and which have only occasional long responses? The iceberg fleet brings hundreds of devices in a gigawatt-scale hybrid renewable power plant onto one chart. Each measurement is the time from a command to its matching acknowledgement. Controller tests use simulated devices. At operating plants, the timestamps come from packet captures.

The **iceberg fleet** places one device per column, in a stable order, on a shared measurement axis. A solid line marks each device's median. A dashed line marks the median of all measurements pooled across the fleet. A device with 2,000 measurements contributes twice as many observations to that reference as one with 1,000. [Explore 300 simulated devices](https://swi-iceberg.swi-energy.com/fleet/?data=devices300.json&ultra=1&slot=2)

![Six device distributions on one axis. The solid medians sit at different heights, and the two numbers above the plot identify the devices whose maxima exceed the fleet display limit.](docs/figures/swi_iceberg_example.svg)

In this six-device example, the dashed line is at **102.10 ms**. The `right-skew` device has a median of **77.44 ms** but produced the longest response, **1,253.00 ms**. Its neighbour `left-skew` has the highest median, **251.04 ms**, and a maximum of **314.10 ms**. Both maxima appear above the plot because they exceed the shared display limit. [Explore the six devices](https://swi-iceberg.swi-energy.com/fleet/) · [Explore signed timing deviations](https://swi-iceberg.swi-energy.com/fleet/?data=signed.json) · [Worked example](specification_swi_iceberg.md#131-six-simulated-devices)

## How to read one iceberg

An iceberg summarizes one device’s measurements. Start at its solid median line. By default, three bands lie below the median and three above. Each interval spans one MADN on the measurement axis. MADN is 1.4826 times the median absolute deviation from the median.

| Mark | How to read it |
|---|---|
| Vertical position and band height | Read the measured values on the shared axis. Each band extends from its lowest to its highest observed value. An empty band leaves a gap. |
| Band width or shade | Read the percentage of this device’s samples in the band. In the default width profile, wider means a larger percentage and green through red identifies the bands from low to high. In the colour profile, darker means a larger percentage. |
| Caps below and above the body | All caps have the same fixed height. Width or shade shows the percentage of samples more than three MADN below or above the median. Each device uses its own median, MADN and sample count. The pooled reference uses all samples together. |
| Red caret and number at the plot edge | A raw minimum or maximum falls outside the fleet’s display limits. The number is the measured extreme. |

The histograms below show where the same samples fall. For example, the two concentrations in `bimodal` appear as two broad parts of the iceberg with a narrow band between them.

![Six sample histograms beside their width-profile icebergs on matching value axes.](docs/figures/swi_iceberg_vs_distribution.svg)

## Two ways to read the fleet

- **Population by width** (default). Wider bands contain a larger share of that device's samples. Compare the shapes across devices and against the faint pooled distribution behind them.
- **Population by colour**. At the same horizontal zoom, occupied bands have equal widths. Darker shades show larger shares, so you can follow the pattern across narrow columns. A separate column labelled **Pooled** uses the same percentage scale.

![The same 120 simulated devices drawn both ways. The colour profile shows the concentration around the median, the asymmetry of the right-skewed group and the gap between two concentrations in the last group.](docs/figures/swi_iceberg_display_profiles.png)

Select **Display profile** in the viewer to redraw the same data. [Try Population by colour on 300 devices](https://swi-iceberg.swi-energy.com/fleet/?data=devices300.json&ultra=1&slot=2&profile=colour) · [Visual specification](specification_swi_iceberg_visual.md#02-display-profiles) · [Figure counts and percentages](docs/figures/swi_iceberg_display_profiles.csv)

## Install and use

From the repository root, install the Python package with `pip install -e .` (Python 3.10+ and NumPy). The package is version 1.3.1 and writes JSON schema 1.1. [User manual and Python examples](docs/swi_iceberg_User_Manual.md) · [Statistical specification](specification_swi_iceberg.md)

© 2026 Sven Pauline, associated with Sheer Will Industry (SWI). [Citation](CITATION.cff) · [Specification and figures (CC BY 4.0)](LICENSE-SPEC) · [Code (Apache-2.0)](LICENSE-CODE)
