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
  ["repository venv", false, path.win32.join(path.win32.dirname(desktop), ".venv", "Scripts", "python.exe")],
]) {
  test(mode + " Windows shell launches Python from a spaced Unicode path", async () => {
    let spawnArgs;
    const { events } = bootShell({
      ...settings, packaged, existsSync: p => p === expected,
      env: { ...settings.env, ...(packaged ? { ROMM_PYTHON: "untrusted-python.exe" } : {}) },
      spawn(...args) { spawnArgs = args; throw new Error("fixture launch failed"); },
    });
    const [message] = await once(events, "dialog");
    assert.equal(spawnArgs?.[0], expected);
    assert.equal(spawnArgs[1].length, 2);
    assert.equal(spawnArgs[1][0], "-B", "the embedded interpreter must not write into the runtime");
    assert.equal(spawnArgs[1][1], path.win32.join(packaged ? path.win32.join(resources, "app-src", "desktop") : desktop, "backend", "server.py"));
    assert.equal(spawnArgs[2].windowsHide, true);
    assert.match(message, /fixture launch failed/);
  });
}

for (const resources of [
  String.raw`\\server\Oyun Alanı\東京\resources`,
  String.raw`\\?\C:\Oyun Alanı\東京\resources`,
  String.raw`\\?\UNC\server\Oyun Alanı\東京\resources`,
]) {
  test("packaged interpreter keeps the Windows path intact: " + resources, async () => {
    const expected = path.win32.join(resources, "python", "python.exe");
    const { events } = bootShell({
      ...settings, resources, packaged: true, existsSync: p => p === expected,
      spawn(exe, args) {
        assert.equal(exe, expected);
        assert.equal(args[0], "-B");
        assert.equal(args[1], path.win32.join(resources, "app-src", "desktop", "backend", "server.py"));
        throw new Error("fixture launch failed");
      },
    });
    assert.match((await once(events, "dialog"))[0], /fixture launch failed/);
  });
}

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

test("readiness buffered after process exit cannot open a dead backend", async () => {
  const child = Object.assign(new EventEmitter(), {
    stdout: new PassThrough(), stderr: new PassThrough(), stdin: new PassThrough(),
    pid: 1703, exitCode: null, signalCode: null,
  });
  const { events } = bootShell({ ...settings, packaged: false, existsSync: () => true, spawn: () => child });
  let loaded = false;
  events.on("load", () => { loaded = true; });
  const dialog = once(events, "dialog");
  await new Promise(resolve => setImmediate(resolve));
  child.exitCode = 1;
  child.emit("exit", 1);
  child.stdout.write("[server] listening on http://127.0.0.1:8723\n");
  child.stderr.write("fixture crashed during startup");
  child.emit("close", 1);
  assert.match((await dialog)[0], /fixture crashed during startup/);
  assert.equal(loaded, false);
});

test("split readiness, profile switch, PID reuse and quit during restart", async () => {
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
  app.quit();
  const quit = once(events, "quit");
  replacement.exitCode = 0;
  replacement.emit("exit", 0);
  replacement.emit("close", 0);
  await quit;
  assert.equal(children.length, 2, "quitting suppresses relaunch");
});

test("occupied port detail reaches the startup dialog after stderr closes", async () => {
  const child = Object.assign(new EventEmitter(), {
    stdout: new PassThrough(), stderr: new PassThrough(), stdin: new PassThrough(),
  });
  const { events } = bootShell({ ...settings, packaged: false, existsSync: () => true, spawn: () => child });
  const dialog = once(events, "dialog");
  await new Promise(resolve => setImmediate(resolve));
  child.emit("exit", 1);
  child.stderr.write("OSError: [WinError 10048] Only one usage of each socket address");
  child.emit("close", 1);
  const [message] = await dialog;
  assert.match(message, /127\.0\.0\.1:8723/);
  assert.match(message, /WinError 10048/);
});

test("missing packaged runtime never falls back to system Python", async () => {
  const { events } = bootShell({
    ...settings, packaged: true, existsSync: () => false,
    spawn() { assert.fail("incomplete package must not launch"); },
  });
  const [message] = await once(events, "dialog");
  assert.match(message, /Bundled Python runtime missing/);
  assert.match(message, /python\.exe/);
});

test("startup timeout surfaces and forces only the still-owned child", async () => {
  const timers = new Map();
  const child = Object.assign(new EventEmitter(), {
    stdin: new PassThrough(), stdout: new PassThrough(), stderr: new PassThrough(),
    pid: 1702, exitCode: null, signalCode: null,
    kill(signal) {
      assert.equal(signal, "SIGKILL");
      this.signalCode = signal;
      this.emit("exit", null, signal);
      this.emit("close", null, signal);
      return true;
    },
  });
  const { events } = bootShell({
    ...settings, packaged: false, existsSync: () => true, spawn: () => child,
    timers: {
      setTimeout(fn, ms) { const handle = {}; timers.set(handle, { fn, ms }); return handle; },
      clearTimeout(handle) { timers.delete(handle); },
    },
  });
  await new Promise(resolve => setImmediate(resolve));
  const dialog = once(events, "dialog");
  [...timers.values()].find(t => t.ms === 75000).fn();
  assert.match((await dialog)[0], /startup timed out/);
  assert.equal(child.stdin.read().toString(), "Q");
  const quit = once(events, "quit");
  [...timers.values()].find(t => t.ms === 11000).fn();
  await quit;
  assert.ok(![...timers.values()].some(t => t.ms === 13000));
});

test("force-stop errors remain bounded and never escape the timer callback", async () => {
  const timers = new Map();
  const child = Object.assign(new EventEmitter(), {
    stdin: new PassThrough(), stdout: new PassThrough(), stderr: new PassThrough(),
    pid: 1704, exitCode: null, signalCode: null,
    kill() { throw new Error("fixture permission denied"); },
  });
  const { app, events } = bootShell({
    ...settings, packaged: false, existsSync: () => true, spawn: () => child,
    timers: {
      setTimeout(fn, ms) { const handle = {}; timers.set(handle, { fn, ms }); return handle; },
      clearTimeout(handle) { timers.delete(handle); },
    },
  });
  const loaded = once(events, "load");
  await new Promise(resolve => setImmediate(resolve));
  child.stdout.write("[server] listening on http://127.0.0.1:8723\n");
  await loaded;
  const quit = once(events, "quit");
  app.quit();
  assert.doesNotThrow(() => [...timers.values()].find(t => t.ms === 11000).fn());
  [...timers.values()].find(t => t.ms === 13000).fn();
  await quit;
  assert.ok(![...timers.values()].some(t => t.ms === 11000 || t.ms === 13000));
});

const storePython = String.raw`C:\Users\bayra\AppData\Local\Microsoft\WindowsApps\python.exe`;
const officialPython = String.raw`C:\Program Files\Python313\python.exe`;
const toolsPython = path.win32.join(desktop, "..", "..", "tools", "python", "python.exe");

test("unpackaged Windows refuses the Microsoft Store python alias and explains it", async () => {
  let spawned = false;
  const { events } = bootShell({
    ...settings, packaged: false,
    env: { ...settings.env, PATH: path.win32.dirname(storePython) },
    existsSync: p => p === storePython,
    statSync: p => {
      if (p !== storePython) { const e = new Error("ENOENT"); e.code = "ENOENT"; throw e; }
      return { isFile: () => true, size: 0 };
    },
    spawn() { spawned = true; assert.fail("Store alias must not be launched"); },
  });
  const [message] = await once(events, "dialog");
  assert.equal(spawned, false);
  assert.match(message, /Microsoft Store placeholder|WindowsApps/i);
  assert.match(message, /python\.org|ROMM_PYTHON|desktop\\.venv/i);
});

test("unpackaged Windows skips the Store alias and uses Program Files Python", async () => {
  let spawned;
  const { events } = bootShell({
    ...settings, packaged: false,
    env: {
      ...settings.env,
      ProgramFiles: String.raw`C:\Program Files`,
      PATH: path.win32.dirname(storePython),
    },
    existsSync: p => p === storePython || p === officialPython,
    statSync: p => {
      if (p === storePython) return { isFile: () => true, size: 0 };
      if (p === officialPython) return { isFile: () => true, size: 1024 };
      const e = new Error("ENOENT"); e.code = "ENOENT"; throw e;
    },
    spawn(...args) { spawned = args; throw new Error("fixture launch failed"); },
  });
  const [message] = await once(events, "dialog");
  assert.equal(spawned?.[0], officialPython);
  assert.match(message, /fixture launch failed/);
});

test("unpackaged Windows finds a tools/python sidecar used by test checkouts", async () => {
  let spawned;
  const { events } = bootShell({
    ...settings, packaged: false,
    env: { ...settings.env, PATH: "" },
    existsSync: p => p === toolsPython,
    spawn(...args) { spawned = args; throw new Error("fixture launch failed"); },
  });
  assert.equal((await once(events, "dialog")) && spawned?.[0], toolsPython);
});

test("unpackaged ROMM_PYTHON pointing at the Store alias is rejected", async () => {
  const { events } = bootShell({
    ...settings, packaged: false,
    env: { ...settings.env, ROMM_PYTHON: storePython },
    existsSync: p => p === storePython,
    statSync: () => ({ isFile: () => true, size: 0 }),
    spawn() { assert.fail("Store ROMM_PYTHON must not be launched"); },
  });
  const [message] = await once(events, "dialog");
  assert.match(message, /ROMM_PYTHON/);
  assert.match(message, /WindowsApps|Store/i);
});

test("packaged Windows still ignores Program Files Python", async () => {
  const { events } = bootShell({
    ...settings, packaged: true,
    env: { ...settings.env, ProgramFiles: String.raw`C:\Program Files` },
    existsSync: p => p === officialPython,
    spawn() { assert.fail("incomplete package must not launch"); },
  });
  const [message] = await once(events, "dialog");
  assert.match(message, /Bundled Python runtime missing/);
});
