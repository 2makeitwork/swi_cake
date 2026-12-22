// Exercise the public SVG renderer used by the viewer and offline figures.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { DISPLAY_VERSION, renderDevices } from "../docs/fleet/devices-svg.mjs";

const fleet = JSON.parse(readFileSync(new URL("../docs/fleet/devices.json", import.meta.url)));
const station = fleet.devices.find(d => d.label === "C10");
// Keep the fleet scale fixed. Trim only C10's topping so its upper outer
// band still extends beyond the pooled roof (2.796 > 2.631 ms).
station.n -= station.topping;
station.topping = 0;
station.normalized = station.population.map(count => count / station.n);
station.max = station.band_hi.at(-1);
delete fleet.long_replies;

for (const profile of ["width", "colour"]) {
  test(profile + ": an empty topping leaves the triangle and maximum without a roof carpet", () => {
    assert.equal(DISPLAY_VERSION, fleet.display_version);
    for (const curvesOnly of [false, true]) {
      const svg = renderDevices(fleet, { profile, curvesOnly });
      assert.ok(/<path [^>]*><title>C10 maximum 2\.80 &gt; display limit 2\.63<\/title>/.test(svg));
      assert.equal(svg.match(/<text [^>]*>2\.80<\/text>/g)?.length, 1);
      assert.ok(!svg.includes("C10 · roof continuation"));
      assert.equal(svg.includes("C64 · roof continuation of upper tail · 1773 samples"), !curvesOnly);
    }
  });
  test(profile + ": a maximum below the roof gets neither marker nor carpet", () => {
    const svg = renderDevices(fleet, { profile, clipMultiple: 4 });
    assert.ok(!svg.includes("C10 maximum"));
    assert.ok(!svg.includes("C10 · roof continuation"));
  });
}
