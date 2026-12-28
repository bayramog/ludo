// The in-game menu's page and the save-conflict prompt, on a real build.
import test from "node:test";
import assert from "node:assert/strict";

import { distIsBuilt, launchBrowser, startServer } from "./support/render-harness.mjs";

let playwright = null;
try {
  playwright = await import("playwright");
} catch {
  console.warn("[ingame-conflict.render] playwright not installed — skipping");
}
const SKIP = !playwright ? "playwright is not installed"
  : !distIsBuilt() ? "no build — run `npm run build`" : false;

async function withPage(fixtures, init, run) {
  const srv = await startServer({ fixtures });
  const browser = await launchBrowser(playwright);
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.addInitScript(init);
    await page.goto(`${srv.origin}/romm-sync-library`, { waitUntil: "networkidle" });
    await run(page, srv);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
    await srv.close();
  }
}
const focused = (page) => page.evaluate(() => document.activeElement?.innerText?.trim());
const conflict = (untracked) => ({
  get_save_conflicts: [{
    id: "1:a.srm", prompt: true, untracked, rom_id: 1, game: "Star Wars", file_name: "a.srm",
    local: { updated_at: "2026-07-21T10:26:21Z" },
    server: { updated_at: "2026-09-14T19:12:00Z", device: "steamdeck" },
  }],
});

for (const untracked of [true, false]) {
  test(`the prompt ${untracked ? "admits it can't tell" : "says both changed"}, and starts on the newer save`, { skip: SKIP }, async () => {
    await withPage(conflict(untracked), () => {}, async (page) => {
      await page.getByText("Save conflict").first().waitFor({ timeout: 20000 });
      await page.waitForTimeout(1500);
      const text = await page.evaluate(() => document.body.innerText);
      assert.equal(text.includes("These saves differ"), untracked);
      assert.equal(text.includes("Changed here and on steamdeck"), !untracked);
      assert.match(text, /Jul 21, 2026 · \d+ d ago/);
      assert.equal(await focused(page), "Use steamdeck's");
    });
  });
}

test("the in-game menu pauses once in front, and un-pauses before it goes", { skip: SKIP }, async () => {
  const ok = { success: true };
  await withPage({
    ingame_open: { ...ok, rom_id: 1, name: "Home Alone", platform: "SNES", picture: null, last_saved: null, can_save: true, port: 55355, discs: [], disc: 0 },
    ingame_states: { ...ok, states: [] }, ingame_running: { running: true },
    ingame_pause: ok, ingame_resume: ok,
  }, () => {
    window.__log = [];
    let combo;
    window.__combo = () => combo();
    const ingame = {
      onCombo: (cb) => { combo = cb; return () => {}; }, onTick: () => () => {},
      show: () => { window.__log.push("show"); window.dispatchEvent(new Event("focus")); },
      hide: () => window.__log.push("hide"), back: () => window.__log.push("back"),
    };
    window.__rommDesktop = { ingame };
    const real = window.fetch;
    window.fetch = (u, ...a) => {
      const m = /api\/ingame_(pause|resume)/.exec(String(u?.url ?? u));
      if (m) window.__log.push(m[1]);
      return real(u, ...a);
    };
  }, async (page) => {
    await page.evaluate(() => window.__combo());
    await page.locator('[data-ig="continue"]').waitFor({ timeout: 5000 });
    await page.waitForTimeout(900);
    assert.equal(await page.evaluate(() => document.activeElement?.dataset?.ig), "continue");
    await page.locator('[data-ig="continue"]').click();
    await page.waitForTimeout(900);
    assert.deepEqual(await page.evaluate(() => window.__log), ["show", "pause", "resume", "hide", "resume"]);
    assert.equal(await page.locator('[data-ig="continue"]').count(), 0);
  });
});

test("an emulator without states gets Continue and Exit, and Exit asks first", { skip: SKIP }, async () => {
  const ok = { success: true };
  await withPage({
    ingame_open: { ...ok, rom_id: 1, name: "Terraria", platform: "Wii U", picture: null, last_saved: null, can_save: false, port: null, discs: [], disc: 0 },
    ingame_states: { ...ok, states: [] }, ingame_running: { running: true },
    ingame_pause: ok, ingame_resume: ok, ingame_exit: ok,
  }, () => {
    let combo;
    window.__combo = () => combo();
    window.__exit = [];
    window.__rommDesktop = { ingame: {
      onCombo: (cb) => { combo = cb; return () => {}; }, onTick: () => () => {},
      show: () => window.dispatchEvent(new Event("focus")), hide() {}, back: () => window.__exit.push("back"),
    } };
    const real = window.fetch;
    window.fetch = (u, o) => {
      if (/api\/ingame_exit/.test(String(u?.url ?? u))) window.__exit.push(o?.body);
      return real(u, o);
    };
  }, async (page) => {
    await page.evaluate(() => window.__combo());
    await page.locator('[data-ig="continue"]').waitFor({ timeout: 5000 });
    await page.waitForTimeout(900);
    assert.deepEqual(await page.locator("[data-ig]").evaluateAll((b) => b.map((x) => x.dataset.ig)), ["continue", "exit"]);
    await page.locator('[data-ig="exit"]').click();
    await page.waitForTimeout(500);
    assert.deepEqual(await page.evaluate(() => window.__exit), []);
    assert.match(await focused(page), /^Exit game/);
    // Right above the button it belongs to.
    const [ask, exit] = await Promise.all([".ig-choice", '[data-ig="exit"]'].map((q) => page.locator(q).boundingBox()));
    assert.ok(Math.abs(ask.x + ask.width - exit.x - exit.width) < 2 && ask.y + ask.height <= exit.y);
    await page.locator(".ig-choice").click();
    await page.waitForTimeout(900);
    const [sent, back] = await page.evaluate(() => window.__exit);
    assert.match(String(sent), /false/);
    assert.equal(back, "back");
  });
});
