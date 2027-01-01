// Exercise the same standalone module that ships with the fleet viewer.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { renderDevices, shareColour, shareScale } from "../docs/fleet/devices-svg.mjs";

const fleet = JSON.parse(readFileSync(new URL("../docs/fleet/devices.json", import.meta.url)));
const palette = [[250, 230, 140], [10, 50, 80]];
const plant = JSON.parse(readFileSync(new URL("../docs/samples/250MW.json", import.meta.url)));
const samples = Object.fromEntries(Object.values(plant).map((v, i) => ["C" + String(i+1).padStart(2, "0"), v]));
const options = { samples, profile: "colour", clipMultiple: 4 };

test("palettes use the full square-root scale and leave the defaults intact", () => {
  assert.equal(shareColour(.25), "rgb(81,126,156)");
  assert.equal(shareColour(0, palette), "rgb(250,230,140)");
  assert.equal(shareColour(.25, palette), "rgb(130,140,110)");
  assert.equal(shareColour(1, palette), "rgb(10,50,80)");
  assert.equal(shareColour(.1, palette), "rgb(174,173,121)");
  assert.equal(shareColour(.25), "rgb(81,126,156)");
  assert.equal(renderDevices(fleet, { palette }), renderDevices(fleet));
});

test("bands, tail caps, carpets and Pooled use the requested palette", () => {
  const original = renderDevices(fleet, { ...options, externalLegend: true });
  const custom = renderDevices(fleet, { ...options, palette, externalLegend: true });
  assert.match(custom, /Pooled · upper tail/);
  assert.match(custom, /roof carpet/);
  assert.doesNotMatch(custom, /share-scale/);
  let count = 0;
  const expected = original.replace(/fill="rgb\([^)]+\)"([^>]*data-share="([^"]+)")/g,
    (_, attrs, share) => {
      count++;
      const t = Math.sqrt(Number(share));
      const rgb = [250 - 240*t, 230 - 180*t, 140 - 60*t].map(Math.round);
      return 'fill="rgb(' + rgb.join(",") + ')"' + attrs;
    });
  assert.ok(count > 20);
  assert.equal(custom, expected);
  assert.equal(renderDevices(fleet, { ...options, externalLegend: true }), original);
});

test("both SVG and external legends use every stop", () => {
  const colours = [[246,230,140], [15,143,135], [9,25,66]];
  const svg = renderDevices(fleet, { ...options, palette: colours });
  const { stops, colour } = shareScale(colours);
  assert.deepEqual(stops.map(s => s.offset), [0, .5, 1]);
  for (const { offset, colour } of stops) {
    assert.ok(svg.includes('<stop offset="' + offset * 100 + '%" stop-color="' + colour + '"/>'));
    assert.equal(shareColour(offset ** 2, colours), colour);
  }
  assert.equal(shareColour(.25, colours), "rgb(15,143,135)");
  assert.equal((svg.match(/<stop /g) ?? []).length, 3);
  colours[1][0] = 99;
  assert.equal(colour(.25), stops[1].colour);
});

test("reject malformed palettes before rendering", () => {
  for (const bad of [[], [[0,0,0]], [[1,2,3],[1,2]], [[256,1,1],[1,1,1]],
                     [[1,2,3],[-1,0,0]], [[1.5,2,3],[0,0,0]], ["white","black"]]) {
    assert.throws(() => renderDevices(fleet, { ...options, palette: bad }), /palette/);
  }
});
