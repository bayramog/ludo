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

test("built Settings defaults tray ON independently of login, toggles persist and failures surface", async t => {
  const server = await startServer();
  const browser = await launchBrowser({ chromium });
  t.after(async () => { await browser.close(); await server.close(); });
  const page = await browser.newPage();
  await page.addInitScript(() => {
    window.__trayCalls = [];
    window.__rommDesktop = {
      trayResidency: true, loginAutostart: true,
      getKeepRunningInTray: async () => localStorage.getItem("test-tray") !== "false",
      setKeepRunningInTray: async enabled => {
        window.__trayCalls.push(enabled);
        if (window.__trayFail) throw new Error("fixture disk denied");
        localStorage.setItem("test-tray", String(enabled));
        return enabled;
      },
      getOpenAtLogin: async () => localStorage.getItem("test-login") === "true",
      setOpenAtLogin: async enabled => {
        localStorage.setItem("test-login", String(enabled));
        return enabled;
      },
    };
  });
  await page.goto(server.origin + "/romm-sync-settings");
  const row = page.getByText("Keep running in tray when window is closed", { exact: true });
  const login = page.getByText("Start at login", { exact: true });
  await row.waitFor();
  await row.click();
  await page.waitForFunction(() => localStorage.getItem("test-tray") === "false");
  assert.deepEqual(await page.evaluate(() => window.__trayCalls), [false], "first toggle starts from ON");
  await login.click();
  await page.waitForFunction(() => localStorage.getItem("test-login") === "true");
  assert.equal(await page.evaluate(() => localStorage.getItem("test-tray")), "false");
  await page.reload();
  await row.click();
  await page.waitForFunction(() => localStorage.getItem("test-tray") === "true");
  assert.equal(await page.evaluate(() => localStorage.getItem("test-login")), "true");
  await page.evaluate(() => { window.__trayFail = true; });
  await row.click();
  await page.getByText("Could not save tray residency setting", { exact: true }).waitFor();
  assert.equal(await page.evaluate(() => localStorage.getItem("test-tray")), "true");

  const unavailable = await browser.newPage();
  await unavailable.addInitScript(() => {
    window.__rommDesktop = { trayResidency: false, loginAutostart: false };
  });
  await unavailable.goto(server.origin + "/romm-sync-settings");
  await unavailable.getByText("Gameplay", { exact: true }).waitFor();
  assert.equal(await unavailable.getByText("Keep running in tray when window is closed", { exact: true }).count(), 0);
  assert.equal(await unavailable.getByText("Start at login", { exact: true }).count(), 0);
});

test("built Settings reports tray read failure rather than allowing an unknown toggle", async t => {
  const server = await startServer();
  const browser = await launchBrowser({ chromium });
  t.after(async () => { await browser.close(); await server.close(); });
  const page = await browser.newPage();
  await page.addInitScript(() => {
    window.__trayCalls = [];
    window.__rommDesktop = {
      trayResidency: true,
      getKeepRunningInTray: async () => { throw new Error("fixture read denied"); },
      setKeepRunningInTray: async enabled => { window.__trayCalls.push(enabled); return enabled; },
    };
  });
  await page.goto(server.origin + "/romm-sync-settings");
  await page.getByText("Could not read tray residency setting", { exact: true }).waitFor();
  await page.getByText("Keep running in tray when window is closed", { exact: true }).click();
  assert.deepEqual(await page.evaluate(() => window.__trayCalls), []);
  assert.equal(await page.getByText("Start at login", { exact: true }).count(), 0);
});
