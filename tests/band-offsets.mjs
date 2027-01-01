// Read the same precomputed JSON shape as build_fleet(..., band_offsets=...).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { fullDomain, layoutOf, renderDevices } from "../docs/fleet/devices-svg.mjs";

const schema = {
  spec_version: "1.2", display_version: "1.3.3", edge_unit: "sample",
  resolution: null, z_min: null, z_max: null,
};

function distribution(median, edges = [-5, -2, -1, 0, 1, 3, 10],
                      band_limits = edges.map(offset => median + offset)) {
  // Most samples equal the median. The fixed offsets still define six bands.
  const lower = band_limits[0], upper = band_limits[6];
  return {
    ...schema, mode: "normal", n: 100, median, madn: 0, value: null,
    min: lower - 1, max: upper + 1, lower, upper, edges, band_limits, bottoming: 1, topping: 1,
    population: [1, 0, 0, 96, 0, 1], normalized: [.01, 0, 0, .96, 0, .01],
    band_lo: [lower, null, null, median, null, upper],
    band_hi: [lower, null, null, median, null, upper],
  };
}

const fleet = { ...schema, global: distribution(10), devices: [{...distribution(10), label: "A"}] };

for (const profile of ["width", "colour"]) {
  test(`${profile} draws offsets in milliseconds despite zero MADN`, () => {
    const svg = renderDevices(fleet, {profile, interactive: true});
    assert.doesNotMatch(svg, /MADN|NaN|undefined/);
    for (const label of ["A", "Pooled"]) {
      assert.ok(svg.includes(`${label} · 2 to 5 ms below median`));
      assert.ok(svg.includes(`${label} · 3 to 10 ms above median`));
      assert.ok(svg.includes(`${label} · upper tail · 1 sample`));
      assert.ok(svg.includes(`${label} · lower tail · 1 sample`));
    }
    assert.match(svg, /Above 20 ms/);
    assert.match(svg, /Below 5 ms/);
    for (const tick of [5, 8, 9, 10, 11, 13, 20]) {
      assert.ok(svg.includes(`>${tick}.00</text>`), `missing tick at ${tick} ms`);
    }
  });
}

test("the requested unit labels the axis, bands, limits and observed values without rescaling", () => {
  for (const profile of ["width", "colour"]) {
    for (const interactive of [true, false]) {
      const opts = {profile, interactive};
      const original = renderDevices(fleet, opts);
      const svg = renderDevices(fleet, {...opts, unit: "µs"});
      assert.match(svg, />µs<\/text>/);
      assert.match(svg, /3 to 10 µs above median/);
      if (interactive) {
        assert.match(svg, /Below 5 µs/);
        assert.match(svg, /Above 20 µs/);
        assert.match(svg, /Band 10–10 µs/);
        assert.match(svg, /Median 10 µs · Range 4–21 µs/);
      }
      assert.equal(svg.replaceAll("µs", "ms"), original);
      assert.doesNotMatch(svg, /\bms\b/);
    }
  }
  const escaped = renderDevices(fleet, {unit: 'a&b<"c">', interactive: true});
  assert.match(escaped, />a&amp;b&lt;&quot;c&quot;&gt;<\/text>/);
  assert.match(escaped, /Above 20 a&amp;b&lt;&quot;c&quot;&gt;/);
});

test("tooltip decimals format measurements without changing intervals, shares or the drawing", () => {
  for (const source of ["devices", "band-offsets"]) {
    const data = JSON.parse(readFileSync(new URL(`../docs/fleet/${source}.json`, import.meta.url)));
    const custom = source === "band-offsets";
    for (const profile of ["width", "colour"]) {
      const render = tooltipDecimals => renderDevices(data, {profile, interactive: true, clipMultiple: 5, tooltipDecimals});
      const auto = render();
      assert.equal(render("auto"), auto);
      assert.ok(auto.includes(custom ? "Above 3.1545 ms" : "Above 3.732 ms"));
      const fixed = render(3);
      assert.ok(fixed.includes(custom ? "Above 3.155 ms" : "Above 3.732 ms"));
      assert.ok(fixed.includes("Median 1.155 ms · Range 0.002–11.986 ms"));
      assert.ok(render(0).includes("Median 1 ms · Range 0–12 ms"));
      assert.ok(render(6).includes("Median 1.154500 ms · Range 0.002000–11.986000 ms"));
      const drawing = svg => svg.replace(/ aria-label="[^"]*"/g, "");
      for (let digits = 0; digits <= 6; digits++) {
        const svg = render(digits);
        assert.equal(drawing(svg), drawing(auto));
        assert.ok(svg.includes(custom ? "1,332 of 5,138 samples (25.92%)" : "1,034 of 5,138 samples (20.12%)"));
      }
    }
  }
  for (const value of [-1, 7, 1.5, "3", NaN, true]) {
    assert.throws(() => renderDevices(fleet, {interactive: true, tooltipDecimals: value}), /tooltipDecimals/);
  }
});

test("filter uses pooled offsets, including both outer edges and excluding tails", () => {
  const devices = [4, 5, 8, 9, 10, 11, 13, 20, 21].map(median => ({
    ...distribution(median), label: String(median),
  }));
  const {visibleFlags} = layoutOf({...fleet, devices}, {
    zoneVisible: [false, true, false, true, false, false],
  });
  assert.deepEqual(visibleFlags, [true, false, true, false, true, false, false, false, true]);
});

test("a decimal tie uses the supplied pooled value, without repeating binary addition", () => {
  const edges = [-.75, -.5, -.1, 0, .1, .5, 1];
  const pooled = distribution(1.078, edges, [.328, .578, .978, 1.078, 1.178, 1.578, 2.078]);
  const device = distribution(.578, edges, [-.172, .078, .478, .578, .678, 1.078, 1.578]);
  const data = {...schema, global: pooled, devices: [{...device, label: "A"}]};
  assert.ok(pooled.median + edges[1] > device.median);
  const {visibleFlags} = layoutOf(data, {zoneVisible: [true, false, true, true, true, true]});
  assert.deepEqual(visibleFlags, [false]);
});

test("a nonzero MADN does not rescale offsets or change the pooled filter", () => {
  const counts = [20, 10, 10, 10, 10, 30];
  const pooled = {
    ...distribution(10), n: 110, madn: 4.4478, bottoming: 10, topping: 10,
    population: counts, normalized: counts.map(c => c / 110),
    band_lo: [5, 8, 9, 10, 11, 13], band_hi: [7, 8, 9, 10, 11, 20],
  };
  const data = {...fleet, global: pooled, devices: [{...pooled, label: "A"}]};
  const svg = renderDevices(data, {interactive: true});
  assert.match(svg, />13\.00<\/text>/);
  assert.match(svg, /A · 3 to 10 ms above median/);
  assert.match(svg, /Band 13–20 ms/);
  const devices = [{...distribution(13), label: "B"}];
  assert.deepEqual(layoutOf({...data, devices}, {
    zoneVisible: [true, true, true, true, true, false],
  }).visibleFlags, [false]);
});

test("an all-equal sample keeps a symmetric viewport despite asymmetric offsets", () => {
  const pooled = {
    ...distribution(10), min: 10, max: 10, bottoming: 0, topping: 0,
    population: [0, 0, 0, 100, 0, 0], normalized: [0, 0, 0, 1, 0, 0],
    band_lo: [null, null, null, 10, null, null], band_hi: [null, null, null, 10, null, null],
  };
  assert.deepEqual(fullDomain({...schema, global: pooled, devices: [{...pooled, label: "A"}]}), [9, 11]);
});

test("incompatible summaries cannot be mistaken for MADN bands", () => {
  for (const change of [{edge_unit: "madn"}, {spec_version: "1.1"}, {band_limits: undefined},
                        {lower: 4}, {upper: 21}, {median: 11},
                        {band_limits: [5, 8, 9, 10, 11, 11, 20]},
                        {band_limits: [5, 8, 9, 10, 11, 14, 20]},
                        {edges: [-5, -2, -1, 0, 1, 2, 10]}]) {
    const mixed = {...fleet, devices: [{...fleet.devices[0], ...change}]};
    assert.throws(() => renderDevices(mixed), /offset|schema/);
  }
});

test("custom colours apply to the width profile and leave the share scale intact", () => {
  const bandColors = ["#31a354", "#66c2a4", "#a1d99b", "#df6543", "#fdae61", "#a50f15"];
  const svg = renderDevices(fleet, {bandColors});
  for (const i of [0, 3, 5]) assert.ok(svg.includes('fill="' + bandColors[i] + '"'));
  assert.equal(renderDevices(fleet, {profile: "colour", bandColors}), renderDevices(fleet, {profile: "colour"}));
  for (const bad of [[], "red", [...bandColors.slice(1), 'red" onload="x']]) {
    assert.throws(() => renderDevices(fleet, {bandColors: bad}), /six.*colours/i);
  }
});

test("recounting sorted samples matches Python, including C18 decimal ties", async () => {
  const { withBandOffsets } = await import("../docs/fleet/devices-svg.mjs");
  const read = name => JSON.parse(readFileSync(new URL("../docs/fleet/" + name + ".json", import.meta.url)));
  const reference = read("band-offsets");
  const base = read("devices");
  const columns = Object.values(read("../samples/250MW"));
  const samples = Object.fromEntries(base.devices.map(({label}) => [label, columns[Number(label.substring(1))-1]]));
  const result = withBandOffsets(base, samples, [-1, -.5, -.25, .5, 1, 2]);
  for (const [i, row] of [result.global, ...result.devices].entries()) {
    const target = [reference.global, ...reference.devices][i];
    for (const field of ["median", "band_limits", "population", "band_lo", "band_hi", "bottoming", "topping", "normalized"]) {
      assert.deepEqual(row[field], target[field], (row.label ?? "Pooled") + " " + field);
    }
  }
  assert.equal(base.global.spec_version, "1.1");
  assert.ok(renderDevices(result).includes("1 to 2 ms above median"));
  for (const bad of [[1,2], [-2,-2,-1,1,2,3], [-3,-2,0,1,2,3], [-3,-2,-1,1,2,Infinity]]) {
    assert.throws(() => withBandOffsets(base, samples, bad), /offsets/);
  }
});
