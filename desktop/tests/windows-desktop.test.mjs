import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import { PassThrough } from "node:stream";
import { bootShell } from "./support/backend-shell.mjs";
import { createHash } from "node:crypto";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { createTray, showDesktop } from "../electron/windows-tray.cjs";
import { gameBar, readStatus, PACKAGE_FAMILY } from "../electron/windows-gamebar.cjs";

class FakeTray extends EventEmitter {
  setToolTip() {}
  setContextMenu(menu) { this.menu = menu; }
  isDestroyed() { return Boolean(this.destroyed); }
  destroy() { this.destroyed = true; }
}

function setup(Tray = FakeTray) {
  const win = Object.assign(new EventEmitter(), {
    isDestroyed: () => false, visible: true, minimized: false, focused: 0,
    isVisible() { return this.visible; }, isMinimized() { return this.minimized; },
    hide() { this.visible = false; }, show() { this.visible = true; },
    restore() { this.minimized = false; }, focus() { this.focused++; },
  });
  let quitting = false;
  const tray = createTray({
    Tray, Menu: { buildFromTemplate: entries => entries }, icon: "ludo", win,
    quit: () => { quitting = true; }, quitting: () => quitting,
  });
  const close = () => {
    let prevented = false;
    win.emit("close", { preventDefault() { prevented = true; } });
    return prevented;
  };
  return { tray, win, close };
}

test("Windows tray reuses the window and never cancels explicit quit", () => {
  const { tray, win, close } = setup();
  assert.equal(close(), false);
  tray.menu.find(item => item.type === "checkbox").click({ checked: true });
  assert.equal(close(), true);
  assert.equal(win.visible, false);
  win.minimized = true;
  tray.emit("click");
  assert.equal(win.visible, true);
  assert.equal(win.minimized, false);
  assert.equal(win.focused, 1);
  tray.menu.at(-1).click();
  assert.equal(close(), false);
  assert.doesNotThrow(() => showDesktop(null));
});

test("no trapped invisible window if tray creation fails or Windows ends the session", () => {
  const failed = setup(class { constructor() { throw Error("no shell"); } });
  assert.equal(failed.tray, null);
  assert.equal(failed.close(), false);
  const { win, tray, close } = setup();
  tray.menu.find(item => item.type === "checkbox").click({ checked: true });
  win.emit("query-session-end");
  assert.equal(close(), false);
});

test("package family matches the UWP manifest publisher and identity", async () => {
  const manifest = await fs.readFile(new URL("../gamebar/Package.appxmanifest", import.meta.url), "utf8");
  const [, name, publisher] = manifest.match(/<Identity Name="([^"]+)" Publisher="([^"]+)"/);
  const digest = createHash("sha256").update(publisher, "utf16le").digest().subarray(0, 8);
  const bits = [...digest].map(b => b.toString(2).padStart(8, "0")).join("") + "0";
  const suffix = bits.match(/.{5}/g).map(b => "0123456789abcdefghjkmnpqrstvwxyz"[parseInt(b, 2)]).join("");
  assert.equal(PACKAGE_FAMILY, name + "_" + suffix);
  assert.match(manifest, /microsoft\.gameBarUIExtension/);
  assert.doesNotMatch(manifest, /<Capabilities|runFullTrust/);
});

test("read-only RPCs reduce private backend responses to one state", async () => {
  const data = {
    game_running: { running: true }, get_sync_epoch: { epoch: 3, exit_epoch: 2, exit_ok: false },
    get_save_conflicts: [], get_service_status: { connection: "online", secret: "not-for-widget" },
  };
  const status = () => readStatus({ host: "127.0.0.1", port: 9988 }, async (url, options) => {
    const name = url.split("/").at(-1);
    assert.ok(Object.hasOwn(data, name));
    assert.deepEqual(JSON.parse(options.body).args, name === "get_service_status" ? [true] : []);
    return { ok: true, json: async () => ({ result: data[name] }) };
  });
  assert.equal(await status(), "playing");
  data.game_running.running = false;
  assert.equal(await status(), "ready");
  data.get_sync_epoch.exit_epoch = 3;
  assert.equal(await status(), "error");
  data.get_service_status.save_activity = { active: true };
  assert.equal(await status(), "syncing");
  data.get_service_status.sync_blocked = true;
  assert.equal(await status(), "paused");
  data.get_save_conflicts.push({ file: "private" });
  assert.equal(await status(), "conflict");
  assert.equal(await readStatus({ host: "example.org", port: 80 }, assert.fail), "offline");
});

test("Game Bar is optional, consumes only a current one-shot request and stops on quit", async t => {
  const local = await fs.mkdtemp(path.join(os.tmpdir(), "ludo-"));
  t.after(() => fs.rm(local, { recursive: true, force: true }));
  let calls = 0, shown = 0;
  const bridge = gameBar({ local, status: async () => { calls++; return "playing"; }, show: () => shown++ });
  t.after(() => bridge.stop());
  await bridge.tick();
  assert.equal(calls, 0);
  const dir = path.join(local, "Packages", PACKAGE_FAMILY, "LocalState");
  await fs.mkdir(dir, { recursive: true });
  await bridge.tick();
  const data = JSON.parse(await fs.readFile(path.join(dir, "ludo-status.json"), "utf8"));
  assert.deepEqual(Object.keys(data).sort(), ["session", "state", "updatedAt", "version"]);
  assert.equal(data.version, 1);
  assert.equal(data.state, "playing");
  assert.match(data.session, /^[a-f0-9]{32}$/);
  const request = path.join(dir, "ludo-show.txt");
  for (const bad of ["", "0".repeat(32), data.session + "\n", "quit"]) {
    await fs.writeFile(request, bad);
    await bridge.tick();
    assert.equal(shown, 0);
  }
  await fs.writeFile(request, data.session);
  await Promise.all([bridge.tick(), bridge.tick()]);
  await bridge.tick();
  assert.equal(shown, 1);
  bridge.stop();
  await fs.writeFile(request, data.session);
  await bridge.tick();
  assert.equal(shown, 1);
});

test("hiding, re-launching, and showing from Game Bar retain the original backend", async t => {
  const local = await fs.mkdtemp(path.join(os.tmpdir(), "ludo-shell-"));
  t.after(() => fs.rm(local, { recursive: true, force: true }));
  const dir = path.join(local, "Packages", PACKAGE_FAMILY, "LocalState");
  await fs.mkdir(dir, { recursive: true });
  let launches = 0, tray, win, bridge, ready;
  const child = Object.assign(new EventEmitter(), {
    stdin: new PassThrough(), stdout: new PassThrough(), stderr: new PassThrough(),
    pid: 1701, exitCode: null, signalCode: null,
  });
  class Window extends EventEmitter {
    webContents = new EventEmitter();
    constructor() { super(); win = this; this.visible = true; }
    setMenuBarVisibility() {}
    loadURL() { this.emit("loaded"); }
    hide() { this.visible = false; }
    show() { this.visible = true; }
    isVisible() { return this.visible; }
    isDestroyed() { return false; }
    isMinimized() { return false; }
    focus() { this.focused = true; }
  }
  const { app, ipc } = bootShell({
    packaged: true, resources: local, desktop: local, paths: path, existsSync: () => true,
    env: { ROMM_PORT: "8723", LOCALAPPDATA: local },
    spawn() { launches++; return child; },
    electron: {
      BrowserWindow: Window, Menu: { buildFromTemplate: items => items },
      Tray: class extends FakeTray { constructor() { super(); tray = this; } },
    },
    widget: {
      readStatus: async () => "ready",
      gameBar(options) {
        bridge = gameBar(options);
        return { ...bridge, tick() { ready = bridge.tick(); return ready; } };
      },
    },
  });
  await new Promise(resolve => setImmediate(resolve));
  child.stdout.write("[server] listening on http://127.0.0.1:8723\n");
  await new Promise(resolve => setImmediate(resolve));
  t.after(() => bridge?.stop());
  tray.menu.find(item => item.label === "Hide to tray").click();
  assert.equal(win.visible, false);
  app.emit("second-instance", {}, []);
  assert.equal(win.visible, true);
  assert.equal(win.focused, true);
  win.hide();
  const statusFile = path.join(dir, "ludo-status.json");
  await ready;
  const { session } = JSON.parse(await fs.readFile(statusFile, "utf8"));
  await fs.writeFile(path.join(dir, "ludo-show.txt"), session);
  await bridge.tick();
  assert.equal(win.visible, true);
  assert.equal(launches, 1);
  assert.equal(child.stdin.read(), null);
  ipc.emit("romm:quit");
  assert.equal(child.stdin.read().toString(), "Q");
  child.exitCode = 0;
  child.emit("exit", 0);
  child.emit("close", 0);
  win.emit("closed");
  assert.equal(tray.isDestroyed(), true);
});
