import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const preload = readFileSync(new URL("../electron/preload.cjs", import.meta.url), "utf8");

function bridge() {
  const events = new Map(), domEvents = new Map(), ipc = new Map();
  const calls = [];
  let nextFrame;
  const state = { focused: true, hidden: false, pads: [] };
  const window = {
    addEventListener: (name, fn) => events.set(name, fn),
    __rommGamepad: {
      button: (id, down) => calls.push(["button", id, down]),
      direction: (dir) => calls.push(["direction", dir]),
      cancel: () => calls.push(["cancel"]),
    },
  };
  runInNewContext(preload, {
    window,
    process: { platform: "linux" },
    document: {
      readyState: "complete",
      hasFocus: () => state.focused,
      get hidden() { return state.hidden; },
      addEventListener: (name, fn) => domEvents.set(name, fn),
    },
    navigator: { getGamepads: () => state.pads },
    performance: { now: () => 1000 },
    requestAnimationFrame: (fn) => { nextFrame = fn; },
    require: () => ({ ipcRenderer: {
      on: (name, fn) => ipc.set(name, fn),
      sendSync: () => null,
    } }),
  });
  return {
    state, calls,
    frame: () => nextFrame(),
    event: (name) => (events.get(name) ?? domEvents.get(name))(),
    native: (kind, payload) => ipc.get("romm:native-pad")({}, kind, payload),
  };
}

function pad(indices = [], axes = [0, 0], extra = {}) {
  return {
    id: "Xbox", connected: true, mapping: "standard", axes,
    buttons: Array.from({ length: 16 }, (_, i) => ({ pressed: indices.includes(i), value: indices.includes(i) ? 1 : 0 })),
    ...extra,
  };
}

test("hotplug accepts a standard pad after startup; disconnect cancels without a release", () => {
  const b = bridge();
  b.frame();
  b.state.pads = [null, pad([0, 13])];
  b.event("gamepadconnected");
  b.frame();
  assert.deepEqual(b.calls, [["button", 1, true], ["direction", "down"]]);
  b.state.pads = [];
  b.event("gamepaddisconnected");
  b.frame();
  assert.deepEqual(b.calls.at(-1), ["cancel"]);
  assert.ok(!b.calls.some((c) => c[0] === "button" && c[2] === false));
  b.state.pads = [pad()];
  b.frame();
  b.state.pads = [pad([0])];
  b.frame();
  b.state.pads = [pad()];
  b.frame();
  assert.deepEqual(b.calls.slice(-2), [["button", 1, true], ["button", 1, false]]);
});

for (const interruption of ["blur", "visibilitychange"]) {
  test(`${interruption} cancels immediately, blocks held inputs until neutral, then accepts a new tap`, () => {
    const b = bridge();
    b.state.pads = [pad([0, 13])];
    b.frame();
    b.state.focused = false;
    b.state.hidden = interruption === "visibilitychange";
    b.event(interruption);
    assert.deepEqual(b.calls.at(-1), ["cancel"]);
    b.frame();
    b.state.focused = true;
    b.state.hidden = false;
    b.state.pads = [pad([0, 15])]; // stick/d-pad changes before neutral
    b.frame();
    b.state.pads = [pad()];
    b.frame();
    assert.ok(!b.calls.some((c) => c[0] === "button" && c[2] === false));
    assert.ok(!b.calls.some((c) => c[0] === "direction" && c[1] === "right"));
    b.state.pads = [pad([0])];
    b.frame();
    b.state.pads = [pad()];
    b.frame();
    assert.deepEqual(b.calls.slice(-2), [["button", 1, true], ["button", 1, false]]);
  });
}

test("nonstandard mappings are not interpreted as Xbox buttons", () => {
  const b = bridge();
  b.state.pads = [pad([0, 13], [1, 1], { mapping: "" })];
  b.frame();
  assert.deepEqual(b.calls, []);
});

test("a missing poll snapshot cancels even before the disconnect event arrives", () => {
  const b = bridge();
  b.state.pads = [pad([0, 13])];
  b.frame();
  b.state.pads = [];
  b.frame();
  assert.deepEqual(b.calls, [["button", 1, true], ["direction", "down"], ["cancel"]]);
});

test("Linux native duplicates merge, and removing a held node cancels rather than activates", () => {
  const b = bridge();
  const payload = { id: 1, down: true, node: "/dev/input/event1" };
  b.native("button", payload);
  b.native("button", { ...payload, node: "/dev/input/event2" });
  assert.deepEqual(b.calls, [["button", 1, true]]);
  b.native("gone", { node: payload.node });
  b.native("button", { ...payload, down: false, node: "/dev/input/event2" });
  assert.deepEqual(b.calls, [["button", 1, true], ["cancel"]]);
});
