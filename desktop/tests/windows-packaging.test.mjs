import assert from "node:assert/strict";
import { once } from "node:events";
import path from "node:path";
import { test } from "node:test";
import { bootShell } from "./support/backend-shell.mjs";

for (const resources of [
  String.raw`C:\Programs\Ludo\resources`,
  String.raw`D:\Taşınan 東京\Ludo\resources`,
  String.raw`\\server\shared games\東京\Ludo\resources`,
  String.raw`\\?\C:` + "\\" + "long directory\\".repeat(22) + "Ludo\\resources",
]) {
  test(`packaged launch ignores external Python after relocation: ${resources}`, async () => {
    const expected = path.win32.join(resources, "python", "python.exe");
    let launched;
    const { events } = bootShell({
      packaged: true, resources, desktop: String.raw`C:\unused`, paths: path.win32,
      env: { ROMM_PYTHON: "wrong-python.exe", PyThOnPaTh: "wrong-modules", LUDO_PROFILE: "family" },
      existsSync: p => p === expected,
      spawn(...args) { launched = args; throw new Error("stopped at OS boundary"); },
    });
    await once(events, "dialog");
    assert.equal(launched[0], expected);
    assert.deepEqual(Array.from(launched[1]), ["-B", path.win32.join(resources, "app-src", "desktop", "backend", "server.py")]);
    assert.equal(launched[2].env.PyThOnPaTh, undefined);
    assert.equal(launched[2].env.LUDO_PROFILE, "family");
  });
}

test("an incomplete Windows package fails explicitly instead of using system Python", async () => {
  let launched = false;
  const { events } = bootShell({
    packaged: true, resources: String.raw`C:\Ludo\resources`, desktop: String.raw`C:\unused`,
    paths: path.win32, env: { ROMM_PYTHON: "python.exe" }, existsSync: () => false,
    spawn() { launched = true; },
  });
  const [detail] = await once(events, "dialog");
  assert.match(detail, /Bundled Python runtime missing/);
  assert.equal(launched, false);
});
