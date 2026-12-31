// Optional Game Bar companion. No listener, RomM credentials or save paths.
// The widget can ask only to focus this process's existing BrowserWindow.
const fs = require("node:fs/promises");
const path = require("node:path");
const { randomBytes } = require("node:crypto");

// Package.appxmanifest: Ludo.GameBar, publisher CN=Ludo.
const PACKAGE_FAMILY = "Ludo.GameBar_fm251yj0qyw6g";

async function readStatus({ host, port }, request = fetch) {
  if (!["127.0.0.1", "localhost"].includes(host) ||
      !Number.isInteger(port) || port < 1 || port > 65535) return "offline";
  async function rpc(name, ...args) {
    const response = await request(`http://${host}:${port}/api/${name}`, {
      method: "POST", body: JSON.stringify({ args }), redirect: "error",
      headers: { "Content-Type": "application/json" }, signal: AbortSignal.timeout(2000),
    });
    if (!response.ok) throw Error("Backend unavailable");
    const reply = await response.json();
    if (reply.error || reply.result == null) throw Error("Status unavailable");
    return reply.result;
  }
  const [game, status, epoch, conflicts] = await Promise.all([
    rpc("game_running"), rpc("get_service_status", true),
    rpc("get_sync_epoch"), rpc("get_save_conflicts"),
  ]);
  if (!Array.isArray(conflicts) || typeof game.running !== "boolean") return "offline";
  if (conflicts.length) return "conflict";
  if (game.running) return "playing";
  if (status.connection !== "online" || status.sync_blocked) return "paused";
  if (status.save_activity?.active) return "syncing";
  // An epoch is a global outcome, never an indication that a game has ended.
  if (epoch.exit_epoch > 0 && epoch.exit_epoch === epoch.epoch && epoch.exit_ok === false)
    return "error";
  return "ready";
}

async function directory(local) {
  if (!local || !path.isAbsolute(local)) return null;
  let dir = local;
  for (const part of ["Packages", PACKAGE_FAMILY, "LocalState"]) {
    dir = path.join(dir, part);
    const stat = await fs.lstat(dir);
    if (!stat.isDirectory() || stat.isSymbolicLink()) return null;
  }
  return dir;
}

async function takeRequest(dir, session) {
  const file = path.join(dir, "ludo-show.txt");
  try {
    const stat = await fs.lstat(file);
    if (!stat.isFile() || stat.nlink !== 1 || stat.size !== 32) return false;
    const handle = await fs.open(file, "r");
    try {
      const bytes = Buffer.alloc(33);
      const { bytesRead } = await handle.read(bytes);
      if (bytesRead !== 32 || !bytes.subarray(0, 32).equals(Buffer.from(session))) return false;
    } finally {
      await handle.close();
    }
    await fs.unlink(file);
    return true;
  } catch {
    // A request may be absent or the widget may still be writing it.
    return false;
  }
}

function gameBar({ local, status, show }) {
  const session = randomBytes(16).toString("hex");
  let stopped = false;
  let busy = false;

  async function tick() {
    if (stopped || busy) return;
    busy = true;
    try {
      const dir = await directory(local);
      if (!dir || stopped) return;
      if (await takeRequest(dir, session) && !stopped) show();
      const state = await status().catch(() => "offline");
      if (stopped) return;
      const message = { version: 1, session, updatedAt: Date.now(), state };
      const file = path.join(dir, "ludo-status.json");
      const tmp = file + "." + session;
      await fs.writeFile(tmp, JSON.stringify(message), { flag: "wx" });
      try {
        if (!stopped) await fs.rename(tmp, file);
      } finally {
        await fs.unlink(tmp).catch(() => {});
      }
    } catch {
      // Package absent, removed, or in use. Old status expires in 15 seconds.
    } finally {
      busy = false;
    }
  }

  // Never open a second backend or delay Desktop shutdown for the widget.
  const timer = setInterval(tick, 3000);
  timer.unref();
  return { tick, stop() { stopped = true; clearInterval(timer); } };
}

module.exports = { gameBar, readStatus, PACKAGE_FAMILY };
