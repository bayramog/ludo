import assert from "node:assert/strict";
import { test } from "node:test";
import { chromium } from "playwright";
import { launchBrowser, startServer } from "./support/render-harness.mjs";

test("built Settings exposes optional login startup, persists toggles and reports write failure", async t => {
  const server = await startServer();
  const browser = await launchBrowser({ chromium });
  t.after(async () => { await browser.close(); await server.close(); });
  const page = await browser.newPage();
  await page.addInitScript(() => {
    window.__loginCalls = [];
    window.__rommDesktop = {
      loginAutostart: true,
      getOpenAtLogin: async () => localStorage.getItem("test-login") === "true",
      setOpenAtLogin: async enabled => {
        window.__loginCalls.push(enabled);
        if (window.__loginFail) throw new Error("fixture registry denied");
        localStorage.setItem("test-login", String(enabled));
        return enabled;
      },
    };
  });
  await page.goto(server.origin + "/romm-sync-settings");
  const row = page.getByText("Start at login", { exact: true });
  await row.waitFor();
  await row.click();
  await page.waitForFunction(() => localStorage.getItem("test-login") === "true");
  await page.reload();
  await row.waitFor();
  await row.click();
  await page.waitForFunction(() => localStorage.getItem("test-login") === "false");
  await page.evaluate(() => { window.__loginFail = true; });
  await row.click();
  await page.getByText("Could not save login startup setting", { exact: true }).waitFor();
  assert.equal(await page.evaluate(() => localStorage.getItem("test-login")), "false");
  const unavailable = await browser.newPage();
  await unavailable.goto(server.origin + "/romm-sync-settings");
  assert.equal(await unavailable.getByText("Start at login", { exact: true }).count(), 0);
});
