import assert from "node:assert/strict";
import { EventEmitter, once } from "node:events";
import { PassThrough } from "node:stream";
import path from "node:path";
import { test } from "node:test";
import { bootShell } from "./support/backend-shell.mjs";

const resources = String.raw`C:\Oyun Alanı\東京\resources`;
const desktop = String.raw`C:\Kaynak Kod\İzmir\desktop`;

const settings = { resources, desktop, paths: path.win32, env: { ROMM_PORT: "8723" } };

for (const [mode, packaged, expected] of [
  ["packaged", true, path.win32.join(resources, "python", "python.exe")],
  ["development", false, path.win32.join(desktop, ".venv", "Scripts", "python.exe")],
]) {
  test(mode + " Windows shell launches Python from a spaced Unicode path", async () => {
    let spawnArgs;
    const { events } = bootShell({
      ...settings, packaged, existsSync: p => p === expected,
      spawn(...args) { spawnArgs = args; throw new Error("fixture launch failed"); },
    });
    const message = await Promise.race([
      once(events, "dialog").then(([detail]) => detail),
      once(events, "quit").then(() => "quit without a startup error dialog"),
    ]);
    assert.equal(spawnArgs?.[0], expected);
    assert.equal(spawnArgs[1].length, 2);
    assert.equal(spawnArgs[1][0], "-B", "the embedded interpreter must not write into the runtime");
    assert.equal(spawnArgs[1][1], path.win32.join(packaged ? path.win32.join(resources, "app-src", "desktop") : desktop, "backend", "server.py"));
    assert.equal(spawnArgs[2].windowsHide, true);
    assert.match(message, /fixture launch failed/);
  });
}

test("split readiness, profile switch, PID reuse and close during restart", async () => {
  const children = [];
  const timers = new Map();
  const { app, ipc, events } = bootShell({
    ...settings, packaged: false, existsSync: () => true,
    timers: {
      setTimeout(fn, ms) { const handle = {}; timers.set(handle, { fn, ms }); return handle; },
      clearTimeout(handle) { timers.delete(handle); },
    },
    spawn() {
      const child = Object.assign(new EventEmitter(), {
        stdin: new PassThrough(), stdout: new PassThrough(), stderr: new PassThrough(),
        pid: 1701, exitCode: null, signalCode: null,
        kill() { assert.fail("a stale timer signalled the reused process ID"); },
      });
      children.push(child);
      return child;
    },
  });
  await new Promise(resolve => setImmediate(resolve));
  const first = children[0];
  const loaded = once(events, "load");
  first.stderr.write("e".repeat(128 * 1024));
  first.stdout.write("x".repeat(128 * 1024) + "\n[server] listen");
  first.stdout.write("ing on http://127.0.0.1:8723\r\n");
  await loaded;

  ipc.emit("romm:reload-backend");
  ipc.emit("romm:reload-backend");
  assert.equal(first.stdin.read().toString(), "Q");
  assert.equal(children.length, 1, "wait for the old backend");
  first.exitCode = 0;
  first.emit("exit", 0);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(children.length, 2);
  const replacement = children[1];
  first.emit("close", 0); // old pipes can close after PID reuse
  assert.ok(![...timers.values()].some(t => t.ms === 11000));
  const reloaded = once(events, "load");
  replacement.stdout.write("[server] listening on http://127.0.0.1:8723\n");
  await reloaded;
  ipc.emit("romm:reload-backend");
  app.emit("window-all-closed");
  const quit = once(events, "quit");
  replacement.exitCode = 0;
  replacement.emit("exit", 0);
  replacement.emit("close", 0);
  await quit;
  assert.equal(children.length, 2, "closing the window suppresses relaunch");
});

test("occupied port detail reaches the startup dialog after stderr closes", async () => {
  const child = Object.assign(new EventEmitter(), {
    stdout: new PassThrough(), stderr: new PassThrough(), stdin: new PassThrough(),
  });
  const { events } = bootShell({ ...settings, packaged: false, spawn: () => child });
  const dialog = once(events, "dialog");
  await new Promise(resolve => setImmediate(resolve));
  child.emit("exit", 1);
  child.stderr.write("OSError: [WinError 10048] Only one usage of each socket address");
  child.emit("close", 1);
  const [message] = await dialog;
  assert.match(message, /127\.0\.0\.1:8723/);
  assert.match(message, /WinError 10048/);
});

test("Linux AppImage retains its bundled interpreter and SIGINT shutdown", async () => {
  let launched;
  const signals = [];
  const child = Object.assign(new EventEmitter(), {
    stdout: new PassThrough(), stderr: new PassThrough(),
    pid: 1702, exitCode: null, signalCode: null,
    kill(signal) { signals.push(signal); },
  });
  const { app, events } = bootShell({
    platform: "linux", packaged: true, paths: path.posix,
    desktop: "/source/desktop", resources: "/opt/Ludo/resources",
    env: { ROMM_PORT: "8723" }, existsSync: () => true,
    spawn(...args) { launched = args; return child; },
  });
  const loaded = once(events, "load");
  await new Promise(resolve => setImmediate(resolve));
  child.stdout.write("[server] listening on http://127.0.0.1:8723\n");
  await loaded;
  assert.equal(launched[0], "/opt/Ludo/resources/python/bin/python3");
  assert.deepEqual(Array.from(launched[1]), ["/opt/Ludo/resources/app-src/desktop/backend/server.py"]);
  assert.equal(launched[2].stdio[0], "ignore");
  const quit = once(events, "quit");
  app.emit("window-all-closed");
  assert.deepEqual(signals, ["SIGINT"]);
  child.exitCode = 0;
  child.emit("exit", 0);
  child.emit("close", 0);
  await quit;
});
