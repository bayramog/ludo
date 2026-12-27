// Settings ▸ Emulators ▸ Emulator settings: the language of all emulators, and
// a page for each emulator and core, which its gear on the Emulators and Cores
// pages opens too. While a choice is applied there is a loader, then what came
// of it. Coming back lands where one left from.
//
// Needs `npm run build` first, like routes.render.test.mjs.
import test, { describe } from "node:test";
import assert from "node:assert/strict";

import { distIsBuilt, launchBrowser, openRoute, startServer, PAD } from "./support/render-harness.mjs";
import { POPULATED_FIXTURES } from "./support/fixtures.mjs";

let playwright = null;
try { playwright = await import("playwright"); } catch { console.warn("[emulator-settings.render] playwright not installed — skipping"); }
const SKIP = !playwright ? "playwright is not installed"
  : !distIsBuilt() ? "no build — run `npm run build`" : false;

const SAID = POPULATED_FIXTURES.get_emulator_languages;

describe("Emulator settings", { skip: SKIP }, () => {
  // `answer` is what the backend says to a change, once `reply` is called.
  async function onPage(path, answer, run) {
    const srv = await startServer({ fixtures: POPULATED_FIXTURES });
    const browser = await launchBrowser(playwright);
    let r;
    try {
      r = await openRoute(browser, srv.origin, path);
      const asked = [];
      let reply;
      const replied = new Promise((resolve) => { reply = resolve; });
      await r.page.route(/\/api\/set_emulator_(language|region)$/, async (route) => {
        asked.push([route.request().url().split("_").pop(), ...route.request().postDataJSON().args]);
        await replied;
        return route.fulfill({ contentType: "application/json", body: JSON.stringify({ result: answer }) });
      });
      await run(r, asked, reply);
      assert.deepEqual(r.errors, []);
    } finally { await r?.close(); await browser.close(); await srv.close(); }
  }
  const focusRow = (r, text) => r.page.evaluate((start) =>
    [...document.querySelectorAll(".desk-focusable[tabindex='0']")]
      .findLast((e) => e.innerText.startsWith(start)).focus(), text);
  const open = async (r, row) => { await focusRow(r, row); await r.pressPad(PAD.OK, { settleMs: 700 }); };
  const pick = async (r, label) => {
    await r.page.evaluate((text) => [...document.querySelectorAll(".desk-focusable[tabindex='0']")]
      .findLast((e) => e.innerText.endsWith(text)).focus(), label);
    // Not until the page is quiet: the answer is held back by the test.
    await r.pressPad(PAD.OK, { settleMs: 0 });
    await r.page.waitForTimeout(400);
  };
  const back = (r) => r.pressPad(PAD.CANCEL, { settleMs: 1200 });
  const focused = (r) => r.page.evaluate(() => {
    const el = document.activeElement;
    return (el?.innerText?.trim() || el?.getAttribute("aria-label") || "").split("\n")[0];
  });
  const text = async (r) => (await r.probe()).text;

  test("the language of all: a loader, then what came of each", () => onPage("/romm-sync-emulator-settings", {
    ...SAID, choice: "sv", results: [
      { key: "cemu", name: "Cemu", status: "unsupported" },
      { key: "core_snes9x", name: "Snes9x", status: "changed" },
      { key: "rpcs3", name: "RPCS3", status: "running" }],
  }, async (r, asked, reply) => {
    await open(r, "Global settings");
    assert.match(await text(r), /🇫🇷\s*System \(French\)/);
    assert.equal(await focused(r), "Language");
    await r.pressPad(PAD.OK, { settleMs: 500 });
    assert.match(await text(r), /🇩🇪\s*German/);
    await pick(r, "Swedish");
    assert.deepEqual(asked, [["language", "default", "sv"]]);
    assert.match(await text(r), /Changing the setting…/);
    reply();
    await r.page.waitForTimeout(500);
    const now = await text(r);
    assert.doesNotMatch(now, /Changing the setting…/);
    for (const line of [/🇸🇪\s*Swedish/, /Changed: Snes9x/, /Doesn't have this language: Cemu/, /Open, so changed .*: RPCS3/]) assert.match(now, line);
    assert.equal(await focused(r), "Language");
  }));

  test("the list: each opens its page, those with nothing to set are greyed out", () => onPage("/romm-sync-emulator-settings", {
    ...SAID, emulators: SAID.emulators.map((e) => e.key === "core_snes9x" ? { ...e, region_choice: "jp", region: "jp" } : e),
    results: [{ key: "core_snes9x", name: "Snes9x", status: "changed" }],
  }, async (r, asked, reply) => {
    assert.ok(!(await text(r)).includes("Ryujinx"), "one that runs none of the games");
    for (const name of ["xemu", "mGBA"]) {
      const row = r.page.locator("[aria-disabled=true]", { hasText: name });
      assert.match(await row.innerText(), /No setting available/);
      await open(r, name);
      assert.match(await text(r), /Global settings/, `${name} opened something`);
    }
    await open(r, "Snes9x");
    assert.match(await text(r), /Follows the global setting[\s\S]*Goes with the language[\s\S]*Europe/);
    await open(r, "Region");
    assert.match(await text(r), /Goes with the language: Europe/);
    await pick(r, "Japan");
    assert.deepEqual(asked, [["region", "core_snes9x", "jp"]]);
    reply();
    await r.page.waitForTimeout(500);
    assert.match(await text(r), /Chosen for this emulator[\s\S]*Japan[\s\S]*Changed: Snes9x/);
    await back(r);
    assert.equal(await focused(r), "Snes9x");
  }));

  test("no region: not shown", () => onPage("/romm-sync-emulator-settings", {}, async (r) => {
    await open(r, "Cemu");
    assert.doesNotMatch(await text(r), /Region/);
    await open(r, "Language");
    const now = await text(r);
    assert.match(now, /Global setting: System \(French\)/);
    assert.ok(!now.includes("Swedish"), "a language Cemu doesn't have");
  }));

  test("what it is in now is said when that isn't what was asked", async () => {
    const one = SAID.emulators.find((e) => e.key === "cemu");
    const srv = await startServer({ fixtures: { ...POPULATED_FIXTURES,
      get_emulator_languages: { ...SAID, choice: "sv", emulators: [one] } } });
    const browser = await launchBrowser(playwright);
    const r = await openRoute(browser, srv.origin, "/romm-sync-emulator-settings");
    try {
      await open(r, "Cemu");
      assert.match(await text(r), /now French[\s\S]*Swedish/);
    } finally { await r.close(); await browser.close(); await srv.close(); }
  });

  test("settings that can't be read are said to be", async () => {
    const srv = await startServer({ fixtures: { ...POPULATED_FIXTURES, get_emulator_languages: { success: false } } });
    const browser = await launchBrowser(playwright);
    const r = await openRoute(browser, srv.origin, "/romm-sync-emulator-settings-global");
    try { assert.match(await text(r), /could not be read/); }
    finally { await r.close(); await browser.close(); await srv.close(); }
  });

  test("a choice for no emulator yet is saved, and said to be", () => onPage("/romm-sync-emulator-settings-global", {
    ...SAID, choice: "de", results: [],
  }, async (r, asked, reply) => {
    await open(r, "Language");
    await pick(r, "German");
    reply();
    await r.page.waitForTimeout(500);
    const now = await text(r);
    assert.match(now, /Choice saved/);
    assert.doesNotMatch(now, /Nothing to change/);
  }));

  test("A twice: the picker keeps the pad", () => onPage("/romm-sync-library", {}, async (r) => {
    await r.pressPad(PAD.START, { settleMs: 500 });
    await r.activateText("Emulator Cores", { settleMs: 1000 });
    await focusRow(r, "Test Platform");
    await r.page.keyboard.press("ArrowRight");
    await r.page.waitForTimeout(300);
    await r.pressPad(PAD.OK, { settleMs: 0 });
    await r.page.waitForTimeout(100);
    await r.page.keyboard.press("Enter");
    await r.page.waitForTimeout(900);
    assert.match(await text(r), /Global setting: System/);
    assert.ok(await r.page.evaluate(() => !!document.activeElement.closest(".desk-modal")), await focused(r));
  }));

  test("a failure is said on the page", () => onPage("/romm-sync-emulator-settings", {
    success: false, message: "disk full",
  }, async (r, asked, reply) => {
    await open(r, "Eden");
    await open(r, "Language");
    await pick(r, "English");
    reply();
    await r.page.waitForTimeout(500);
    assert.deepEqual(asked, [["language", "eden", "en"]]);
    const said = await r.page.getByRole("status").allInnerTexts();
    assert.ok(said.some((line) => line.trim() === "Could not change the setting"), said.join(" | "));
  }));

  // Through the library, as the app does: its pages are views on a stack.
  for (const [menu, rows, row, name] of [
    ["Settings", ["Emulators"], "Cemu", "Cemu"],
    ["Emulator Cores", [], "Test Platform", "Snes9x"],
  ]) {
    test(`${menu}: the gear, reached with the pad, and back to it`, () => onPage("/romm-sync-library", {}, async (r) => {
      await r.pressPad(PAD.START, { settleMs: 500 });
      await r.activateText(menu, { settleMs: 1000 });
      for (const one of rows) await open(r, one);
      await focusRow(r, row);
      await r.page.keyboard.press("ArrowRight");
      await r.page.waitForTimeout(300);
      assert.equal(await focused(r), `Settings of ${name}`);
      await r.pressPad(PAD.OK, { settleMs: 1000 });
      assert.match(await text(r), new RegExp(`${name}[\\s\\S]*Language[\\s\\S]*Follows the global setting`));
      assert.equal(await focused(r), "Language");
      await back(r);
      assert.equal(await focused(r), `Settings of ${name}`);
    }));
  }

  // The gears come after the page: a pad already on a row stays there.
  for (const [path, row] of [["/romm-sync-emulators", "Cemu"], ["/romm-sync-cores", "Test Platform"]]) {
    test(`${path}: a late answer does not move the pad`, async () => {
      const srv = await startServer({ fixtures: POPULATED_FIXTURES });
      const browser = await launchBrowser(playwright);
      let r;
      try {
        let answer;
        const late = new Promise((resolve) => { answer = resolve; });
        // Before the page opens: its first question has to wait too.
        const newPage = browser.newPage.bind(browser);
        browser.newPage = async (...args) => {
          const page = await newPage(...args);
          await page.route("**/api/get_emulator_languages", async (route) => {
            await late;
            return route.fulfill({ contentType: "application/json", body: JSON.stringify({ result: SAID }) });
          });
          return page;
        };
        r = await openRoute(browser, srv.origin, path, { settleMs: 0, waitUntil: "load" });
        await r.page.locator(".desk-focusable[tabindex='0']", { hasText: row }).last().waitFor();
        await focusRow(r, row);
        assert.equal(await r.page.getByLabel(/^Settings of/).count(), 0);
        answer();
        await r.page.getByLabel(/^Settings of/).first().waitFor();
        assert.equal(await focused(r), row);
      } finally { await r?.close(); await browser.close(); await srv.close(); }
    });
  }
});
