// The BIOS panel offers to sync again only when RomM changed something.
// Run against a fresh desktop build, like the other render tests.
import test from "node:test";
import assert from "node:assert/strict";

import { distIsBuilt, launchBrowser, openRoute, startServer } from "./support/render-harness.mjs";

let playwright = null;
try {
  playwright = await import("playwright");
} catch {
  console.warn("[bios-sync.render] playwright not installed — skipping");
}
const SKIP = !playwright ? "playwright is not installed"
  : !distIsBuilt() ? "no build — run `npm run build`" : false;

const inventory = (files, missing_count) => ({
  success: true, connected: true, platforms: [{
    slug: "psvita", platform_name: "PlayStation Vita", severity: "required", missing_count, changed_count: 0, files }],
});
const FILES = [{ name: "PSVUPDAT.PUP", size: 100, present: true }, { name: "font.pup", size: 50, present: false }];

async function open(fixtures, body, platform = "PlayStation Vita") {
  const srv = await startServer({ fixtures });
  let browser, r;
  try {
    browser = await launchBrowser(playwright);
    r = await openRoute(browser, srv.origin, "/romm-sync-bios");
    await r.activateText(platform);
    await body(r, srv);
    assert.deepEqual(r.errors, []);
  } finally {
    await r?.close();
    await browser?.close();
    await srv.close();
  }
}
const count = (r, text) => r.page.getByText(text).count();

test("what RomM changed is listed, and synced on request", { skip: SKIP }, () => open({
  get_bios_inventory: inventory(FILES, 1),
  check_bios_sync: { success: true, checked: true, changes: [
    { kind: "renamed", name: "font.pup", old: "PSP2UPDAT.PUP", size: 50 },
    { kind: "removed", name: "old.pup", old: "", size: 10 }] },
  sync_bios: { success: true, done: 2, failed: [] },
}, async (r, srv) => {
  assert.equal(await count(r, /font\.pup.*was PSP2UPDAT\.PUP/), 1);
  assert.equal(await count(r, /old\.pup.*no longer on RomM/), 1);
  assert.equal(await count(r, /Download 1 missing/), 0);
  await r.activateText("Sync again with RomM");
  assert.ok(srv.calls.includes("sync_bios"), `calls: ${srv.calls.join(", ")}`);
}));

test("identical files offer nothing", { skip: SKIP }, () => open({
  get_bios_inventory: inventory(FILES.slice(0, 1), 0),
  check_bios_sync: { success: true, checked: true, changes: [] },
}, async (r) => {
  assert.equal(await count(r, "Sync again with RomM"), 0);
  assert.equal(await count(r, /Looking for changes|didn’t answer/), 0);
}));

test("with none here yet it is a download, and an unanswered check says so", { skip: SKIP }, async () => {
  const none = [{ ...FILES[1] }];
  await open({ get_bios_inventory: inventory(none, 1),
    check_bios_sync: { success: true, checked: true, changes: [{ kind: "added", name: "font.pup", old: "", size: 50 }] },
  }, async (r) => {
    assert.equal(await count(r, "Sync again with RomM"), 0);
    assert.equal(await count(r, /Download 1 missing/), 1);
  });
  await open({ get_bios_inventory: inventory(FILES, 1),
    check_bios_sync: { success: true, checked: false, changes: [] },
  }, async (r) => {
    assert.equal(await count(r, /didn’t answer/), 1);
    assert.equal(await count(r, /Download 1 missing/), 1);
  });
});

test("after a first download, identical files offer nothing", { skip: SKIP }, async () => {
  let here = false;
  const file = () => ({ name: "font.pup", size: 50, present: here });
  await open({
    get get_bios_inventory() { return inventory([file()], here ? 0 : 1); },
    get check_bios_sync() {
      return { success: true, checked: true,
        changes: here ? [] : [{ kind: "added", name: "font.pup", old: "", size: 50 }] };
    },
    get download_bios() { here = true; return { success: true }; },
  }, async (r) => {
    await r.activateText("Download 1 missing file");
    await r.page.waitForTimeout(500);
    assert.ok(here, "download_bios was asked for");
    assert.equal(await count(r, /new on RomM/), 0);
    assert.equal(await count(r, "Sync again with RomM"), 0);
  });
});

test("newer Switch keys on RomM go through the Switch's own install", { skip: SKIP }, () => {
  let done = false;
  return open({
    get_bios_inventory: { success: true, connected: true, platforms: [{
      slug: "switch", platform_name: "Nintendo Switch", severity: "required", missing_count: 0, changed_count: 0,
      files: [{ name: "Firmware.22.5.0.zip", size: 340e6, present: true }, { name: "prod.keys", size: 14612, present: true }] }] },
    get check_bios_sync() {
      return { success: true, checked: true,
        changes: done ? [] : [{ kind: "changed", name: "prod.keys", old: "", size: 14612, newer: true }] };
    },
    switch_firmware_status: { available: false, installed: 238, installed_version: "22.5.0", keys_installed: true },
    get install_switch_firmware() { done = true; return { success: true, status: "running" }; },
    get_switch_firmware_progress: { active: false, phase: "done", status: "installed", keys: 1 },
  }, async (r, srv) => {
    assert.equal(await count(r, /prod\.keys.*newer on RomM/), 1);
    await r.activateText("Sync again with RomM");
    await r.page.waitForTimeout(1500);
    assert.ok(srv.calls.includes("install_switch_firmware"), `calls: ${srv.calls.join(", ")}`);
    assert.ok(!srv.calls.includes("sync_bios"), "not RetroArch's folder");
    assert.equal(await count(r, "Sync again with RomM"), 0);
  }, "Nintendo Switch");
});

test("a Switch 2 does not get the Switch's firmware", { skip: SKIP }, () =>
  open({
    get_bios_inventory: { success: true, connected: true, platforms: [{
      slug: "switch-2", platform_name: "Nintendo Switch 2", severity: "required", missing_count: 0, changed_count: 0,
      files: [{ name: "a.bin", size: 1000, present: true }] }] },
    check_bios_sync: { success: true, checked: true, changes: [{ kind: "changed", name: "a.bin", old: "", size: 1000 }] },
    sync_bios: { success: true, status: "running" },
  }, async (r, srv) => {
    await r.activateText("Sync again with RomM");
    await r.page.waitForTimeout(1500);
    assert.ok(srv.calls.includes("sync_bios"), `calls: ${srv.calls.join(", ")}`);
    assert.ok(!srv.calls.includes("install_switch_firmware"));
  }, "Nintendo Switch 2"));
