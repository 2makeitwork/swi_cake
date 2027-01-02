// Exercise the public SVG renderer used by the viewer and offline figures.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { DISPLAY_VERSION, renderDevices } from "../docs/fleet/devices-svg.mjs";

const fleet = JSON.parse(readFileSync(new URL("../docs/fleet/devices.json", import.meta.url)));
const plant = JSON.parse(readFileSync(new URL("../docs/samples/250MW.json", import.meta.url)));
const samples = Object.fromEntries(Object.values(plant).map((v, i) => ["C" + String(i+1).padStart(2, "0"), v]));

for (const profile of ["width", "colour"]) {
  test(profile + ": roof excludes ties and keeps cap independent", () => {
    assert.equal(DISPLAY_VERSION, "1.5");
    assert.equal(DISPLAY_VERSION, fleet.display_version);
    assert.equal(samples.C64.filter(v => v === 2.631).length, 2);
    for (const curvesOnly of [false, true]) {
      const svg = renderDevices(fleet, {samples, profile, curvesOnly});
      assert.ok(svg.includes("C64 maximum"));
      assert.equal(svg.includes("C64 · roof carpet · 1455 samples"), !curvesOnly);
      assert.equal(svg.includes("C64 · upper tail · 1773 samples"), !curvesOnly);
      assert.ok(!svg.includes("Pooled · roof carpet"));
    }
    const summary = renderDevices(fleet, {profile});
    assert.match(summary, /C64 maximum/);
    assert.match(summary, /C64 · Roof carpet share unavailable/);
    assert.doesNotMatch(summary, /C64 · roof carpet ·/);
  });

  test(profile + ": 1000 ms roof can cross an occupied band even with an empty topping", async () => {
    const {withBandOffsets} = await import("../docs/fleet/devices-svg.mjs");
    const read = dir => JSON.parse(readFileSync(new URL("../docs/" + dir + "/100MW.json", import.meta.url)));
    const raw = read("samples");
    const data = withBandOffsets(read("fleet"), raw, [-1000,-500,-100,100,500,1000]);
    const opts = {samples: raw, profile, clipMultiple: 1000 / data.global.median, interactive: true};
    const svg = renderDevices(data, {samples: raw, profile, roof: 1000, interactive: true});
    assert.equal(svg, renderDevices(data, opts));
    assert.match(svg, /Band 937\.383–937\.383 ms/);
    assert.doesNotMatch(svg, /l -4 -?7 l 8 0 z|data-limit-tick/);
    assert.equal(data.devices.find(d => d.label === ".15").topping, 0);
    assert.match(svg, /\.15 · Roof carpet\s+49 of 494 samples \(9\.92%\)\s+Above roof 1,000 ms/);
    assert.match(svg, /\.32 · Roof carpet\s+14 of 494 samples \(2\.83%\)/);
    assert.doesNotMatch(svg, /\.4 · Roof carpet/);
    assert.throws(() => renderDevices(data, {...opts, samples: {".2": [0]}}), /do not match/);
  });
}

test("an exact roof keeps ties inside and uses both signed limits", async () => {
  const {fullDomain} = await import("../docs/fleet/devices-svg.mjs");
  const data = {global: {min: -100, max: 100, median: 49, madn: 1}};
  assert.ok(1 / 49 * 49 < 1);
  assert.deepEqual(fullDomain(data, 1 / 49, 1), [-1, 1]);
  assert.deepEqual(fullDomain(data, 1.25), [-61.25, 61.25]);
  assert.deepEqual(fullDomain(fleet, 3, 4.385), [fleet.global.min, 4.385]);
  const svg = renderDevices(fleet, {samples, roof: 4.385, interactive: true});
  assert.match(svg, /C19 · Roof carpet\s+693 of 5,138 samples/);
  for (const roof of [-1, 0, NaN, Infinity]) {
    assert.throws(() => renderDevices(fleet, {roof}), /roof/);
  }
});
