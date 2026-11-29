// Run the production Electron main entry with only its UI and OS boundary replaced.
import { EventEmitter } from "node:events";
import fs from "node:fs";
import { createRequire } from "node:module";
import { Writable } from "node:stream";
import vm from "node:vm";

const main = new URL("../../electron/main.cjs", import.meta.url);
const requireMain = createRequire(main);

export function bootShell({ packaged, resources, desktop, paths, platform = "win32", env, spawn, existsSync = fs.existsSync, statSync, timers = {}, singleInstance = true, argv = [], keepRunningInTray = true, saveTraySetting = v => v }) {
  const events = new EventEmitter();
  const windows = [];
  const trays = [];
  const powerMonitor = new EventEmitter();
  const ipc = new EventEmitter();
  const handlers = new Map();
  ipc.handle = (name, fn) => handlers.set(name, fn);
  const sink = () => new Writable({ write(_data, _enc, done) { done(); } });
  const proc = Object.assign(new EventEmitter(), {
    platform, argv, env, resourcesPath: resources, stdout: sink(), stderr: sink(), execPath: "electron",
  });
  const app = Object.assign(new EventEmitter(), {
    isPackaged: packaged, getPath: () => desktop, setName() {}, setPath() {},
    commandLine: { appendSwitch() {} }, requestSingleInstanceLock: () => singleInstance,
    whenReady: () => Promise.resolve(), getGPUFeatureStatus: () => ({}),
    quit() {
      let wait = false;
      this.emit("before-quit", { preventDefault() { wait = true; } });
      if (!wait) { this.emit("will-quit"); events.emit("quit"); }
    },
  });
  class BrowserWindow extends EventEmitter {
    constructor(options) { super(); this.options = options; windows.push(this); }
    webContents = new EventEmitter();
    destroyed = false;
    minimized = false;
    isDestroyed() { return this.destroyed; }
    isMinimized() { return this.minimized; }
    restore() { this.minimized = false; events.emit("restore"); }
    show() { events.emit("show"); }
    focus() { events.emit("focus"); }
    close() { this.destroyed = true; this.emit("closed"); }
    setMenuBarVisibility() {}
    loadURL(url) { events.emit("load", url); }
  }
  class Tray extends EventEmitter {
    constructor() { super(); trays.push(this); }
    setToolTip() {}
    setContextMenu(menu) { this.menu = menu; }
    destroy() { this.destroyed = true; }
  }
  const modules = {
    electron: {
      app, BrowserWindow, Tray, Menu: { buildFromTemplate: menu => menu }, powerMonitor,
      ipcMain: ipc, dialog: { showErrorBox(_title, detail) { events.emit("dialog", detail); } },
      protocol: { registerSchemesAsPrivileged() {}, handle() {} },
    },
    path: paths, fs: {
      existsSync,
      statSync: statSync || (existsSync === fs.existsSync
        ? fs.statSync
        : (candidate) => {
          if (!existsSync(candidate)) {
            const err = new Error(`ENOENT: ${candidate}`);
            err.code = "ENOENT";
            throw err;
          }
          return { isFile: () => true, size: 1 };
        }),
    }, child_process: { spawn },
    "./native-input.cjs": { startNativeInput() {} },
    "./login-settings.cjs": { loginSettings: () => ({
      get: () => false, set: v => v, reconcile() {},
      getKeepRunningInTray: () => keepRunningInTray, setKeepRunningInTray: saveTraySetting,
    }) },
  };
  vm.runInNewContext(fs.readFileSync(main, "utf8"), {
    require: name => modules[name] ?? requireMain(name),
    process: proc, __dirname: paths.join(desktop, "electron"),
    console: { error() {}, log() {} }, setTimeout, clearTimeout, ...timers,
  });
  return { app, events, ipc, handlers, windows, trays, powerMonitor };
}
