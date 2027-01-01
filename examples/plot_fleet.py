"""Draw the paper's Iceberg Fleet charts from the published plant summaries.

From the repository root:
    python -m pip install '.[plot]'
    python examples/plot_fleet.py OUTPUT

Each heat map also writes a CSV with counts, percentages and observed ranges.
"""

import argparse
import json
from pathlib import Path

from matplotlib import pyplot as plt

from swi_iceberg import FLEET_PALETTE, plot_fleet


DATA = Path(__file__).resolve().parents[1] / "docs" / "fleet"


def save(plot, path):
    plot.savefig(path)
    plt.close(plot.figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Directory for the SVG and CSV files")
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)

    # Figure 2 uses five times the fleet median so all 72 upper caps fit.
    # Figure 3 uses the default of three times the fleet median.
    for figure, mw, clip, slot in [(2, 250, 5, 12), (3, 100, 3, 16)]:
        fleet = json.loads((DATA / f"{mw}MW.json").read_text(encoding="utf-8"))
        samples = json.loads((DATA.parent / "samples" / f"{mw}MW.json").read_text(encoding="utf-8"))
        if mw == 250:
            # Keep the pooled reference from all 72 devices when enlarging .21.
            device = next(d for d in fleet["devices"] if d["label"] == ".21")
            detail = dict(fleet, devices=[device])
            ax = plt.figure(figsize=(4, 6)).add_axes([.34, .1, .56, .76])
            plot = plot_fleet(detail, samples=samples, ax=ax, slot_px=160, clip_multiple=clip)
            save(plot, output / "figure-1-device-21.svg")

        common = dict(samples=samples, clip_multiple=clip, slot_px=slot)
        width = plot_fleet(fleet, **common)
        save(width, output / f"figure-{figure}a-width.svg")
        heat = plot_fleet(fleet, profile="colour", palette=FLEET_PALETTE, **common)
        save(heat, output / f"figure-{figure}b-heat-map.svg")
        curves = plot_fleet(fleet, curves=("median", "max"), curves_only=True, **common)
        save(curves, output / f"figure-{figure}c-curves.svg")


if __name__ == "__main__":
    main()
