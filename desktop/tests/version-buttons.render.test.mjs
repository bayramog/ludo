// A game with several versions: its buttons follow the versions on disk, so
// that list has to hear about every delete and download.
//
// Needs `npm run build` first, like routes.render.test.mjs.
import test, { after, before, describe } from "node:test";
import assert from "node:assert/strict";

import { distIsBuilt, launchBrowser, openRoute, startServer } from "./support/render-harness.mjs";
import { POPULATED_FIXTURES } from "./support/fixtures.mjs";

let playwright = null;
try { playwright = await import("playwright"); } catch { console.warn("[version-buttons.render] playwright not installed — skipping"); }
const SKIP = !playwright ? "playwright is not installed"
  : !distIsBuilt() ? "no build — run `npm run build`" : false;

const NAME = "Harness Test Game";

describe("the buttons of a game with several versions", { skip: SKIP }, () => {
  let browser;
  before(async () => { browser = await launchBrowser(playwright); });
  after(async () => { await browser?.close(); });

  async function gamePage(here, run, others = ["Game (Japan)"]) {
    const be = { here, progress: null, asked: [] };
    const reply = {
      get_game_detail: () => ({ ...POPULATED_FIXTURES.get_game_detail, is_downloaded: be.here }),
      get_local_siblings: () => ({ success: true, downloaded_ids: be.here ? [42] : [], no_file_ids: [], last: 0 }),
      delete_game: () => { be.here = false; return { success: true }; },
      download_game: () => { be.here = true; be.progress = { state: "done", percent: 100 }; return { success: true }; },
      get_downloads: () => (be.progress ? { 42: be.progress } : {}),
    };
    // Every copy of the game in the fixtures, now with a second version.
    const fixtures = JSON.parse(JSON.stringify(POPULATED_FIXTURES), (k, v) => (v?.rom_id === 42 && v.name === NAME
      ? { ...v, is_downloaded: here, region_count: 1 + others.length, file_name: "Game (Europe) (Rev 1).zip",
        sibling_roms: others.map((f, i) => ({ rom_id: 43 + i, name: NAME, fs_name_no_ext: f, fs_extension: "zip" })) } : v));
    const srv = await startServer({ fixtures });
    let r;
    try {
      r = await openRoute(browser, srv.origin, "/romm-sync-library");
      await r.page.route("**/api/*", (route) => {
        const rpc = new URL(route.request().url()).pathname.split("/").pop();
        if (!reply[rpc]) return route.fallback();
        be.asked.push(rpc);
        return route.fulfill({ contentType: "application/json", body: JSON.stringify({ result: reply[rpc]() }) });
      });
      await r.activateText("Platforms");
      await r.activateText("Test Platform");
      await r.activateText(NAME, { key: "Shift+Enter" });
      const until = async (what, get) => {
        for (const end = Date.now() + 15000; ; await r.page.waitForTimeout(100)) {
          if (await get()) return;
          if (Date.now() > end) assert.fail(`never: ${what}\n${(await r.probe()).text.slice(0, 800)}`);
        }
      };
      // The page's big button, once the menu is closed.
      const cta = (label) => r.page.locator(".desk-focusable", { hasText: new RegExp(`^\\s*${label}\\s*$`) }).count();
      const menu = async (label) => {
        await r.pressPad(4);  // Y
        await r.page.waitForTimeout(500);
        const row = r.page.locator(".desk-focusable", { hasText: label }).last();
        await row.focus();
        await r.page.keyboard.press("Enter");
      };
      await run({ r, be, until, cta, menu });
      assert.deepEqual(r.errors, []);
    } finally { await r?.close(); await srv.close(); }
  }

  test("deleting the game turns Play back into Download", () => gamePage(true, async (t) => {
    await t.until("Play", async () => t.be.asked.includes("get_local_siblings") && await t.cta("Play"));
    await t.menu("Delete");
    await t.r.page.keyboard.press("Enter");  // the row asks once more
    await t.until("the backend is told", () => t.be.asked.includes("delete_game"));
    await t.until("Download, not Play", async () => await t.cta("Download") && !(await t.cta("Play")));
  }));

  test("downloading from the menu turns Download into Play", () => gamePage(false, async (t) => {
    await t.until("Download", async () => t.be.asked.includes("get_local_siblings") && await t.cta("Download"));
    await t.menu("Download");
    await t.until("the download starts", () => t.be.asked.includes("download_game"));
    await t.until("Play, not Download", async () => await t.cta("Play") && !(await t.cta("Download")));
  }));

  for (const [what, others, atRest] of [
    ["only the region while no other version has it", ["Game (Japan)"], false],
    ["the rest too when another version has the same region", ["Game (Europe)", "Game (Japan)"], true],
  ]) test(`the version button shows ${what}`, () => gamePage(true, async (t) => {
    const pill = t.r.page.locator('[role="combobox"]').last();
    const says = async () => /Rev 1/.test(await pill.locator("> div").first().innerText());
    await t.until("the button is there", async () => await pill.count());
    assert.equal(await says(), atRest, "at rest");
    await pill.focus();
    await t.until("everything once focused", says);
  }, others));
});
