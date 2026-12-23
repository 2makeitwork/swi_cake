# swi_iceberg

Compare distributions across devices on one shared axis. Iceberg Fleet draws a bar
for each device and a reference for the whole fleet. Band height shows the range
of observed values. Width or colour shows the share of samples in that band.

[Try the interactive demo](https://swi-iceberg.swi-energy.com/fleet/) ·
[Read the user manual](https://github.com/2makeitwork/swi_cake/blob/main/docs/swi_iceberg_User_Manual.md) ·
[View the source](https://github.com/2makeitwork/swi_cake)

![The same 72 devices shown by band width and by colour](https://raw.githubusercontent.com/2makeitwork/swi_cake/main/docs/figures/swi_iceberg_display_profiles.png)

## Install

Use Python 3.10 or later. For Matplotlib charts, install the plot extra.

```sh
python -m pip install "swi_iceberg[plot]"
```

For statistics alone, run `python -m pip install swi_iceberg`.

## Draw a heat map

Pass a mapping of labels to samples in the same unit. Each series needs at
least 100 finite values. This example uses simulated delays in milliseconds.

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
`profile` for Population by width. To explore a chart, pass `interactive=True`
and call `matplotlib.pyplot.show()` with an interactive backend.

[Reproduce the two plant examples](https://github.com/2makeitwork/swi_cake/blob/main/examples/plot_fleet.py) ·
[Visual specification](https://github.com/2makeitwork/swi_cake/blob/main/specification_swi_iceberg_visual.md) ·
[Licences for code and documentation](https://github.com/2makeitwork/swi_cake/blob/main/LICENSE)
