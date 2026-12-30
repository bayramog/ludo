// Settings > In-game menu: which buttons open it. Only where the shell has the
// menu.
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

describe("the in-game menu's buttons", { skip: SKIP }, () => {
  let browser;
  before(async () => { browser = await launchBrowser(playwright); });
  after(async () => { await browser?.close(); });

  async function settings({ menu = true, stored = ["l3", "r3"] }, run) {
    const srv = await startServer({ fixtures: { ...POPULATED_FIXTURES } });
    const sent = [];
    let kept = stored;
    const wrapped = { newPage: async (o) => {
      const page = await browser.newPage(o);
      if (menu) await page.addInitScript(() => {
        const off = () => () => {};
        window.__told = [];
        window.__rommDesktop = { ...(window.__rommDesktop || {}), ingame: {
          onCombo: off, onTick: off, show() {}, hide() {}, back() {},
          setButtons: (b) => window.__told.push(b.join()),
          capture: (cb) => { window.__hold = cb; return () => { window.__hold = null; }; },
        } };
      });
      await page.route("**/api/*ingame_combo", (route) => {
        if (route.request().url().endsWith("set_ingame_combo")) {
          const [buttons] = [route.request().postDataJSON()].flatMap((x) => x.args ?? x);
          sent.push(route.request().postData());
          kept = Array.isArray(buttons) ? buttons : kept;
        }
        return route.fulfill({ contentType: "application/json", body: JSON.stringify({ result: kept }) });
      });
      return page;
    } };
    let r;
    try {
      r = await openRoute(wrapped, srv.origin, "/romm-sync-settings", { waitUntil: "load" });
      await r.page.getByRole("switch", { name: /Save a state when you quit/ }).waitFor({ timeout: 15000 });
      await run(r.page, sent);
      assert.deepEqual(r.errors, []);
    } finally { await r?.close(); await srv.close(); }
  }
  const row = (page, text) => page.getByText(text).waitFor({ timeout: 5000 });
  const open = async (page) => {
    await page.getByText("In-game menu", { exact: true }).click();
    await page.getByText("Which buttons open it when held briefly").waitFor();
  };

  test("another choice is kept, told to the shell and shown", () => settings({}, async (page, sent) => {
    await row(page, "Hold L3 + R3 while playing to pause, save or exit.");
    await open(page);
    await page.getByText("Select + Start", { exact: true }).click();
    await row(page, "Hold Select + Start while playing to pause, save or exit.");
    assert.match(sent.join(), /"select","start"/);
    await page.waitForFunction(() => window.__told.at(-1) === "select,start", null, { timeout: 5000 });
    await open(page);
    await page.getByText("Off", { exact: true }).last().click();
    await row(page, "No buttons open it.");
  }));

  test("one's own, held for a second; let go early it isn't", () => settings({}, async (page, sent) => {
    // By keys: with the mouse there is no highlight to come back.
    await page.getByText("In-game menu", { exact: true }).evaluate((el) => el.closest('[tabindex="0"]').focus());
    await page.keyboard.press("ArrowDown"); await page.keyboard.press("ArrowUp"); await page.keyboard.press("Enter");
    await page.getByText("Which buttons open it when held briefly").waitFor();
    await page.waitForFunction(() => /^L3/.test(document.activeElement?.textContent ?? ""));
    await page.keyboard.press("ArrowDown"); await page.keyboard.press("ArrowDown"); await page.keyboard.press("Enter");
    await page.waitForFunction(() => window.__hold);
    assert.equal(await page.locator(".desk-legend-hint", { hasText: "Select" }).count(), 0, "A does nothing here");
    const hold = (...b) => page.evaluate((x) => window.__hold(x), b);
    await hold("r1", "select"); await page.waitForTimeout(300); await hold("r1"); await hold();
    await page.waitForTimeout(1200);
    assert.equal(sent.length, 0);
    await hold("a", "b", "x", "y"); await page.waitForTimeout(1200);
    assert.equal(sent.length, 0, "four are too many");
    await hold(); await hold("r1"); await hold("r1", "select");
    await row(page, "Hold Select + R1 while playing to pause, save or exit.");
    assert.equal(sent.length, 1);
    assert.equal(await page.getByText("Hold two or three buttons together").count(), 1, "until they are let go");
    await hold();
    await page.getByText("Hold two or three buttons together").waitFor({ state: "detached" });
    await page.waitForFunction(() => /^In-game menu/.test(document.activeElement?.textContent ?? ""), null, { timeout: 3000 });
    await page.keyboard.press("Enter");         // on the row it came back to
    await row(page, "Your own: Select + R1");
  }));

  test("B by itself leaves without choosing", () => settings({ stored: [] }, async (page, sent) => {
    await row(page, "No buttons open it.");
    await open(page);
    await page.getByText("Choose your own…").click();
    await page.waitForFunction(() => window.__hold);
    await page.evaluate(() => { window.__hold(["b"]); window.__hold([]); });
    await page.waitForFunction(() => !window.__hold);
    assert.equal(sent.length, 0);
  }));

  test("a button the pad never lets go of doesn't keep the window open", () => settings({}, async (page, sent) => {
    await open(page);
    await page.getByText("Choose your own…").click();
    await page.waitForFunction(() => window.__hold);
    await page.evaluate(() => window.__hold(["l1", "r2"]));
    await row(page, "Hold L1 + R2 while playing to pause, save or exit.");
    await page.evaluate(() => window.__hold(["r2"]));
    await page.waitForFunction(() => !window.__hold, null, { timeout: 3000 });
    assert.equal(sent.length, 1);
  }));

  test("isn't there without a menu", () => settings({ menu: false }, async (page) => {
    assert.equal(await page.getByText("In-game menu", { exact: true }).count(), 0);
  }));
});
