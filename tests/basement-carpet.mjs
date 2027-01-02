// Test the public renderer against the two examples with negative values.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { DISPLAY_VERSION, renderDevices, M_TOP, PLOT_H } from "../docs/fleet/devices-svg.mjs";

const offsets = JSON.parse(readFileSync(new URL("../docs/fleet/overshoot.json", import.meta.url)));
const changes = JSON.parse(readFileSync(new URL("../docs/fleet/signed.json", import.meta.url)));

const samples = JSON.parse(readFileSync(new URL("../docs/samples/overshoot.json", import.meta.url)));
const signed = JSON.parse(readFileSync(new URL("../docs/samples/signed.json", import.meta.url)));

test("the published offset example matches the viewer with the median curve enabled", () => {
  const figure = new URL("../docs/figures/visual_v15_overshoot.svg", import.meta.url);
  assert.equal(readFileSync(figure, "utf8"), renderDevices(offsets, { samples, curves: { median: true } }));
});

for (const profile of ["width", "colour"]) {
  test(profile + ": eight basement carpets are visible with empty seat pads", () => {
    assert.equal(DISPLAY_VERSION, offsets.display_version);
    // All eight minima are below the fleet basement but inside their own lower boundaries.
    assert.ok(offsets.devices.every(d => d.bottoming === 0 && d.min < -0.246 && d.min >= d.lower));
    for (const curvesOnly of [false, true]) {
      const svg = renderDevices(offsets, { samples, profile, curvesOnly });
      assert.equal(svg.match(/aria-label="C\d+ minimum [^"]* &lt; display limit -0\.25"/g)?.length, 8);
      assert.equal(svg.match(/<text [^>]*>-0\.8[56]<\/text>/g)?.length, 8);
      assert.equal((svg.match(/<title>[^<]*· basement carpet ·/g) ?? []).length, curvesOnly ? 0 : 8);
      assert.equal(svg.includes("C19 · basement carpet · 1079 samples"), !curvesOnly);
      assert.equal(samples.C19.filter(v => v === -.246).length, 17);
    }
  });

  test(profile + ": a nonempty seat pad gets a carpet only when the minimum crosses the basement", () => {
    const svg = renderDevices(changes, { samples: signed, profile });
    assert.ok(svg.includes("C10 · basement carpet · 84 samples"));
    assert.equal(svg.match(/<title>[^<]*basement carpet/g)?.length, 6);
    const curves = renderDevices(changes, { samples: signed, profile, curvesOnly: true });
    assert.ok(curves.includes("C10 minimum -10.80 &lt; display limit -4.60"));
    assert.ok(!curves.includes("basement carpet"));
    // At ×10 the pooled minimum is on the boundary, so no controller crosses it.
    const expanded = renderDevices(changes, { samples: signed, profile, clipMultiple: 10 });
    assert.ok(!expanded.includes("C10 minimum"));
    assert.ok(!expanded.includes("basement carpet"));
  });
}

test("both margins use ticks only if neither carpet nor number is drawn", () => {
  for (const profile of ["width", "colour"]) {
    for (const curvesOnly of [false, true]) {
      for (const slot of [4, 56]) {
        for (const exact of [true, false]) {
          const svg = renderDevices(offsets, {
            profile, curvesOnly, ultraCompact: true, ultraSlot: slot,
            samples: exact ? samples : undefined,
          });
          assert.doesNotMatch(svg, /l -4 -?7 l 8 0 z/);
          for (const [edge, kind] of [["roof", "maximum"], ["basement", "minimum"]]) {
            const ticks = [...svg.matchAll(new RegExp('<line data-limit-tick="' + edge + '"[^>]*>', 'g'))];
            const labels = svg.match(new RegExp('aria-label="C[0-9]+ ' + kind + ' ', 'g')) ?? [];
            const crossed = offsets.devices.filter(d => edge === "roof" ? d.max > .246 : d.min < -.246);
            assert.equal(ticks.length, curvesOnly || !exact ? crossed.length - labels.length : 0);
            if (slot === 4 && curvesOnly) assert.ok(ticks.length > 0);
            if (slot === 56) assert.equal(ticks.length, 0);
            for (const [line] of ticks) {
              const ys = [...line.matchAll(/ y[12]="([0-9.]+)"/g)].map(m => Number(m[1]));
              assert.equal(ys.length, 2);
              assert.ok(ys.every(y => edge === "roof" ? y < M_TOP : y > M_TOP + PLOT_H));
            }
          }
        }
      }
    }
  }
});
