"""Rebuild the static fleet examples from anonymised array controller latency samples.

Run PYTHONPATH=src python examples/array_controllers.py OUTPUT from the checkout.
Writes fleet JSON files, a display profile CSV and a full-range histogram in OUTPUT.
"""

import argparse
import csv
import gzip
import json
from pathlib import Path

import numpy as np

from swi_iceberg import DISPLAY_VERSION, build_fleet, build_iceberg, fleet_limits, to_json


CONFIRMATION_TIMES = Path(__file__).with_name("array_controller_confirmation_times_us.json.gz")
EXAMPLE = ("C10", "C18", "C19", "C54", "C59", "C64")
REGIONS = ("bottoming", "lower_outer", "lower_mid", "lower_inner",
           "upper_inner", "upper_mid", "upper_outer", "topping")


def load_confirmation_times():
    """Integer microseconds in command order, grouped by array controller."""
    with gzip.open(CONFIRMATION_TIMES, "rt", encoding="utf-8") as source:
        return {name: np.asarray(values) for name, values in json.load(source).items()}


def glyph(values_us, label=None):
    values = values_us / 1000
    mark = build_iceberg(values)
    record = to_json(mark, data_min=values.min(), data_max=values.max())
    if label is not None:
        counts, _ = np.histogram(values, bins=36, range=(mark.lower, mark.upper))
        record.update(label=label,
                      description=f"{mark.n:,} samples · median {mark.median:.4f} ms",
                      hist=dict(counts=counts.tolist(), min=mark.lower, max=mark.upper))
    return record


def fleet(series, description):
    pooled = glyph(np.concatenate(list(series.values())))
    return {
        "description": description,
        "resolution": pooled["resolution"],
        "z_min": pooled["z_min"],
        "z_max": pooled["z_max"],
        "display_version": DISPLAY_VERSION,
        "global": pooled,
        "devices": [glyph(values, name) for name, values in series.items()],
    }


def write_profiles(path, payload, times_us):
    # The 72-controller comparison uses a roof of five pooled medians.
    _, roof = fleet_limits(payload["global"], clip_multiple=5)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(["device_from_left", "array_controller", "n", "median_ms", "max_ms",
                         *(f"{region}_{unit}" for region in REGIONS for unit in ("count", "percent")),
                         "roof_ms", "above_roof_count", "above_roof_percent"])
        for index, row in enumerate([*payload["devices"], payload["global"]], 1):
            counts = [row["bottoming"], *row["population"], row["topping"]]
            carpet = ("", "", "")
            if "label" in row:
                above = np.count_nonzero(times_us[row["label"]] / 1000 > roof)
                carpet = (roof, above, f'{100*above/row["n"]:.4f}')
            writer.writerow([index, row.get("label", "Pooled"), row["n"], f'{row["median"]:.4f}',
                             row["max"], *(v for c in counts for v in (c, f'{100*c/row["n"]:.4f}')), *carpet])


def write_histogram(path, times_us):
    """Count in integer microseconds so values on a bin edge go into the right bin."""
    counts = np.bincount(times_us // 100, minlength=125)
    if len(counts) != 125 or counts.max() > 80000 or counts[100:].max() > 2000:
        raise ValueError("Latency samples exceed the plotted range")
    blue, red = "#215976", "#ae361f"
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="760" height="336" viewBox="0 0 760 336"'
        ' font-family="DejaVu Sans, sans-serif" font-size="13" fill="#385166" role="img"'
        ' aria-labelledby="title desc">',
        '<title id="title">Latency across 72 PV array controllers</title>',
        f'<desc id="desc">Counts of {len(times_us):,} latency samples in 0.1 ms bins. '
        'The inset shows the same bars from 10 ms onwards with an expanded scale.</desc>',
        '<rect width="760" height="336" fill="white"/>',
    ]

    def label(x, y, text, anchor="start", style=""):
        svg.append(f'<text x="{x:g}" y="{y:g}" text-anchor="{anchor}" {style}>{text}</text>')

    def panel(first, left, base, step, height, ticks, spacing):
        right = left + (len(counts) - first) * step
        scale = height / ticks[-1]
        for n in ticks:
            y = base - n * scale
            label(left-9, y+4, f"{n:,}", "end")
            svg.append(f'<path d="M{left} {y:g}H{right:g}" stroke="#d6e1e8"/>')
        for i in range(first, len(counts)+1, spacing):
            label(left+(i-first)*step, base+20, f"{i/10:g}", "middle")
        for i in range(first, len(counts)):
            n = counts[i]
            if not n:
                continue
            x, h = left + (i-first)*step, n*scale
            colour = red if i >= 100 else blue
            svg.append(f'<rect x="{x:g}" y="{base-h:.4f}" width="{step-0.45:g}" height="{h:.4f}"'
                       f' fill="{colour}"><title>{i/10:.1f}–{(i+1)/10:.1f} ms · {n:,} '
                       f'{"sample" if n == 1 else "samples"}</title></rect>')
        peak = first + np.argmax(counts[first:])
        x, y = left + (peak+1-first)*step, base-counts[peak]*scale
        svg.append(f'<path d="M{x+3:g} {y:g}h24" stroke="{red if peak >= 100 else blue}"/>')
        label(x+34, y+4, f"{counts[peak]:,} samples", style='font-weight="bold"')
        label(x+34, y+22, f"{peak/10:.1f}–{(peak+1)/10:.1f} ms")

    label(67, 23, "Samples per 0.1 ms interval", style='font-size="16" font-weight="bold"')
    panel(0, 67, 277, 5.4, 232, [0, 20000, 40000, 60000, 80000], 10)
    label(404, 326, "Latency (ms)", "middle", 'font-size="15"')
    svg.append('<rect x="345" y="12" width="403" height="217" rx="6" fill="#fff8f4" stroke="#eed7c9"/>')
    label(364, 39, f"{counts[100:].sum():,} samples at or above 10 ms",
          style=f'font-size="16" font-weight="bold" fill="{red}"')
    label(364, 60, "Same 0.1 ms bins on an expanded scale")
    panel(100, 421, 195, 12, 115, [0, 1000, 2000], 5)
    svg.append("</svg>")
    path.write_text("\n".join(svg) + "\n", encoding="utf-8")


def generate(output):
    directory = output / "fleet"
    (directory / "fleets").mkdir(parents=True, exist_ok=True)

    def save(name, data):
        (directory / name).write_text(
            json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
            encoding="utf-8")

    confirmation_times = load_confirmation_times()
    raw = "Latency is the time from sending a command to receiving the array controller’s reply."
    # Use the same measured cutoff for every subset, even when C19 is absent.
    reference_controller = "C19"
    cutoff_us = int(10 * np.median(confirmation_times[reference_controller]))

    def recorded(series, description=raw):
        payload = fleet(series, description)
        payload["long_replies"] = {
            "reference": reference_controller,
            "cutoff_us": cutoff_us,
            "times_us": {name: np.sort(t[t >= cutoff_us]).tolist()
                         for name, t in series.items() if t.max() >= cutoff_us},
        }
        return payload

    full = recorded(confirmation_times)
    save("array_controllers.json", full)
    write_profiles(output / "figures/swi_iceberg_display_profiles.csv", full, confirmation_times)
    write_histogram(output / "figures/swi_iceberg_confirmation_times.svg",
                    np.concatenate(list(confirmation_times.values())))

    six = {k: confirmation_times[k] for k in EXAMPLE}
    save("devices.json", recorded(six))
    fixed = build_fleet({k: v / 1000 for k, v in six.items()},
                        band_offsets=(-1, -0.5, -0.25, 0.5, 1, 2))
    fixed["description"] = (
        "The boundaries lie 1, 0.5 and 0.25 ms below each controller’s median latency "
        "and 0.5, 1 and 2 ms above it. The upper cap shows the share of samples "
        "more than 2 ms above the median. Clock alignment across capture files is unverified."
    )
    save("band-offsets.json", fixed)

    # Consecutive differences must never cross an array controller boundary.
    changes = {k: np.diff(v) for k, v in six.items()}
    centre = np.median(np.concatenate(list(changes.values())))
    signed = {k: v - centre for k, v in changes.items()}
    save("signed.json", fleet(signed,
         "Each sample is the change in latency between consecutive commands to the same "
         f"controller, minus the median change across all six controllers ({centre / 1000:.3f} ms)."))

    # A signed example where one array controller's median exceeds the group's display limit.
    reference = np.median(np.concatenate(list(confirmation_times.values())))
    offsets = {k: v - reference for k, v in confirmation_times.items() if "C14" <= k <= "C21"}
    save("overshoot.json", fleet(offsets,
         f"Each sample is the latency minus the median across all 72 array controllers ({reference / 1000:.3f} ms). "
         "The display limits use the eight selected controllers."))

    blocks = {f"{k}/{i:02d}": block for k, v in six.items()
              for i, block in enumerate(np.array_split(v, 50), 1)}
    save("devices300.json", recorded(blocks,
         "For each of six array controllers, the latency samples form 50 consecutive groups in command order. "
         "C10/01 is the first group for C10. Each sample appears once."))

    # Keep the existing links to twelve groups of six and three groups of 48.
    labels = list(confirmation_times)
    groups = {i + 1: labels[start:start + 6] for i, start in enumerate(range(0, 72, 6))}
    for i, start in enumerate(range(0, 72, 24)):
        groups[101 + i] = labels[:start] + labels[start + 24:]
    index = []
    for number, names in groups.items():
        filename = f"fleet-{number}.json"
        save(f"fleets/{filename}", recorded({k: confirmation_times[k] for k in names}))
        index.append({"file": filename, "objects": len(names)})
    save("fleets/index.json", index)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    generate(parser.parse_args().output)
