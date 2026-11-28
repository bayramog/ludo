// electron-builder afterPack hook: puts a small launcher in front of the
// Electron binary.
//
// Steam injects its overlay through LD_PRELOAD on every launch, even with the
// overlay switched off, and that library crashes Chromium's child processes.
// Clearing it from main.cjs is too late because the zygote is forked before any
// app code runs, so it has to go before the binary starts. Other preloads, such
// as a user's own, are left alone.
const fs = require("fs");
const path = require("path");
const { createHash } = require("crypto");

exports.default = async (context) => {
  if (context.electronPlatformName === "win32") {
    const targets = context.targets.map((target) => target.name);
    if (targets.length !== 1 || !["nsis", "zip"].includes(targets[0])) {
      throw new Error("Build NSIS and portable ZIP separately for distinct update distribution markers");
    }
    // Match prepare-windows-runtime.py; 90-char install roots total at most 251.
    const checkPaths = (directory) => {
      for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
        const file = path.join(directory, entry.name);
        const relative = path.relative(context.appOutDir, file);
        if (relative.length > 160) {
          throw new Error(`Packaged relative path ${relative.length} > 160 chars: ${relative}; shorten it for NSIS MAX_PATH headroom`);
        }
        if (entry.isDirectory()) checkPaths(file);
      }
    };
    checkPaths(context.appOutDir);
    const resources = path.join(context.appOutDir, "resources");
    const name = "app-src/desktop/update-distribution.json";
    const marker = JSON.stringify({
      version: require("../package.json").version,
      distribution: targets[0] === "nsis" ? "nsis" : "portable",
    }, null, 2) + "\n";
    fs.writeFileSync(path.join(resources, name), marker);
    const manifestPath = path.join(resources, "notices", "provenance.json");
    const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
    manifest.files[name] = createHash("sha256").update(marker).digest("hex");
    fs.writeFileSync(manifestPath, JSON.stringify(manifest, null, 2) + "\n");
    return;
  }
  if (context.electronPlatformName !== "linux") return;
  const name = context.packager.executableName;
  const bin = path.join(context.appOutDir, name);
  fs.renameSync(bin, `${bin}.bin`);
  fs.writeFileSync(bin, `#!/bin/sh
case "$LD_PRELOAD" in
  *gameoverlayrenderer*) unset LD_PRELOAD ;;
esac
exec "$(dirname "$(readlink -f "$0")")/${name}.bin" "$@"
`, { mode: 0o755 });
};
