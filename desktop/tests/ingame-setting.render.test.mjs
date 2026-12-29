// Settings > In-game menu: whether Select + Start opens it. Only where the
// shell has the menu.
//
// Needs `npm run build` first, like routes.render.test.mjs.
import test, { after, before, describe } from "node:test";
import assert from "node:assert/strict";

import { distIsBuilt, launchBrowser, openRoute, startServer } from "./support/render-harness.mjs";
import { POPULATED_FIXTURES } from "./support/fixtures.mjs";

let playwright = null;
try { playwright = await import("playwright"); } catch { console.warn("[ingame-setting.render] playwright not installed — skipping"); }
const SKIP = !playwright ? "playwright is not installed"
  : !distIsBuilt() ? "no build — run `npm run build`" : false;

describe("the in-game menu's switch", { skip: SKIP }, () => {
  let browser;
  before(async () => { browser = await launchBrowser(playwright); });
  after(async () => { await browser?.close(); });

  async function settings(menu, run) {
    const srv = await startServer({ fixtures: { ...POPULATED_FIXTURES } });
    const sent = [];
    const wrapped = { newPage: async (o) => {
      const page = await browser.newPage(o);
      if (menu) await page.addInitScript(() => {
        const off = () => () => {};
        window.__rommDesktop = { ...(window.__rommDesktop || {}), ingame: { onCombo: off, onTick: off, show() {}, hide() {}, back() {} } };
      });
      await page.route("**/api/*ingame_combo", (route) => {
        const set = route.request().url().endsWith("set_ingame_combo");
        if (set) sent.push(route.request().postData());
        return route.fulfill({ contentType: "application/json", body: JSON.stringify({ result: !set }) });
      });
      return page;
    } };
    let r;
    try {
      r = await openRoute(wrapped, srv.origin, "/romm-sync-settings", { waitUntil: "load" });
      await r.page.getByRole("switch", { name: /Save a state when you quit/ }).waitFor({ timeout: 15000 });
      await run(r.page.getByRole("switch", { name: /In-game menu/ }), sent, r.page);
      assert.deepEqual(r.errors, []);
    } finally { await r?.close(); await srv.close(); }
  }

  test("is on at first and can be turned off", () => settings(true, async (row, sent, page) => {
    assert.equal(await row.getAttribute("aria-checked"), "true");
    await row.click();
    for (const end = Date.now() + 5000; (await row.getAttribute("aria-checked")) !== "false";) {
      assert.ok(Date.now() < end, "never turned off");
      await page.waitForTimeout(50);
    }
    assert.equal(sent.length, 1);
    assert.match(sent[0], /false/);
  }));

  test("isn't there without a menu", () => settings(false, async (row) => {
    assert.equal(await row.count(), 0);
  }));
});
