// A game started from its own Steam shortcut before it was downloaded (#170,
// ui/app/steamPlay.ts): its page opens, downloads it and then starts it, unless
// the user cancels or walks away.
//
// Needs `npm run build` first, like routes.render.test.mjs.
import test, { after, before, describe } from "node:test";
import assert from "node:assert/strict";

import { distIsBuilt, launchBrowser, openRoute, startServer, PAD } from "./support/render-harness.mjs";
import { POPULATED_FIXTURES } from "./support/fixtures.mjs";

let playwright = null;
try { playwright = await import("playwright"); } catch { console.warn("[steam-download-play.render] playwright not installed — skipping"); }
const SKIP = !playwright ? "playwright is not installed"
  : !distIsBuilt() ? "no build — run `npm run build`" : false;

const NAME = "Harness Test Game";
const WAITING = "Starts when it's downloaded";
const absent = JSON.parse(JSON.stringify(POPULATED_FIXTURES), (k, v) => (k === "is_downloaded" ? false : v));

describe("starting a game from Steam before it is downloaded", { skip: SKIP }, () => {
  let browser;
  before(async () => { browser = await launchBrowser(playwright); });
  after(async () => { await browser?.close(); });

  /** Ludo with a pretend desktop shell and a backend whose download we drive.
   *  `launch`: the rom id Steam started Ludo with. */
  async function ludo({ launch = 0, noFile = false, here = false, connectedAfter = 0, lateCancel = false } = {}, run) {
    const be = { progress: null, here, asked: [], launched: 0, infos: 0 };
    const reply = {
      get_game_launch_info: () => ({ success: true, ready: true, known: true, downloaded: be.here,
        connected: ++be.infos > connectedAfter,
        game: { rom_id: 42, name: NAME, platform: "Test Platform", platform_slug: "test",
          is_downloaded: be.here, has_cover: false } }),
      get_game_detail: () => ({ ...absent.get_game_detail, is_downloaded: be.here,
        ...(noFile ? { no_server_file: true } : {}) }),
      download_game: () => {
        be.progress = { state: "downloading", percent: 0, exact: 0, downloaded: 0, total: 100, speed: 10, eta: 9 };
        return { success: true };
      },
      get_downloads: () => (be.progress ? { 42: be.progress } : {}),
      cancel_download: () => { be.progress = lateCancel ? { state: "done", percent: 100 } : { state: "cancelled" }; return { success: true }; },
      launch_game: () => { be.launched += 1; return { success: true }; },
      get_game_steam_shortcut: () => ({ available: true, installed: false }),
      set_game_steam_shortcut: () => ({ success: true, steam_running: false }),
    };
    const srv = await startServer({ fixtures: absent });
    let r;
    // openRoute makes the page itself: slip the shell and the backend in first.
    const wrapped = { newPage: async (o) => {
      const page = await browser.newPage(o);
      await page.addInitScript((id) => {
        window.__rommDesktop = { ...(window.__rommDesktop || {}),
          launchSpec: () => ({ exe: "/ludo", startDir: "/", args: "" }),
          takeLaunch: () => (id ? { romId: id, closeAfter: false } : null),
          onLaunch: (cb) => { window.__steamStart = cb; return () => { }; } };
      }, launch);
      await page.route("**/api/*", (route) => {
        const rpc = new URL(route.request().url()).pathname.split("/").pop();
        if (!reply[rpc]) return route.fallback();
        be.asked.push(rpc);
        return route.fulfill({ contentType: "application/json", body: JSON.stringify({ result: reply[rpc]() }) });
      });
      return page;
    } };
    try {
      r = await openRoute(wrapped, srv.origin, "/romm-sync-library", { waitUntil: "load" });
      const text = async () => (await r.probe()).text;
      // What a press leads to can take a slow machine a while.
      const until = async (what, get) => {
        for (const end = Date.now() + 15000; ; await r.page.waitForTimeout(100)) {
          if (await get()) return;
          if (Date.now() > end) assert.fail(`never: ${what}\n${(await text()).slice(0, 600)}`);
        }
      };
      const spoken = () => r.page.evaluate(() => [...document.querySelectorAll('span[role="status"]')]
        .map((e) => e.textContent).join("|"));
      const button = (label) => r.page.locator(".desk-focusable", { hasText: label }).last();
      const finish = () => { be.here = true; be.progress = { state: "done", percent: 100 }; };
      await run({ r, be, text, until, spoken, button, finish });
      assert.deepEqual(r.errors, []);
    } finally { await r?.close(); await srv.close(); }
  }
  const downloading = (be) => be.progress?.state === "downloading";

  test("downloads on the game's page, says so, then starts it", () => ludo({ launch: 42 }, async (t) => {
    await t.until("the download starts", () => downloading(t.be));
    await t.until("the page says what happens next", async () => (await t.text()).includes(WAITING));
    await t.until("and speaks it", async () => (await t.spoken()).includes(WAITING));
    t.be.progress = { ...t.be.progress, percent: 60, exact: 60 };
    await t.until("progress is spoken in quarters", async () => (await t.spoken()).includes("50% downloaded"));
    assert.equal(t.be.launched, 0);
    t.finish();
    await t.until("the game starts", () => t.be.launched === 1);
    await t.until("the page is back to Play", async () => !(await t.text()).includes(WAITING));
    await t.r.page.waitForTimeout(800);
    assert.equal(t.be.launched, 1, "once");
    assert.equal(t.be.asked.filter((a) => a === "download_game").length, 1, "downloaded once");
  }));

  test("the button isn't renamed by every percent, and a plain download is spoken too", () => ludo({}, async (t) => {
    await t.r.activateText("Platforms");
    await t.r.activateText("Test Platform");
    await t.r.activateText(NAME, { key: "Shift+Enter" });
    await t.button("Download").focus();
    await t.r.page.keyboard.press("Enter");
    await t.until("the download starts", () => downloading(t.be));
    await t.until("it is spoken", async () => (await t.spoken()).includes("Downloading"));
    for (const pct of [30, 41]) {
      t.be.progress = { ...t.be.progress, percent: pct, exact: pct };
      await t.until(`the button shows ${pct}%`, async () => (await t.button(`${pct}%`).count()) > 0);
      assert.equal(await t.button("Downloading").getAttribute("aria-label"), "Downloading…");
      assert.match(await t.spoken(), /25% downloaded/);
    }
    t.be.progress = { ...t.be.progress, state: "extracting", percent: 60, exact: 60 };
    await t.until("unpacking is spoken as such", async () => /^Extracting…$/.test((await t.spoken()).replaceAll("|", "")));
    t.finish();
  }));

  test("a downloaded game starts straight away", () => ludo({ launch: 42, here: true }, async (t) => {
    await t.until("the game starts", () => t.be.launched === 1);
    assert.ok(!t.be.asked.includes("download_game"));
  }));

  test("waits for RomM when Steam has only just started Ludo", () => ludo({ launch: 42, connectedAfter: 3 }, async (t) => {
    await t.until("the download starts", () => downloading(t.be));
    assert.ok(t.be.infos > 3, "not before the server answered");
  }));

  for (const lateCancel of [false, true]) test(lateCancel ? "cancelling just as it finishes still cancels the start"
    : "cancelling the download cancels the start", () => ludo({ launch: 42, lateCancel }, async (t) => {
    await t.until("the download runs", async () => downloading(t.be) && (await t.text()).includes(WAITING));
    // The ✕ is the only icon-only button beside Download; press it twice.
    await t.r.page.evaluate(() => {
      const row = [...document.querySelectorAll(".desk-focusable")].filter((e) => /Downloading/.test(e.innerText)).pop();
      row.focus();
    });
    await t.r.page.keyboard.press("ArrowRight");
    await t.r.page.keyboard.press("Enter");
    await t.r.page.waitForTimeout(200);
    await t.r.page.keyboard.press("Enter");
    await t.until("the backend is told", () => t.be.asked.includes("cancel_download"));
    await t.until("the page drops the start", async () => !(await t.text()).includes(WAITING));
    await t.r.page.waitForTimeout(800);
    assert.equal(t.be.launched, 0);
  }));

  test("leaving the page keeps the download but not the start", () => ludo({ launch: 42 }, async (t) => {
    await t.until("the download runs", async () => downloading(t.be) && (await t.text()).includes(WAITING));
    await t.r.pressPad(PAD.CANCEL);
    await t.until("the page is gone", async () => !(await t.text()).includes(WAITING));
    await t.r.page.waitForTimeout(300);
    t.finish();
    await t.r.page.waitForTimeout(2000);
    assert.ok(!t.be.asked.includes("cancel_download"));
    assert.equal(t.be.launched, 0);
  }));

  test("joins a download already running on the open page", () => ludo({}, async (t) => {
    await t.r.activateText("Platforms");
    await t.r.activateText("Test Platform");
    await t.r.activateText(NAME, { key: "Shift+Enter" });
    await t.button("Download").focus();
    await t.r.page.keyboard.press("Enter");
    await t.until("the download starts", () => downloading(t.be));
    assert.ok(!(await t.text()).includes(WAITING), "a plain download starts nothing");
    await t.r.page.evaluate(() => window.__steamStart(42));
    await t.until("the start is noted", async () => (await t.text()).includes(WAITING));
    t.finish();
    await t.until("the game starts", () => t.be.launched === 1);
    assert.equal(t.be.asked.filter((a) => a === "download_game").length, 1);
  }));

  for (const noFile of [false, true]) {
    test(noFile ? "no Add to Steam for a game RomM has no file for" : "Add to Steam before downloading", () => ludo({ noFile }, async (t) => {
      await t.r.activateText("Platforms");
      await t.r.activateText("Test Platform");
      await t.r.activateText(NAME, { key: "Shift+Enter" });
      const steam = t.button("Add to Steam");
      if (noFile) { assert.equal(await steam.count(), 0); return; }
      await steam.focus();
      await t.r.page.keyboard.press("Enter");
      await t.until("it is added", () => t.be.asked.includes("set_game_steam_shortcut"));
      await t.until("and shown", async () => (await t.button("In Steam").count()) > 0);
    }));
  }
});
