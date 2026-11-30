import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { test } from "node:test";

const require = createRequire(import.meta.url);
const afterPack = require("../tools/after-pack.cjs").default;
const { version } = require("../package.json");

for (const [target, distribution] of [["nsis", "nsis"], ["zip", "portable"]]) {
  test(`${target} packaging records the hashed update strategy without modifying source staging`, async (t) => {
    const appOutDir = fs.mkdtempSync(path.join(os.tmpdir(), "ludo-distribution-"));
    t.after(() => fs.rmSync(appOutDir, { recursive: true, force: true }));
    const resources = path.join(appOutDir, "resources");
    const desktop = path.join(resources, "app-src", "desktop");
    const notices = path.join(resources, "notices");
    fs.mkdirSync(desktop, { recursive: true });
    fs.mkdirSync(notices);
    const manifestPath = path.join(notices, "provenance.json");
    const original = { version, commit: "fixture", files: { "python/LICENSE.txt": "retained-hash" } };
    fs.writeFileSync(manifestPath, JSON.stringify(original));
    fs.writeFileSync(path.join(appOutDir, "x".repeat(160)), "path budget boundary");
    await afterPack({ appOutDir, electronPlatformName: "win32", targets: [{ name: target }] });
    const markerName = "app-src/desktop/update-distribution.json";
    const marker = fs.readFileSync(path.join(resources, markerName));
    assert.deepEqual(JSON.parse(marker), { version, distribution });
    assert.deepEqual(JSON.parse(fs.readFileSync(manifestPath)), {
      ...original,
      files: { ...original.files, [markerName]: createHash("sha256").update(marker).digest("hex") },
    });
    fs.writeFileSync(path.join(appOutDir, "x".repeat(161)), "over budget");
    await assert.rejects(
      afterPack({ appOutDir, electronPlatformName: "win32", targets: [{ name: target }] }),
      /Packaged relative path 161 > 160 chars.*NSIS MAX_PATH/);
  });
}

test("a combined Windows pack cannot mislabel both distributions", async () => {
  await assert.rejects(afterPack({
    electronPlatformName: "win32", targets: [{ name: "nsis" }, { name: "zip" }],
  }), /Build NSIS and portable ZIP separately/);
});
