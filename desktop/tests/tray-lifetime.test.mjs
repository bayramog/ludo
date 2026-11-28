import assert from "node:assert/strict";
import { EventEmitter, once } from "node:events";
import { PassThrough } from "node:stream";
import path from "node:path";
import fs from "node:fs";
import os from "node:os";
import { createRequire } from "node:module";
import { test } from "node:test";
import { bootShell } from "./support/backend-shell.mjs";

const { loginSettings } = createRequire(import.meta.url)("../electron/login-settings.cjs");
const settings = { packaged: false, resources: "", desktop: "/fixture/desktop",
  paths: path.posix, env: { ROMM_PORT: "8723" } };

for (const platform of ["win32", "linux"]) {
  test(platform + " close policy and tray Open/Quit share owned backend shutdown", async () => {
    const signals = [];
    const child = Object.assign(new EventEmitter(), {
      pid: 17, exitCode: null, signalCode: null,
      stdin: new PassThrough(), stdout: new PassThrough(), stderr: new PassThrough(),
      kill: signal => signals.push(signal),
    });
    let spawns = 0;
    const shell = bootShell({ ...settings, platform, spawn() { spawns++; return child; } });
    const loaded = once(shell.events, "load");
    await new Promise(resolve => setImmediate(resolve));
    child.stdout.write("[server] listening on http://127.0.0.1:8723\n");
    await loaded;
    let quit = false;
    shell.events.on("quit", () => { quit = true; });
    shell.windows.find(w => w.options.show !== false).close();
    shell.app.emit("window-all-closed");
    if (platform === "win32") {
      assert.equal(quit, false);
      assert.equal(child.stdin.read(), null);
      const tray = shell.trays[0];
      assert.deepEqual(Array.from(tray.menu, row => row.label), ["Open", "Quit"]);
      tray.menu[0].click();
      const reopened = shell.windows.at(-1);
      assert.equal(reopened.isDestroyed(), false);
      reopened.minimized = true;
      shell.app.emit("second-instance");
      assert.equal(reopened.minimized, false);
      assert.equal(spawns, 1);
      reopened.close();
      tray.emit("double-click");
      assert.equal(shell.windows.at(-1).isDestroyed(), false);
      tray.menu[1].click();
      assert.equal(child.stdin.read().toString(), "Q");
      assert.equal(tray.destroyed, undefined, "keep tray until shutdown finishes");
    } else {
      assert.deepEqual(signals, ["SIGINT"]);
      assert.equal(shell.trays.length, 0);
    }
    assert.equal(quit, false, "wait for backend unload/lock release before exit");
    child.exitCode = 0;
    child.emit("exit", 0);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(quit, true);
    if (platform === "win32") assert.equal(shell.trays[0].destroyed, true);
  });
}

test("second instance never boots a rival backend", async () => {
  const shell = bootShell({ ...settings, singleInstance: false,
    spawn() { assert.fail("second instance spawned Python"); } });
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(shell.windows.length, 0);
  assert.equal(shell.trays.length, 0);
});

test("optional login launch starts hidden; Open creates the first UI without restarting Python", async () => {
  const child = Object.assign(new EventEmitter(), {
    pid: 19, exitCode: null, signalCode: null,
    stdin: new PassThrough(), stdout: new PassThrough(), stderr: new PassThrough(),
  });
  let spawns = 0;
  const shell = bootShell({ ...settings, argv: ["--hidden"], spawn() { spawns++; return child; } });
  await new Promise(resolve => setImmediate(resolve));
  child.stdout.write("[server] listening on http://127.0.0.1:8723\n");
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(shell.windows.length, 1);
  assert.equal(shell.windows[0].options.show, false);
  const loaded = once(shell.events, "load");
  shell.trays[0].menu[0].click();
  await loaded;
  assert.equal(spawns, 1);
  const exited = once(shell.events, "quit");
  shell.app.quit();
  child.emit("exit", 0);
  await exited;
});

test("second launch during hidden startup is handed off once readiness arrives", async () => {
  const child = Object.assign(new EventEmitter(), {
    pid: 20, exitCode: null, signalCode: null,
    stdin: new PassThrough(), stdout: new PassThrough(), stderr: new PassThrough(),
  });
  const shell = bootShell({ ...settings, argv: ["--hidden"], spawn: () => child });
  const loaded = once(shell.events, "load");
  shell.app.emit("second-instance");
  await new Promise(resolve => setImmediate(resolve));
  child.stdout.write("[server] listening on http://127.0.0.1:8723\n");
  await loaded;
  assert.equal(shell.windows[0].options.show, undefined, "handoff opens the UI, not just a hidden receiver");
  const exited = once(shell.events, "quit");
  shell.app.quit();
  child.emit("exit", 0);
  await exited;
});

for (const source of ["shutdown", "query-session-end", "session-end"]) {
  test(source + " while UI destroyed requests one bounded backend drain", async () => {
    const timers = new Map();
    const signals = [];
    const child = Object.assign(new EventEmitter(), {
      pid: 18, exitCode: null, signalCode: null,
      stdin: new PassThrough(), stdout: new PassThrough(), stderr: new PassThrough(),
      kill: signal => signals.push(signal),
    });
    const shell = bootShell({ ...settings, spawn: () => child, timers: {
      setTimeout(fn, ms) { const handle = {}; timers.set(handle, { fn, ms }); return handle; },
      clearTimeout(handle) { timers.delete(handle); },
    } });
    const loaded = once(shell.events, "load");
    await new Promise(resolve => setImmediate(resolve));
    child.stdout.write("[server] listening on http://127.0.0.1:8723\n");
    await loaded;
    shell.windows.find(w => w.options.show !== false).close();
    let prevented = 0;
    const event = { preventDefault() { prevented++; } };
    const target = source === "shutdown" ? shell.powerMonitor : shell.windows.find(w => w.options.show === false);
    target.emit(source, event);
    target.emit(source, event);
    assert.equal(prevented, source === "session-end" ? 0 : 2);
    assert.equal(child.stdin.read().toString(), "Q");
    assert.equal([...timers.values()].filter(t => t.ms === 11000).length, 1);
    [...timers.values()].find(t => t.ms === 11000).fn();
    assert.deepEqual(signals, ["SIGKILL"]);
    const exited = once(shell.events, "quit");
    child.emit("exit", 0);
    await exited;
    assert.ok(![...timers.values()].some(t => t.ms === 11000 || t.ms === 13000));
  });
}

test("login startup defaults off, persists opt-in/out, and surfaces failures", t => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "ludo-login-"));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const applied = [];
  let fail = false;
  const app = { getPath: () => root, setLoginItemSettings(value) {
    if (fail && value.openAtLogin) throw new Error("registry denied");
    applied.push(value);
  } };
  const create = () => loginSettings(app, "C:\\Ludo Space\\Ludo.exe", ["--hidden"]);
  const login = create();
  assert.equal(login.get(), false);
  login.reconcile();
  assert.equal(applied.length, 0, "no default registration");
  assert.equal(login.set(true), true);
  assert.equal(create().get(), true);
  create().reconcile();
  assert.deepEqual(applied.at(-1), { openAtLogin: true, path: "C:\\Ludo Space\\Ludo.exe", args: ["--hidden"] });
  login.set(false);
  assert.equal(create().get(), false);
  fail = true;
  assert.throws(() => login.set(true), /registry denied/);
  assert.equal(create().get(), false);
  fs.writeFileSync(path.join(root, "login-settings.json"), '{"openAtLogin":"yes"}');
  assert.throws(() => create().get(), /Invalid login settings/);
});
