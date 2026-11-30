// Drive the shipped executable; Node/Playwright are test tools, not runtime inputs.
import assert from "node:assert/strict";
import { once } from "node:events";
import path from "node:path";
import { _electron as electron } from "playwright";

assert.equal(process.platform, "win32", "Run the shipped executable check on Windows");
const application = await electron.launch({
  executablePath: process.argv[2],
  args: [`--user-data-dir=${path.join(process.env.APPDATA, "ludo-desktop")}`],
  env: { ...process.env, ROMM_FULLSCREEN: "0" },
  timeout: 60000,
});
let closed = false;
application.on("close", () => { closed = true; });
try {
  const page = await application.firstWindow();
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.waitForFunction(() =>
    document.querySelector("#root")?.childElementCount > 0 &&
    document.body.innerText.trim().length > 20);
  assert.equal(new URL(page.url()).protocol, "ludo:");
  assert.equal(new URL(page.url()).hostname, "app");
  assert.equal(await page.evaluate(() => window.__rommDesktop.selfUpdate), false);
  const storageKey = "ludo-packaging-retention";
  if (process.argv[3] === "seed") {
    await page.evaluate(key => localStorage.setItem(key, "retained UI state fixture"), storageKey);
  } else {
    assert.equal(await page.evaluate(key => localStorage.getItem(key), storageKey),
      "retained UI state fixture", "relocation/install/uninstall must preserve the real UI origin's storage");
  }
  const profiles = await page.evaluate(async () => {
    const response = await fetch("/api/get_profiles", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: '{"args":[]}',
    });
    return { ok: response.ok, status: response.status, body: await response.text() };
  });
  const diagnostic = `get_profiles returned HTTP ${profiles.status}: ${profiles.body}`;
  assert.ok(profiles.ok, diagnostic);
  const reply = JSON.parse(profiles.body);
  assert.ok(!Object.hasOwn(reply, "error"), diagnostic);
  assert.equal(reply.result?.current, "default", diagnostic);
  assert.deepEqual(errors, []);
  const exited = once(application, "close", { signal: AbortSignal.timeout(20000) });
  await page.evaluate(() => window.__rommDesktop.quit());
  await exited;
  console.log("Shipped Windows Electron executable, built UI, backend RPC and Exit: OK");
} finally {
  if (!closed) await application.close();
}
