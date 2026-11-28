import test, { before, after, describe } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { distIsBuilt, launchBrowser, openRoute, startServer } from "./support/render-harness.mjs";
import { POPULATED_FIXTURES, RPC_FIXTURES } from "./support/fixtures.mjs";

const playwright = await import("playwright");
const preload = readFileSync(new URL("../electron/preload.cjs", import.meta.url), "utf8");

describe("desktop handheld interaction", { skip: !distIsBuilt() ? "run npm run build first" : false }, () => {
  let browser, server;
  before(async () => {
    browser = await launchBrowser(playwright);
    console.log(`[desktop-interaction] Chromium ${browser.version()}`);
    server = await startServer({ fixtures: POPULATED_FIXTURES });
  });
  after(async () => { await browser?.close(); await server?.close(); });

  // Effective CSS viewports after the shell's height-based zoom, at common
  // desktop/handheld aspect ratios. DPR emulates raster density, not Windows DPI.
  for (const [width, height, dpr] of [[1280, 800, 1], [1280, 800, 1.25], [1280, 800, 1.5], [1422, 800, 2], [1067, 800, 1.5]]) {
    for (const path of ["/romm-sync-setup", "/romm-sync-settings", "/romm-sync-library"]) {
      test(`${path} ${width}x${height} DPR ${dpr}: keyboard and pad targets remain visible`, async () => {
        const r = await openRoute(browser, server.origin, path, { viewport: { width, height }, deviceScaleFactor: dpr });
        try {
          await r.page.mouse.move(0, 0);
          for (let i = 0; i < 6; i++) {
            if (i % 2) await r.page.keyboard.press("ArrowDown");
            else await r.page.evaluate(() => {
              window.__rommGamepad.direction("down");
              window.__rommGamepad.direction(null);
            });
            await r.page.waitForTimeout(350);
            const target = await r.page.evaluate(() => {
              const el = document.activeElement;
              if (!el || el === document.body) return null;
              const box = el.getBoundingClientRect();
              return { width: box.width, height: box.height, left: box.left, top: box.top, right: box.right, bottom: box.bottom,
                viewport: [innerWidth, innerHeight], font: parseFloat(getComputedStyle(el).fontSize) };
            });
            assert.ok(target, "navigation has a focused target");
            assert.ok(target.width > 0 && target.height > 0 && target.font >= 10, JSON.stringify(target));
            assert.ok(target.left >= -1 && target.right <= width + 1 && target.top >= -1 && target.bottom <= height + 1, JSON.stringify(target));
          }
          assert.deepEqual(r.errors, []);
        } finally { await r.close(); }
      });
    }
  }

  test("the real preload cancels hot-unplug and background input without activating or repeating", async () => {
    const r = await openRoute(browser, server.origin, "/romm-sync-settings");
    try {
      await r.page.evaluate(() => {
        window.__padState = { focused: true, pads: [] };
        Object.defineProperty(navigator, "getGamepads", { value: () => window.__padState.pads });
        document.hasFocus = () => window.__padState.focused;
        const button = document.createElement("button");
        button.textContent = "Lifecycle test target";
        button.style.cssText = "position:fixed;top:100px;left:100px;z-index:9999";
        button.onclick = () => { window.__clicks++; };
        document.body.append(button);
        window.__clicks = 0;
        button.focus();
      });
      await r.page.addScriptTag({ content: `(() => { const process = { platform: "linux" }; const require = () => ({ ipcRenderer: { on() {}, sendSync() { return null; } } }); ${preload} })();` });
      const setPad = async (buttons) => {
        await r.page.evaluate((indices) => {
          window.__padState.pads = [{ id: "Xbox", connected: true, mapping: "standard", axes: [0, 0],
            buttons: Array.from({ length: 16 }, (_, i) => ({ pressed: indices.includes(i), value: indices.includes(i) ? 1 : 0 })) }];
        }, buttons);
        await r.page.waitForTimeout(100);
      };
      await setPad([0]);
      await r.page.evaluate(() => {
        window.__padState.pads = [];
        window.dispatchEvent(new Event("gamepaddisconnected"));
      });
      await r.page.waitForTimeout(100);
      assert.equal(await r.page.evaluate(() => window.__clicks), 0);
      await setPad([]);
      await setPad([0]);
      await setPad([]);
      assert.equal(await r.page.evaluate(() => window.__clicks), 1, "a fresh reconnect tap works");
      await r.page.evaluate(() => {
        window.__padState.focused = false;
        window.dispatchEvent(new Event("blur"));
      });
      await setPad([0, 13]);
      await r.page.evaluate(() => {
        window.__padState.focused = true;
        window.dispatchEvent(new Event("focus"));
      });
      await r.page.waitForTimeout(600);
      await setPad([]);
      assert.equal(await r.page.evaluate(() => window.__clicks), 1, "held game-exit input is not a tap");
      assert.equal(await r.page.evaluate(() => document.activeElement.textContent), "Lifecycle test target");
      assert.deepEqual(r.errors, []);
    } finally { await r.close(); }
  });

  test("cancelled hold never opens Regions or launches; a new tap reports the launch error and retains focus", async () => {
    const game = { ...POPULATED_FIXTURES.get_library_games.games[0], region_count: 2 };
    const srv = await startServer({ fixtures: {
      ...POPULATED_FIXTURES,
      get_home_data: { ...POPULATED_FIXTURES.get_home_data, recently_added: [game] },
      get_library_games: { success: true, games: [game] },
      launch_game: { success: false, message: "Fixture emulator unavailable" },
    } });
    const r = await openRoute(browser, srv.origin, "/romm-sync-library");
    try {
      await r.activateText("Platforms");
      await r.page.getByText("Test Platform", { exact: true }).first().evaluate((el) => el.closest(".desk-focusable").focus());
      await r.page.evaluate(() => { window.__rommGamepad.button(1, true); window.__rommGamepad.cancel(); });
      await r.page.waitForTimeout(650);
      assert.equal(await r.page.locator(".desk-modal").count(), 0, "a cancelled platform hold never opens its menu");
      await r.activateText("Test Platform");
      const tileSiblings = srv.calls.filter((c) => c === "get_local_siblings").length;
      await r.page.getByText("Harness Test Game", { exact: true }).first().evaluate((el) => el.closest(".desk-focusable").focus());
      await r.page.evaluate(() => { window.__rommGamepad.button(1, true); window.__rommGamepad.cancel(); });
      await r.page.waitForTimeout(650);
      assert.ok(!srv.calls.includes("launch_game"), "a cancelled game tile hold never launches");
      assert.equal(srv.calls.filter((c) => c === "get_local_siblings").length, tileSiblings, "a cancelled game tile hold never opens its picker");
      await r.activateText("Harness Test Game", { key: "Shift+Enter" });
      await r.page.getByText("Play", { exact: true }).first().evaluate((el) => el.closest(".desk-focusable").focus());
      const playFocus = await r.page.evaluate(() => document.activeElement?.textContent.trim());
      assert.ok(playFocus?.includes("Play"), JSON.stringify(await r.probe()));
      const detailSiblings = srv.calls.filter((c) => c === "get_local_siblings").length;
      await r.page.evaluate(() => window.__rommGamepad.button(1, true));
      await r.page.waitForTimeout(80);
      await r.page.evaluate(() => window.__rommGamepad.cancel());
      await r.page.waitForTimeout(650);
      assert.equal(srv.calls.filter((c) => c === "get_local_siblings").length, detailSiblings, "a cancelled hold never fires later");
      assert.ok(!srv.calls.includes("launch_game"), "cancellation is not a tap");
      await r.pressPad(1);
      assert.equal(srv.calls.filter((c) => c === "launch_game").length, 1);
      await r.page.waitForFunction(() => document.body.innerText.includes("Fixture emulator unavailable"));
      assert.equal(await r.page.evaluate(() => document.activeElement?.textContent.trim()), playFocus);
      await r.page.evaluate(() => window.__rommGamepad.button(1, true));
      await r.page.waitForTimeout(600);
      await r.page.evaluate(() => window.__rommGamepad.button(1, false));
      assert.ok(srv.calls.filter((c) => c === "get_local_siblings").length > detailSiblings, "the hold action was real and still works");
      assert.deepEqual(r.errors, []);
    } finally { await r.close(); await srv.close(); }
  });

  test("setup connection errors retain navigable focus across mouse, keyboard and controller input", async () => {
    const srv = await startServer({ fixtures: {
      ...POPULATED_FIXTURES,
      get_config: { ...RPC_FIXTURES.get_config, configured: false, url: "", username: "" },
      test_connection: { success: false, message: "Fixture connection refused" },
    } });
    const r = await openRoute(browser, srv.origin, "/romm-sync-setup");
    try {
      await r.activateText("Get started");
      await r.page.getByText("Username & password", { exact: true }).click();
      const inputs = r.page.locator("input");
      await inputs.nth(0).fill("https://romm.example");
      await inputs.nth(1).fill("fixture-user");
      await inputs.nth(2).fill("fixture-password");
      await r.activateText("Test connection");
      await r.page.waitForFunction(() => document.body.innerText.includes("Fixture connection refused"));
      await r.page.evaluate(() => {
        window.__rommGamepad.direction("down");
        window.__rommGamepad.direction(null);
      });
      await r.page.waitForTimeout(400);
      assert.ok(await r.page.evaluate(() => document.activeElement !== document.body));
      await r.page.keyboard.press("Escape");
      assert.deepEqual(r.errors, []);
    } finally { await r.close(); await srv.close(); }
  });
});
