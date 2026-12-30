// The in-game menu's window side, without Electron: the hold that opens it,
// and the pads while it is up.
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import vm from "node:vm";
const require = createRequire(import.meta.url);
const { ComboWatch, InGameWindow } = require("../electron/ingame.cjs");
const { PadReader } = require("../electron/native-input.cjs");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const START = 5, SELECT = 6, R1 = 10, L3 = 15, R3 = 16;

test("the sticks at first, then whatever is chosen", async () => {
  let n = 0;
  const c = new ComboWatch(() => { n++; }, 20);
  const hold = async (...ids) => {
    for (const id of ids) c.button(id, true, "a");
    await wait(60);
    for (const id of ids) c.button(id, false, "a");
  };
  await hold(SELECT, START); assert.equal(n, 0);
  await hold(L3, R3); assert.equal(n, 1);
  c.choose(["select", "start", "r1"]);
  await hold(L3, R3); await hold(SELECT, START); assert.equal(n, 1);
  await hold(R1, SELECT, START); assert.equal(n, 2);
  c.choose([]);
  await hold(L3, R3); await hold(); assert.equal(n, 2, "turned off");
});

test("the pads' buttons have the names the choice is kept in", () => {
  const seen = [];
  const r = PadReader.fed("x", { button: (id, down) => seen.push([id, down]), direction() {}, gone() {} }, null, "045e:0b13", "none");
  r.handle(1, 0x13d, 1); r.handle(1, 0x13e, 1); r.handle(1, 0x13d, 0);
  assert.deepEqual(seen, [[L3, true], [R3, true], [L3, false]]);
});

test("held together they open it once, a tap never does", async () => {
  let n = 0;
  const c = new ComboWatch(() => { n++; }, 40);
  c.choose(["select", "start"]);
  c.button(SELECT, true, "a"); c.button(START, true, "a");
  await wait(15); c.button(START, false, "a"); await wait(60);
  assert.equal(n, 0, "let go too early");
  c.button(START, true, "a"); await wait(120);
  assert.equal(n, 1, "one hold, one menu");
  c.button(START, false, "a"); c.button(SELECT, false, "a");
  c.button(SELECT, true, "a"); c.button(START, true, "b"); await wait(70);
  assert.equal(n, 1, "two people each holding one button is not the combination");
  c.gone("b"); c.button(START, true, "a"); c.gone("a"); await wait(70);
  assert.equal(n, 1, "a pad that went away holds nothing");
});

function fakeWindow() {
  const w = { log: [], full: true, focused: false, visible: true, min: false };
  return Object.assign(w, {
    isFullScreen: () => w.full, setFullScreen: (v) => { w.full = v; w.log.push(`full ${v}`); },
    isMinimized: () => w.min, restore: () => { w.min = false; w.log.push("restore"); },
    isVisible: () => w.visible, isFocused: () => w.focused,
    hide: () => { w.visible = w.focused = false; w.log.push("hide"); },
    show: () => { w.visible = true; w.log.push("show"); },
    focus: () => { w.focused = true; w.log.push("focus"); },
  });
}
const make = (win, sent = [], wm = null) => new InGameWindow({
  getWin: () => win, python: null, listPads: () => [], emit: {}, send: (...a) => sent.push(a), wm,
});
// A window manager that changes over by itself, or fails to.
const manager = (win, works = true) => {
  const act = (name, focused) => async () => {
    win.log.push(name);
    if (works === "throws") throw new Error("no busctl");
    if (works) win.focused = focused;
  };
  return { front: act("front", true), under: act("under", false), alone: act("alone", true) };
};

test("on KDE the windows change places, and none appears", async () => {
  const win = fakeWindow();
  const m = make(win, [], manager(win));
  m.show(1); await wait(30); assert.equal(win.focused, true);
  m.hide(); await wait(30); assert.equal(win.focused, false);
  m.show(1); await wait(30); m.back(); await wait(30);
  assert.deepEqual(win.log, ["front", "under", "front", "alone"]);
});

test("when KWin can't, or doesn't in time, it is done the other way", async () => {
  for (const works of ["throws", false]) {
    const win = fakeWindow();
    const m = make(win, [], manager(win, works));
    m.show(1); await wait(600);
    assert.deepEqual(win.log, ["front", "hide", "show", "focus"]);
    m.hide(); await wait(600);
    assert.equal(win.visible, false);
    m.back();
    assert.equal(win.visible && win.focused, true);
  }
});

test("a change that was overtaken by the next does nothing more", async () => {
  const win = fakeWindow();
  const m = make(win, [], manager(win, false));
  m.show(1); m.back(); await wait(100); win.focused = true; await wait(500);
  assert.ok(!win.log.includes("hide"), win.log.join());
});

test("a minimized or windowed Ludo is still shown anew", () => {
  for (const change of [{ min: true }, { full: false }, { visible: false }]) {
    const win = Object.assign(fakeWindow(), change);
    make(win, [], manager(win)).show(1);
    assert.ok(win.log.includes("hide") && !win.log.includes("front"), win.log.join());
  }
});

test("comes forward by being shown anew, and never from minimized", () => {
  const win = fakeWindow(); win.min = true;
  const m = make(win);
  m.show(55355);
  assert.deepEqual(win.log, ["restore", "hide", "show", "focus"]);
  m.hide();
  assert.equal(win.visible, false);
  assert.ok(m.tick, "the page is told to look for the game's end");
  m.back();
  assert.equal(m.tick, null);
  assert.equal(win.visible && win.focused, true, "on screen again once the game is over");
});

test("a windowed Ludo is full screen only while the menu is up", () => {
  const win = fakeWindow(); win.full = false;
  const m = make(win);
  m.show(1); assert.equal(win.full, true);
  m.back(); assert.equal(win.full, false);
  m.show(1); m.hide(); m.back();
  assert.equal(win.full, false, "also after the game went on and ended by itself");
});

test("the combination does nothing while Ludo itself has the focus", async () => {
  const win = fakeWindow(); const sent = [];
  const m = make(win, sent); m.combo.ms = 5; m.combo.choose(["select", "start"]);
  win.focused = true;
  m.combo.button(START, true, "a"); m.combo.button(SELECT, true, "a"); await wait(20);
  assert.equal(sent.length, 0);
  m.combo.button(START, false, "a"); win.focused = false;
  m.combo.button(START, true, "a"); await wait(20);
  assert.deepEqual(sent, [["romm:ingame", "combo"]]);
});

test("a held pad's events read like the pad's own", () => {
  const got = [];
  const r = PadReader.fed("held:x", {
    button: (id, down) => got.push([id, down]), direction: (d) => got.push(d), gone: () => got.push("gone"),
  }, null, "045e:028e", "/dev/null");
  r.handle(1, 0x130, 1); r.handle(1, 0x130, 0);
  r.handle(3, 0x11, -1); r.updateDirection(); r.handle(3, 0x11, 0); r.updateDirection();
  r.handle(1, 0x131, 1); r.close();
  assert.deepEqual(got, [[1, true], [1, false], "up", null, [2, true], [2, false], "gone"]);
});

// The real preload against a stand-in page and browser.
function preload() {
  const ipc = {}, heard = [];
  let frame = null, pads = [];
  const window = {
    addEventListener() {},
    __rommGamepad: { button: (id, down) => heard.push(`${id}${down ? "+" : "-"}`), direction() {} },
  };
  vm.runInNewContext(readFileSync(new URL("../electron/preload.cjs", import.meta.url), "utf8"), {
    require: () => ({ ipcRenderer: { on: (c, f) => { ipc[c] = f; }, send() {}, sendSync: () => null },
      contextBridge: { exposeInMainWorld() {} } }),
    window, navigator: { getGamepads: () => pads }, performance, console, process, setTimeout,
    document: { readyState: "complete", hasFocus: () => true, addEventListener() {} },
    requestAnimationFrame: (f) => { frame = f; },
  });
  return {
    heard, menu: window.__rommDesktop.ingame,
    pad: (id, down, node = "/dev/input/event9") => { ipc["romm:native-pad"](null, "button", { id, down, node, pad: "1:2" }); frame(); },
    setPads: (p) => { pads = p; }, tick: () => frame(),
    held: (on) => ipc["romm:pads-held"](null, on),
    tap(id) {
      for (const down of [true, false]) {
        ipc["romm:native-pad"](null, "button", { id, down, node: "/dev/input/event9", pad: "1:2" });
        frame();
      }
    },
  };
}

test("the first press after the menu counts, on a pad the browser doesn't know", () => {
  const p = preload();
  p.tick(); p.held(true); p.held(false); p.tick();
  p.tap(1);
  assert.deepEqual(p.heard, ["1+", "1-"]);
});

test("while buttons are being chosen the pads tell only that window", () => {
  const p = preload(), seen = [];
  p.tick(); p.pad(1, true); p.tick();
  const stop = p.menu.capture((held) => seen.push([...held].join("+")));
  assert.deepEqual(p.heard, ["1+", "1-"], "what was down is let go first");
  p.pad(1, false); p.pad(L3, true); p.pad(R3, true); p.pad(SELECT, true, "/dev/input/event10");
  p.pad(L3, false); p.pad(R3, false); p.pad(2, true);
  stop();
  p.pad(2, false); p.pad(L3, true); p.pad(L3, false);
  // One pad's buttons at a time; and the sticks never reach the UI.
  assert.deepEqual(seen, ["", "l3", "l3+r3", "l3+r3", "r3", "select", "b"]);
  assert.ok(!p.heard.includes("2+") && !p.heard.some((x) => x.startsWith("15")), p.heard.join());
  p.pad(2, true);
  assert.equal(p.heard.at(-1), "2+", "back to normal");
});

test("what is down before choosing starts is no part of it, until let go", () => {
  const p = preload(), seen = [];
  p.pad(7, true); p.pad(8, true);          // as a pad that says so for ever does
  p.menu.capture((held) => seen.push([...held].join("+")));
  p.pad(9, true); p.pad(8, false); p.pad(8, true);
  assert.deepEqual(seen, ["l1", "l1", "l1+r2"]);
});

test("a button still down when the pads come back is not a press", () => {
  const p = preload();
  const buttons = Array.from({ length: 17 }, () => ({ pressed: false, value: 0 }));
  p.setPads([{ id: "Pad (Vendor: 0001 Product: 0002)", connected: true, mapping: "standard", axes: [0, 0], buttons }]);
  p.tick(); p.held(true);
  buttons[0] = { pressed: true, value: 1 };
  p.tick(); p.held(false); p.tick();
  assert.deepEqual(p.heard, []);
});
