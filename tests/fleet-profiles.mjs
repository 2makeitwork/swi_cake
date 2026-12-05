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

// This function runs in a same-origin page containing the distributed fleet viewer.
async function verifyProfiles() {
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

  await waitForSource("devices.json");
  expect(profile() === "width", "A new dataset should open in the width profile");
  select("#display-profile", "colour");
  const bands = [...frame.contentDocument.querySelectorAll("#chart [data-share]")];
  expect(bands.length > 20 && new Set(bands.map(b => b.getAttribute("width"))).size === 1,
    "All occupied bands, caps and continuations should have the same width");
  expect(bands.some(b => b.getAttribute("aria-label").startsWith("Pooled ·")), "Missing pooled column");
  bands[0].focus();
  expect(element("#tooltip").textContent.includes("%"), "Keyboard inspection should show the percentage");

  element("#tgl-curve-median").click();
  element("#chart").dispatchEvent(new WheelEvent("wheel", { deltaY: -120, clientY: 300 }));
  const { min, max } = saved();
  select("#display-profile", "width");
  select("#display-profile", "colour");
  expect(saved().min === min && saved().max === max, "Switching profiles changed the vertical range");
  select("#sel-data", "signed.json");
  await waitForSource("signed.json");
  expect(profile() === "width", "A new dataset inherited another dataset’s profile");
  select("#sel-data", "devices.json");
  await waitForSource("devices.json");
  expect(profile() === "colour" && element("#tgl-curve-median").checked, "Saved settings were lost");
  expect(saved().min === min && saved().max === max, "Switching datasets changed the vertical range");
  // Start a new document with no profile or controls in the URL.
  const loaded = new Promise(resolve => frame.addEventListener("load", resolve, { once: true }));
  frame.src = "/fleet/";
  await loaded;
  await waitForSource("devices.json");
  expect(profile() === "colour" && element("#tgl-curve-median").checked, "Refresh lost the saved choices");
  expect(saved().min === min && saved().max === max, "Refresh changed the vertical range");
}

test("both fleet profiles use the same data and preserve the selected view", async t => {
  const contentTypes = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".css": "text/css" };
  let deviceRequests = 0;
  const site = createServer(async (request, response) => {
    const path = new URL(request.url, "http://localhost").pathname;
    if (path === "/") {
      response.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }).end(
        '<iframe width="940" height="650" src="/fleet/"></iframe><output id="result"></output><script>(' +
        verifyProfiles.toString() + ')().then(() => result.textContent="PASS", error => result.textContent=String(error))</script>');
      return;
    }
    if (!/^\/fleet\/[\w./-]*$/.test(path)) { response.writeHead(404).end(); return; }
    if (path === "/fleet/devices.json") deviceRequests++;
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
});
