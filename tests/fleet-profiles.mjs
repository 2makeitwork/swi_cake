// Run with node --test tests/fleet-profiles.mjs. Set CHROME_BIN for Chromium.
import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { extname, join } from "node:path";
import test from "node:test";
import { promisify } from "node:util";
import { gunzipSync } from "node:zlib";

// This function runs in a same-origin page containing the distributed fleet viewer.
async function verifyProfiles(recorded) {
  const frame = document.querySelector("iframe");
  const element = selector => frame.contentDocument.querySelector(selector);
  const delay = () => new Promise(resolve => setTimeout(resolve, 30));
  async function waitFor(check) {
    for (let attempt = 0; attempt < 180; attempt++) {
      if (check()) return;
      await delay();
    }
    throw new Error("Timed out waiting for " + check);
  }
  function expect(value, message) {
    if (!value) throw new Error(message);
  }
  function select(id, value) {
    const control = element(id);
    control.value = value;
    control.dispatchEvent(new Event("change", { bubbles: true }));
  }
  const profile = () => element("#display-profile").value;
  const saved = () => JSON.parse(localStorage.getItem("swi-iceberg-view:devices.json"));
  async function waitForSource(name) {
    await waitFor(() => element("#chart svg") && element("#fleet-name").textContent.includes(name));
  }
  async function openSource(name) {
    const loaded = new Promise(resolve => frame.addEventListener("load", resolve, { once: true }));
    frame.src = "/fleet/?data=" + name;
    await loaded;
  }
  async function checkPlant(mw, expectedProfile, clip, slot) {
    await waitFor(() => element("#sel-data")?.value === mw + "MW.json" && element("#chart svg"));
    expect(!element("#controls details, #controls summary"), "Plant controls must not collapse");
    for (const selector of ["#tgl-ultraw", "#measure-visible", "#tgl-clip", "[data-zone]", "#tgl-collapse"]) {
      expect(element(selector)?.getClientRects().length, mw + " MW should always show " + selector);
    }
    const option = element("#sel-data").selectedOptions[0].textContent;
    expect(option.replace(/\s/g, "").toLowerCase().includes(mw + "mw"), "Wrong plant label: " + option);
    expect(profile() === expectedProfile && element("#tgl-clip").value === String(clip) &&
      element("#tgl-ultra").checked && element("#tgl-ultraw").value === String(slot),
      mw + " MW should show " + expectedProfile + " with clip " + clip + " and slot " + slot);
    // At 1× zoom the slider sets the distance between device centres in both profiles.
    const centre = device => {
      const { left, width } = paperMark(device, "2").getBoundingClientRect();
      return left + width / 2;
    };
    const spacing = centre(".3") - centre(".2");
    expect(element("#tgl-ultraw").max === "100" && element("#ultraw-readout").textContent === slot + "px" &&
      Math.abs(spacing - slot) < 0.01, mw + " MW " + profile() + " drew " + spacing + " px, expected " + slot);
    const labels = [...frame.contentDocument.querySelectorAll("#chart svg text")].map(t => t.textContent.trim());
    for (const label of mw === 100 ? [".2", ".15", ".32", ".36"] : [".21"]) {
      expect(labels.includes(label), mw + " MW is missing device label " + label);
    }
    if (slot === 100) {
      const names = [...frame.contentDocument.querySelectorAll("#chart svg text")]
        .filter(t => /^\.\d+$/.test(t.textContent));
      expect(names.length === (mw === 100 ? 48 : 72), "Missing device labels at 100 px");
      const chart = element("#chart");
      chart.scrollLeft = chart.scrollWidth;
      const last = names.at(-1).getBoundingClientRect();
      const bounds = chart.getBoundingClientRect();
      expect(chart.scrollLeft > 0 && last.left >= bounds.left && last.right <= bounds.right &&
        Math.abs(last.left + last.width / 2 - centre(names.at(-1).textContent)) < 0.1,
        "The last device label should be reachable and centred below its column");
      chart.scrollLeft = 0;
    }
    expect(!/NaN|undefined/.test(element("#chart svg").outerHTML), "Invalid chart value at " + mw + " MW");
    expect(!element("[data-replies]"), "Paper datasets should show summaries only");
  }
  function paperMark(device, region) {
    return element('#chart [data-device="' + device + '"][data-region="' + region + '"]');
  }
  function checkInspection() {
    const topping = paperMark(".2", "topping");
    const roof = paperMark(".2", "roof");
    const band = paperMark(".15", "2");
    expect(topping && roof && +topping.dataset.share === 94 / 493 && +roof.dataset.share === 94 / 493,
      ".2 should have 94 of 493 samples in its topping and roof carpet");
    expect(band && +band.dataset.share === 242 / 494, "Wrong .15 lower inner band");
    expect(!paperMark(".15", "topping") && !paperMark(".15", "roof"),
      "An empty .15 topping should leave the roof carpet blank");
    const tooltip = element("#tooltip");
    function checkTip(action) {
      const text = tooltip.textContent.toLowerCase();
      expect(!tooltip.classList.contains("hidden") &&
        [".2", "topping", "94", "493", "19.07%", "ms"].every(word => text.includes(word)),
        action + " should show the .2 topping in " + profile() + ": " + text);
    }
    expect(topping.tabIndex === 0, "The topping should be reachable by keyboard");
    topping.focus();
    checkTip("Keyboard focus");
    band.focus();
    expect(tooltip.textContent.includes(".15") && tooltip.textContent.includes("242"),
      "Focus should move to the .15 band");
    band.blur();
    expect(tooltip.classList.contains("hidden"), "Blur should dismiss the tooltip");
    // Hit-test the painted mark so a transparent layer cannot silently intercept the pointer.
    topping.scrollIntoView({ block: "center", inline: "nearest" });
    const { left, top, width, height } = topping.getBoundingClientRect();
    const clientX = left + width / 2, clientY = top + height / 2;
    const target = frame.contentDocument.elementFromPoint(clientX, clientY);
    expect(target, ".2 topping is outside the visible chart");
    target.dispatchEvent(new MouseEvent("mousemove", { bubbles: true, clientX, clientY }));
    checkTip("Hover");
    const outer = paperMark(".2", "5");
    expect(outer.getAttribute("aria-label").includes("322.757–328.218 ms"),
      "Hover should give the observed range, not the interval boundaries");
    const gapY = (top + height + outer.getBoundingClientRect().top) / 2;
    const gap = frame.contentDocument.elementFromPoint(clientX, gapY);
    gap.dispatchEvent(new MouseEvent("mousemove", {bubbles: true, clientX, clientY: gapY}));
    expect(tooltip.classList.contains("hidden"), "No samples occupy the gap below .2’s topping");
    if (profile() === "colour") {
      expect(element("#display-profile").selectedOptions[0].textContent === "Heat map",
        "Use the heat map name from the paper");
      expect(element("#colour-key .share-gradient").style.background.includes("255, 248, 195"),
        "The key should use the heat map colours from the paper");
      expect(roof.getAttribute("fill") === topping.getAttribute("fill"),
        "Carpet and topping must show the same share");
    }
  }
  function region(label) {
    const mark = [...frame.contentDocument.querySelectorAll("#chart rect")].find(rect =>
      rect.querySelector("title")?.textContent.startsWith(label + " · "));
    expect(mark, "Missing region " + label);
    return mark;
  }
  function checkReplies(expected) {
    const dots = [...frame.contentDocument.querySelectorAll("#chart [data-reply-us]")];
    const actual = dots.map(dot => dot.getAttribute("aria-label"));
    const labels = expected.map(([name, us]) => name + " · " + (us / 1000).toFixed(3) + " ms");
    expect(actual.sort().join() === labels.sort().join(), "Unexpected replies in " + profile());
    const axis = [...frame.contentDocument.querySelectorAll("#chart [data-replies] line")];
    const levels = axis.filter(line => line.x1.baseVal.value !== line.x2.baseVal.value);
    const y = levels.map(line => line.getBoundingClientRect().top);
    const bottom = Math.max(...y), top = Math.min(...y);
    const centre = (mark, dim, size) => {
      const b = mark.getBoundingClientRect();
      return b[dim] + b[size] / 2;
    };
    const positions = new Map();
    for (const dot of dots) {
      const name = dot.getAttribute("aria-label").split(" · ")[0];
      if (!positions.has(name)) {
        const band = region(name + " · -1 to 0 MADN");
        positions.set(name, centre(band, "left", "width"));
      }
      const expectedY = bottom - (+dot.dataset.replyUs - 11545) * (bottom - top) / (12200 - 11545);
      expect(Math.abs(centre(dot, "left", "width") - positions.get(name)) < 0.01,
        name + " dot is off its column in " + profile());
      expect(Math.abs(centre(dot, "top", "height") - expectedY) < 0.01,
        name + " dot is at the wrong time");
    }
    return dots;
  }
  function checkUpperCaps() {
    const pooled = region("Pooled · upper tail");
    const device = region("C64 · upper tail");
    expect(!element("#chart").textContent.includes("Pooled · lower tail"), "An empty tail has a cap");
    for (const cap of [pooled, device]) {
      expect(cap.getBBox().height === 4,
        cap.textContent + " has height " + cap.getBBox().height + " instead of 4 in " + profile());
    }
    if (profile() === "width") {
      // Each cap uses its own distribution's body scale, even in the faint pooled background.
      const relativeWidth = (cap, band) => cap.getBBox().width / region(band).getBBox().width;
      expect(Math.abs(relativeWidth(pooled, "Pooled · -1 to 0 MADN") - 7598 / 15438) < 1e-5,
        "Pooled cap width lost the pooled tail share");
      expect(Math.abs(relativeWidth(device, "C64 · -1 to 0 MADN") - 1773 / 2576) < 1e-5,
        "Device cap width lost the device tail share");
    } else {
      expect(+pooled.dataset.share === 7598 / 30994 && +device.dataset.share === 1773 / 5168,
        "Tail colours should use each distribution's own sample count");
      expect(pooled.getAttribute("fill") !== device.getAttribute("fill"), "Tail shades should differ");
    }
  }

  await checkPlant(100, "width", 3, 16);
  checkInspection();
  function key(key) {
    frame.contentDocument.activeElement.dispatchEvent(new KeyboardEvent("keydown", {key, bubbles: true}));
  }
  paperMark(".2", "topping").focus();
  key("t");
  expect(profile() === "colour" && frame.contentDocument.activeElement === paperMark(".2", "topping"),
    "Switching profiles should keep focus on the same tail");
  const reading = +element("#measure-slider").value;
  key("m");
  expect(!element("#measure-visible").checked && !element("[data-measure-line]"), "M hides the line");
  key("+");
  expect(+element("#measure-slider").value > reading && element("[data-measure-line]"),
    "+ shows the line and moves it up");
  key("-");
  expect(Math.abs(+element("#measure-slider").value - reading) < 1e-7, "- moves the line back");
  key("0");
  key("t");
  expect(profile() === "width", "T restores Population by width");
  select("#tgl-ultraw", "25");
  await checkPlant(100, "width", 3, 25);
  select("#display-profile", "colour");
  await checkPlant(100, "colour", 3, 25);
  checkInspection();
  select("#tgl-ultraw", "100");
  await checkPlant(100, "colour", 3, 100);
  select("#display-profile", "width");
  await checkPlant(100, "width", 3, 100);
  select("#display-profile", "colour");
  checkInspection();
  select("#sel-data", "250MW.json");
  await checkPlant(250, "width", 5, 12);
  select("#tgl-ultraw", "100");
  await checkPlant(250, "width", 5, 100);
  select("#display-profile", "colour");
  await checkPlant(250, "colour", 5, 100);
  const upper = paperMark(".21", "topping");
  expect(upper && +upper.dataset.share === 1034 / 5138, "Wrong .21 topping at 250 MW");
  select("#tgl-ultraw", "12");
  select("#display-profile", "width");
  select("#tgl-clip", "6");
  select("#sel-data", "100MW.json");
  await checkPlant(100, "colour", 3, 100);
  select("#sel-data", "250MW.json");
  await checkPlant(250, "width", 6, 12);
  // Reopen a bookmark saved before the PV capacity was corrected.
  const currentKey = "swi-iceberg-view:100MW.json";
  const oldView = localStorage.getItem(currentKey);
  expect(oldView, "The current PV view should be saved");
  localStorage.setItem("swi-iceberg-view:180MW.json",
    JSON.stringify({ ...JSON.parse(oldView), expanded: false }));
  localStorage.removeItem(currentKey);
  await openSource("180MW.json&profile=colour#legacy");
  await checkPlant(100, "colour", 3, 100);
  const canonical = new URL(frame.contentWindow.location.href);
  expect(canonical.searchParams.get("data") === "100MW.json" &&
    canonical.searchParams.get("profile") === "colour" && canonical.hash === "#legacy",
    "Opening an old PV link should update only the filename");
  expect(element("#sel-data").selectedOptions[0].textContent.includes("100 MW PV section"),
    "The viewer should identify the PV section");
  select("#tgl-ultraw", "14");
  await checkPlant(100, "colour", 3, 14);
  await openSource("100MW.json");
  await checkPlant(100, "colour", 3, 14);
  checkInspection();

  await openSource("array_controllers.json");
  await waitForSource("array_controllers.json");
  expect(profile() === "width", "A new dataset should open in the width profile");
  expect(recorded.length === 58 && element("#reply-summary").textContent.includes("58 replies from 27 array controllers"),
    "The full fleet should identify the 58 replies from 27 controllers");
  const full = checkReplies(recorded);
  const c19 = full.filter(dot => dot.getAttribute("aria-label").startsWith("C19 "));
  expect(c19.length === 3 && full.filter(d => d.getAttribute("fill") === c19[0].getAttribute("fill")).length === 3,
    "Only C19's three replies should have the highlight colour");
  c19[0].focus();
  expect(element("#tooltip").textContent === "C19 · 11.754 ms", "Keyboard focus lost the recorded precision");
  const guide = element("#reply-guide");
  expect(guide.getAttribute("visibility") === "visible" &&
    guide.x.baseVal.value + guide.width.baseVal.value / 2 === c19[0].cx.baseVal.value,
    "Keyboard focus should highlight the corresponding column");
  const longest = element('[data-reply-us="12262"]');
  longest.dispatchEvent(new MouseEvent("mousemove", {bubbles:true}));
  expect(element("#tooltip").textContent === "C18 · 12.262 ms", "Hover should identify C18's maximum");
  expect(guide.x.baseVal.value + guide.width.baseVal.value / 2 === longest.cx.baseVal.value,
    "The column highlight should follow the pointer");
  element("#tgl-curvesonly").click();
  expect(!element("[data-replies]") && element("#reply-summary").hidden, "Curves only should hide individual replies");
  element("#tgl-curvesonly").click();
  select("#display-profile", "colour");
  checkReplies(recorded);
  // The colour profile has a separate pooled column, which never receives a dot.
  select("#tgl-ultraw", "4");
  checkReplies(recorded);
  element("#chart").dispatchEvent(new WheelEvent("wheel", {deltaY:-120, shiftKey:true}));
  checkReplies(recorded);
  const hide = element('input[data-zone="3"]');
  hide.click();
  const filtered = recorded.filter(([label]) => element('[aria-label^="' + label + ' · -1 to 0 MADN"]'));
  expect(filtered.length && filtered.length < 58 && !filtered.some(([name]) => name === "C19"),
    "The median filter should hide C19 and leave other replies");
  checkReplies(filtered);
  element("#tgl-collapse").click();
  checkReplies(filtered);
  element("#tgl-collapse").click();
  hide.click();
  element("#chart").dispatchEvent(new WheelEvent("wheel", {deltaY:120, shiftKey:true}));
  select("#tgl-ultraw", "8");
  select("#display-profile", "width");
  element("#tgl-ultra").click();
  element("#chart").scrollLeft = 300;
  checkReplies(recorded);
  select("#sel-data", "devices.json");
  await waitForSource("devices.json");
  const six = recorded.filter(([id]) => ["C10","C18","C19","C54","C59","C64"].includes(id));
  checkReplies(six);
  expect(element("#reply-summary").textContent.includes("7 replies from 3 array controllers"), "Incorrect subset count");
  expect(element("#fleet-name").textContent.includes("30,994 samples"), "Incorrect six-controller count");
  expect(!element('#chart').textContent.includes("Pooled · upper tail"), "Pooled cap lies above 2.631 ms");
  // The pooled upper boundary is 3.128 ms. Bring it inside the 3.508 ms limit.
  select("#tgl-clip", "4");
  checkUpperCaps();
  select("#display-profile", "colour");
  checkUpperCaps();
  const bands = [...frame.contentDocument.querySelectorAll("#chart [data-share]")];
  expect(bands.length > 20 && new Set(bands.map(b => b.getAttribute("width"))).size === 1,
    "All occupied bands, caps and continuations should have the same width");
  expect(bands.some(b => b.getAttribute("aria-label").startsWith("Pooled ·")), "Missing pooled column");
  bands[0].focus();
  expect(element("#tooltip").textContent.includes("%"), "Keyboard inspection should show the percentage");

  element("#tgl-curve-median").click();
  const sixBand = region("C19 · -1 to 0 MADN").getBoundingClientRect();
  element("#chart").dispatchEvent(new WheelEvent("wheel", { deltaY: -120, clientY: sixBand.top }));
  const { min, max } = saved();
  expect(max - min < 3.508, "The vertical zoom did not affect the main chart");
  checkReplies(six);
  select("#display-profile", "width");
  select("#display-profile", "colour");
  expect(saved().min === min && saved().max === max, "Switching profiles changed the vertical range");
  select("#sel-data", "signed.json");
  await waitForSource("signed.json");
  expect(!element("[data-replies]") && element("#reply-summary").hidden, "Changes are not raw confirmations");
  expect(profile() === "width", "A new dataset inherited another dataset’s profile");
  // Widen the clip so both pooled boundaries are inside the chart.
  select("#tgl-clip", "10");
  for (const mode of ["width", "colour"]) {
    select("#display-profile", mode);
    for (const side of ["upper", "lower"]) {
      const cap = region("Pooled · " + side + " tail");
      expect(cap.getBBox().height === 4, "The pooled " + side + " cap grew with the clip in " + mode);
      const count = side === "upper" ? 1826 : 467;
      expect(cap.textContent.includes(count + " samples") && cap.textContent.includes("of 30988)"),
        "Incorrect count for the centred changes");
      if (mode === "colour") expect(+cap.dataset.share === count / 30988, "Incorrect pooled share");
    }
  }
  select("#tgl-clip", "3");
  const bounds = element("#chart svg").getBoundingClientRect();
  element("#chart").dispatchEvent(new WheelEvent("wheel", { deltaY: -120, clientY: bounds.top + bounds.height / 2 }));
  expect(!element('#chart [aria-label^="Pooled · upper tail"], #chart [aria-label^="Pooled · lower tail"]'),
    "Zooming past the pooled boundaries should hide both caps");
  select("#sel-data", "array_controllers.json");
  await waitForSource("array_controllers.json");
  expect(element("#chart").scrollLeft === 300, "The restored fleet should keep its horizontal position");
  checkReplies(recorded);
  expect(element("#fleet-name").textContent.includes("72 columns · 371,650 samples"), "Incomplete fleet");
  expect(element("#fleet-name").textContent.includes("median 0.856 ms") &&
    element("#chart").textContent.includes("0.86"), "Full fleet median or axis rounding is incorrect");
  expect(element("#sel-data").selectedOptions[0].textContent === "All 72 array controllers",
    "Incorrect full fleet label");
  // At 4.28 ms all 72 individual upper boundaries are visible and all maxima exceed the plot.
  select("#tgl-clip", "5");
  for (let i = 1; i <= 72; i++) {
    const id = "C" + String(i).padStart(2, "0");
    const cap = region(id + " · upper tail");
    const edge = region(id + " · roof continuation of upper tail");
    expect(cap.getBBox().width === edge.getBBox().width &&
      cap.textContent === edge.textContent.replace("roof continuation of ", ""),
      id + " has inconsistent upper tail width or count");
  }
  expect(Math.abs(region("C64 · upper tail").getBBox().width /
    region("C64 · 2 to 3 MADN").getBBox().width - 1773 / 226) < 1e-5,
    "C64 upper tail and last body band should use the same width scale");
  select("#sel-data", "devices300.json");
  await waitForSource("devices300.json");
  expect(frame.contentDocument.querySelectorAll("[data-reply-us]").length === 7 &&
    element('[aria-label="C19/05 · 11.754 ms"]'), "Replies should follow their original groups");
  select("#display-profile", "colour");
  expect(region("C10/01 · -2 to -1 MADN").textContent.includes("1 sample (0.9615% of 104)"),
    "Incorrect readout for a single recorded sample");
  select("#sel-data", "overshoot.json");
  await waitForSource("overshoot.json");
  expect(!element("[data-replies]"), "Median offsets should have no confirmation dots");
  select("#tgl-clip", "3");
  if (!element("#tgl-curve-median").checked) element("#tgl-curve-median").click();
  expect(element("#chart circle") && element("#chart circle").cy.baseVal.value < 104,
    "The C19 median should be drawn above the 0.246 ms display limit");
  element("#btn-random").click();
  await waitForSource("fleets/fleet-");
  expect(!element("#fleet-name").textContent.includes("seed"), "The viewer should identify measured subsets");
  select("#sel-data", "devices.json");
  await waitForSource("devices.json");
  expect(profile() === "colour" && element("#tgl-curve-median").checked, "Saved settings were lost");
  expect(saved().min === min && saved().max === max, "Switching datasets changed the vertical range");
  // Start a new document with no profile or controls in the URL.
  await openSource("devices.json");
  await waitForSource("devices.json");
  expect(profile() === "colour" && element("#tgl-curve-median").checked, "Refresh lost the saved choices");
  expect(saved().min === min && saved().max === max, "Refresh changed the vertical range");
  await openSource("collectors.json");
  await waitForSource("array_controllers.json");
  expect(element("#tgl-clip").value === "5" && element("#chart").scrollLeft === 300,
    "Previous preview link lost display settings " + localStorage.getItem("swi-iceberg-view:collectors.json"));
  checkReplies(recorded);
}

test("both fleet profiles use the same data and preserve the selected view", async t => {
  const contentTypes = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".css": "text/css" };
  let deviceRequests = 0;
  let requests100 = 0, requests250 = 0;
  const times = JSON.parse(gunzipSync(await readFile(
    new URL("../examples/array_controller_confirmation_times_us.json.gz", import.meta.url))));
  const recorded = Object.entries(times).flatMap(([label, values]) =>
    values.filter(us => us >= 11545).map(us => [label, us]));
  const site = createServer(async (request, response) => {
    const path = new URL(request.url, "http://localhost").pathname;
    if (path === "/") {
      response.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }).end(
        '<iframe width="940" height="650" src="/fleet/"></iframe><output id="result"></output><script>(' +
        verifyProfiles.toString() + ')(' + JSON.stringify(recorded) +
        ').then(() => result.textContent="PASS", error => result.textContent=String(error))</script>');
      return;
    }
    if (!/^\/fleet\/[\w./-]*$/.test(path)) { response.writeHead(404).end(); return; }
    if (path === "/fleet/devices.json") deviceRequests++;
    if (path === "/fleet/100MW.json") requests100++;
    if (path === "/fleet/250MW.json") requests250++;
    const file = path.endsWith("/") ? path + "index.html" : path;
    try {
      const data = await readFile(new URL("../docs" + file, import.meta.url));
      response.writeHead(200, { "Content-Type": contentTypes[extname(file)], "Cache-Control": "no-store" }).end(data);
    } catch { response.writeHead(404).end(); }
  });
  site.listen(0, "127.0.0.1");
  await once(site, "listening");
  t.after(() => site.close());
  const profileDir = await mkdtemp(join(tmpdir(), "swi-iceberg-chrome-"));
  t.after(() => rm(profileDir, { recursive: true, force: true, maxRetries: 3 }));
  const { stdout } = await promisify(execFile)(process.env.CHROME_BIN || "google-chrome", [
    "--headless", "--disable-background-networking", "--disable-dev-shm-usage", "--no-first-run",
    "--user-data-dir=" + profileDir, "--virtual-time-budget=20000", "--dump-dom",
    "http://127.0.0.1:" + site.address().port + "/"
  ], { timeout: 45000 });
  assert.equal(stdout.match(/<output id="result">([^<]*)<\/output>/)?.[1], "PASS");
  assert.equal(deviceRequests, 2, "Only initial load and full refresh should fetch devices.json");
  assert.equal(requests100, 3, "Only initial load and two full refreshes should fetch 100MW.json");
  assert.equal(requests250, 1, "Switching back to the 250 MW plant should reuse its data");
});
