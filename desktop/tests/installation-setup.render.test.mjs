// This suite deliberately requires the shipped build and a real browser.
import test, { before, after, describe } from "node:test";
import assert from "node:assert/strict";
import * as playwright from "playwright";
import { PAD, distIsBuilt, launchBrowser, openRoute, startServer } from "./support/render-harness.mjs";
import { POPULATED_FIXTURES } from "./support/fixtures.mjs";

const profile = (name, availability = "available") => ({
  id: name, name: `RetroBat: ${name}`, root: `D:\\Games\\${name}`, identity: name,
  frontend: 'retrobat', runtime: 'unverified', installer_owner: 'retrobat',
  availability,
  paths: { roms: { path: `D:\\Games\\${name}\\roms`, exists: availability === "available" } },
  capabilities: Object.fromEntries(['launch', 'saves', 'states', 'metadata'].map((key) =>
    [key, { state: 'unknown', evidence: 'none', reason: 'Integration has not been validated.' }])),
  warnings: availability === "available" ? [] : ["Not found: roms"],
  scope: "Hardware emulation inventory only. Native games and storefronts are excluded.",
  effect: "Remember this diagnostic selection in Ludo only. Does not activate a launch/sync adapter or change frontend files.",
});
const setup = (profiles) => ({
  success: true, enabled: true, profiles, selected_root: "",
  notice: "Read-only previews. Existing emulator settings stay unchanged.",
});
const fixtures = (profiles) => ({
  get_emulator_status: POPULATED_FIXTURES.get_emulator_status,
  get_installation_setup_enabled: true,
  get_installation_setup: setup(profiles),
  get_config: { configured: true, url: "https://romm.example", username: "tester", has_password: true },
  save_config: { success: true },
  select_installation_setup: { success: true, selected_root: profiles[0]?.root },
});

async function activate(r, text, pad = false) {
  let reached = false;
  for (let i = 0; i < 50; i++) {
    const focused = await r.page.evaluate(() => {
      const element = document.activeElement;
      const rect = element?.getBoundingClientRect();
      return { text: element?.innerText?.trim(), x: rect?.x, y: rect?.y,
        width: rect?.width, height: rect?.height };
    });
    if (focused.text === text) { reached = true; break; }
    if (pad) {
      const target = await r.page.getByText(text, { exact: true }).boundingBox();
      assert.ok(target, `visible navigation target: ${text}`);
      const dx = target.x + target.width / 2 - (focused.x + focused.width / 2);
      const dy = target.y + target.height / 2 - (focused.y + focused.height / 2);
      const direction = Math.abs(dy) > 20 ? (dy < 0 ? "up" : "down") : (dx < 0 ? "left" : "right");
      await r.page.evaluate((direction) => {
        window.__rommGamepad.direction(direction);
        window.__rommGamepad.direction(null);
      }, direction);
    } else await r.page.keyboard.press("Tab");
    await r.page.waitForTimeout(100);
  }
  assert.ok(reached, `${pad ? "d-pad" : "Tab"} navigation reaches "${text}"`);
  if (pad) await r.pressPad(PAD.OK, { settleMs: 250 });
  else {
    await r.page.keyboard.press("Enter");
    await r.page.waitForTimeout(250);
  }
}
async function openWizard(browser, origin, pad) {
  const r = await openRoute(browser, origin, "/romm-sync-setup");
  await activate(r, "Get started", pad);
  // Keyboard equivalents of the bumper contract; no mouse activation.
  if (pad) {
    await r.pressPad(PAD.BUMPER_RIGHT);
    await r.pressPad(PAD.BUMPER_RIGHT);
  } else {
    await r.page.keyboard.press("e");
    await r.page.keyboard.press("e");
  }
  await activate(r, "Next", pad);
  await r.page.getByText("Installation diagnostics", { exact: true }).waitFor();
  return r;
}

describe("built installation setup diagnostics", () => {
  let browser;
  before(async () => {
    assert.ok(distIsBuilt(), "Run npm run build before the installation render suite.");
    browser = await launchBrowser(playwright);
  });
  after(async () => { await browser?.close(); });

  for (const pad of [false, true]) {
    test(`${pad ? "gamepad" : "keyboard"} completes setup with multiple installations after preview`, async () => {
      const profiles = [profile("First"), profile("Second")];
      const srv = await startServer({ fixtures: fixtures(profiles) });
      let r;
      try {
        r = await openWizard(browser, srv.origin, pad);
        assert.ok(!srv.calls.includes("select_installation_setup"));
        await activate(r, "RetroBat: Second (available)", pad);
        await r.page.getByText(`Preview: ${profiles[1].root}`, { exact: true }).waitFor();
        assert.ok(!srv.calls.includes("select_installation_setup"), "preview is read-only");
        const text = (await r.probe()).text;
        assert.ok(text.includes("saves: Unverified") && text.includes("states: Unverified"));
        assert.ok(text.includes("Does not activate"));
        let selected;
        await r.page.route("**/api/select_installation_setup", async (route) => {
          selected = route.request().postDataJSON().args[0];
          await route.fulfill({ json: { result: { success: true, selected_root: selected } } });
        });
        await activate(r, "Remember diagnostic selection", pad);
        assert.equal(selected, profiles[1].root);
        assert.ok((await r.probe()).text.includes("Active emulator settings are unchanged."));
        await activate(r, "Continue with existing emulator settings", pad);
        await activate(r, "Next", pad);
        await activate(r, "Finish & open library", pad);
        assert.equal((await r.probe()).path, "/romm-sync-library");
        assert.ok(srv.calls.includes("save_config"));
        assert.deepEqual(r.errors, []);
      } finally { await r?.close(); await srv.close(); }
    });

    test(`${pad ? "gamepad" : "keyboard"} completes setup without installations`, async () => {
      const srv = await startServer({ fixtures: fixtures([]) });
      let r;
      try {
        r = await openWizard(browser, srv.origin, pad);
        assert.ok((await r.probe()).text.includes("No installations found."));
        await activate(r, "Continue with existing emulator settings", pad);
        await activate(r, "Next", pad);
        await activate(r, "Finish & open library", pad);
        assert.equal((await r.probe()).path, "/romm-sync-library");
        assert.ok(!srv.calls.includes("select_installation_setup"));
        assert.deepEqual(r.errors, []);
      } finally { await r?.close(); await srv.close(); }
    });
  }

  test("partial/missing installations cannot be remembered; refresh recovers", async () => {
    const srv = await startServer({ fixtures: fixtures([profile("Incomplete", "partial"), profile("Offline", "missing")]) });
    let r;
    try {
      r = await openWizard(browser, srv.origin, false);
      await activate(r, "RetroBat: Incomplete (partial)");
      assert.ok((await r.probe()).text.includes("Not found: roms"));
      await activate(r, "Remember diagnostic selection");
      assert.ok(!srv.calls.includes("select_installation_setup"));
      await activate(r, "RetroBat: Offline (missing)");
      assert.ok((await r.probe()).text.includes("missing"));
      await r.page.route("**/api/get_installation_setup", (route) =>
        route.fulfill({ json: { result: setup([profile("Recovered")]) } }));
      await activate(r, "Refresh diagnostics");
      await activate(r, "RetroBat: Recovered (available)");
      assert.ok((await r.probe()).text.includes("Preview: D:\\Games\\Recovered"));
      assert.ok(!srv.calls.includes("select_installation_setup"));
      assert.deepEqual(r.errors, []);
    } finally { await r?.close(); await srv.close(); }
  });

  test("discovery and failed-write errors stay visible and can be retried", async () => {
    const srv = await startServer({ fixtures: {
      ...fixtures([profile("First")]),
      get_installation_setup: { success: false, enabled: true, message: "Drive unavailable. Retry." },
    } });
    let r;
    try {
      r = await openWizard(browser, srv.origin, false);
      assert.ok((await r.probe()).text.includes("Drive unavailable. Retry."));
      await r.page.route("**/api/get_installation_setup", (route) =>
        route.fulfill({ json: { result: setup([profile("First")]) } }));
      await activate(r, "Refresh diagnostics");
      await activate(r, "RetroBat: First (available)");
      await r.page.route("**/api/select_installation_setup", (route) =>
        route.fulfill({ json: { result: { success: false, message: "Settings destination busy. Retry." } } }));
      await activate(r, "Remember diagnostic selection");
      assert.ok((await r.probe()).text.includes("Settings destination busy. Retry."));
      await r.page.unroute("**/api/select_installation_setup");
      await activate(r, "Remember diagnostic selection");
      assert.ok((await r.probe()).text.includes("Diagnostic selection remembered."));
      assert.deepEqual(r.errors, []);
    } finally { await r?.close(); await srv.close(); }
  });

  test("the host folder picker adds a portable root for preview without writes", async () => {
    const srv = await startServer({ fixtures: fixtures([]) });
    let r;
    try {
      r = await openWizard(browser, srv.origin, false);
      const portable = profile("Portable");
      await r.page.evaluate((root) => {
        window.__rommDesktop = {
          ...window.__rommDesktop,
          pickFolder: async () => root,
        };
      }, portable.root);
      let requestedRoots;
      let reselectedRoot;
      await r.page.route("**/api/get_installation_setup", async (route) => {
        requestedRoots = route.request().postDataJSON().args[0];
        reselectedRoot = route.request().postDataJSON().args[1];
        await route.fulfill({ json: { result: setup([portable]) } });
      });
      await activate(r, "Choose installation folder", true);
      assert.deepEqual(requestedRoots, [portable.root]);
      assert.equal(reselectedRoot, portable.root);
      await activate(r, "RetroBat: Portable (available)", true);
      assert.ok((await r.probe()).text.includes(`Preview: ${portable.root}`));
      assert.ok(!srv.calls.includes("select_installation_setup"));
      await activate(r, "Refresh diagnostics", true);
      assert.equal(reselectedRoot, "", "refresh is not explicit consent to a replaced installation");
      await r.page.evaluate(() => { window.__rommDesktop.pickFolder = async () => null; });
      await activate(r, "Choose installation folder");
      assert.ok(!(await r.probe()).text.includes("Folder picker could not open."));
      assert.deepEqual(r.errors, []);
    } finally { await r?.close(); await srv.close(); }
  });

  test("disabled diagnostics do not block the existing wizard on failed discovery", async () => {
    const srv = await startServer({ fixtures: {
      ...fixtures([]), get_installation_setup_enabled: false,
      get_installation_setup: { success: false, enabled: false, message: "Invalid inventory" },
    } });
    let r;
    try {
      r = await openRoute(browser, srv.origin, "/romm-sync-setup");
      assert.ok(!srv.calls.includes("get_installation_setup"), "welcome must not scan installation drives");
      await activate(r, "Get started");
      await r.page.keyboard.press("e");
      await r.page.keyboard.press("e");
      await activate(r, "Next");
      assert.ok(!(await r.probe()).text.includes("Installation diagnostics"));
      await activate(r, "Next");
      await activate(r, "Finish & open library");
      assert.equal((await r.probe()).path, "/romm-sync-library");
      assert.deepEqual(r.errors, []);
    } finally { await r?.close(); await srv.close(); }
  });
});
