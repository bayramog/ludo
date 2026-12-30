// The Downloads page says what a running download is doing: the step, and which
// attempt it is when the connection dropped.
//
// Needs `npm run build` first, like routes.render.test.mjs.
import test, { describe } from "node:test";
import assert from "node:assert/strict";

import { distIsBuilt, launchBrowser, openRoute, startServer } from "./support/render-harness.mjs";
import { POPULATED_FIXTURES } from "./support/fixtures.mjs";

let playwright = null;
try { playwright = await import("playwright"); } catch { console.warn("[download-steps.render] playwright not installed — skipping"); }
const SKIP = !playwright ? "playwright is not installed"
  : !distIsBuilt() ? "no build — run `npm run build`" : false;

const entry = (over) => ({ percent: 40, exact: 40, downloaded: 4e8, total: 1e9, speed: 0, eta: 0, state: "downloading", message: "", ...over });

describe("Download steps", { skip: SKIP }, () => {
  test("each step is named, translated from its key", async () => {
    // Message texts differ from the locale's, so a pass proves the key was used.
    const fixtures = { ...POPULATED_FIXTURES, get_downloads: {
      901: entry({}),
      902: entry({ message: "raw", message_key: "engine.download.retrying", message_vars: { attempt: 2, attempts: 5 },
        detail: "raw", detail_key: "engine.download.lostRestart" }),
      903: entry({ state: "extracting", message: "raw", message_key: "engine.download.extracting" }),
    } };
    // A collection syncing by itself is a row of its own.
    fixtures.get_service_status = { ...POPULATED_FIXTURES.get_service_status, collections: [{
      name: "Zelda", key: "Zelda", auto_sync: true, sync_state: "syncing", downloaded: 1, total: 4, downloaded_pct: 40,
      step: "raw", step_key: "engine.download.attempt", step_vars: { attempt: 3, attempts: 5 } }] };
    const srv = await startServer({ fixtures });
    const browser = await launchBrowser(playwright);
    let r;
    try {
      // Progress is polled while anything downloads: the network is never idle.
      r = await openRoute(browser, srv.origin, "/romm-sync-downloads", { waitUntil: "load", settleMs: 0 });
      for (const text of ["Downloading…", "Retrying (2/5)…", "connection lost, starting over", "Extracting…", "Attempt 3/5"]) {
        await r.page.getByText(text).first().waitFor({ timeout: 5000 });
      }
      assert.deepEqual(r.errors, []);
      if (process.env.SHOT) await r.page.screenshot({ path: process.env.SHOT });
    } finally { await r?.close(); await browser.close(); await srv.close(); }
  });
});
