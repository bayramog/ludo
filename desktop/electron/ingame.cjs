// The in-game menu's window side: notice Select + Start held while a game has
// the screen, put this window in front of it, and give the screen back.
//
// Coming to the front: GNOME and KDE both refuse focus() from behind a
// fullscreen game, and both accept a window that is shown anew. So: hide, show.
// It must not be minimized first, which comes back without focus.

const fs = require("fs");
const path = require("path");
const { spawn } = require("child_process");
const { PadReader } = require("./native-input.cjs");

const START = 5, SELECT = 6;
const HOLD_MS = 900;

// Fires `onHold` once per press-and-hold of Select + Start on one device.
class ComboWatch {
  constructor(onHold, ms = HOLD_MS) {
    this.onHold = onHold;
    this.ms = ms;
    this.held = new Map();   // evdev node → Set of the two
    this.timer = null;
  }
  both() { return [...this.held.values()].some((s) => s.size === 2); }
  button(id, down, node) {
    if (id !== START && id !== SELECT) return;
    let s = this.held.get(node);
    if (!s) this.held.set(node, s = new Set());
    if (down) s.add(id); else s.delete(id);
    this.check();
  }
  gone(node) { this.held.delete(node); this.check(); }
  check() {
    if (this.both()) {
      if (!this.timer) this.timer = setTimeout(() => { if (this.both()) this.onHold(); }, this.ms);
    } else if (this.timer) {
      clearTimeout(this.timer);
      this.timer = null;
    }
  }
  stop() { clearTimeout(this.timer); this.timer = null; this.held.clear(); }
}

// Exclusive hold on the pads through pad-grab.py; its events come back here and
// go to `emit` like any other pad's. Node has no ioctl, hence the helper.
class PadGrab {
  constructor(python, emit, onHeld) {
    this.python = python;
    this.emit = emit;
    this.onHeld = onHeld;
    this.child = null;
  }
  start(port, pads) {
    if (this.child || !this.python) return;
    const source = fs.readFileSync(path.join(__dirname, "pad-grab.py"), "utf8");
    const nodes = pads.map((p) => p.eventNode).filter(Boolean);
    const child = spawn(this.python, ["-I", "-c", source, String(port), ...nodes],
      { stdio: ["pipe", "pipe", "inherit"] });
    this.child = child;
    child.on("error", (e) => { console.error("[ingame] pads not held:", e.message); this.child = null; });
    child.on("exit", () => { if (this.child === child) this.child = null; });
    child.stdin.on("error", () => { /* it went first */ });
    const readers = nodes.map((node) => {
      const key = pads.find((p) => p.eventNode === node).key;
      // Named apart from the ordinary reader's copy of this device.
      const name = `held:${node}`;
      return PadReader.fed(name, {
        button: (id, down) => this.emit.button(id, down, name),
        direction: (dir) => this.emit.direction(dir, name),
        gone: () => this.emit.gone(name),
      }, this.python, key, node);
    });
    let rest = Buffer.alloc(0);
    child.stdout.on("data", (chunk) => {
      rest = Buffer.concat([rest, chunk]);
      while (rest.length >= 28) {
        const r = readers[rest.readUInt32LE(0)];
        if (r) {
          r.handle(rest.readUInt16LE(20), rest.readUInt16LE(22), rest.readInt32LE(24));
          r.updateDirection();
        } else this.onHeld(true);
        rest = rest.subarray(28);
      }
    });
    child.on("close", () => { for (const r of readers) r.close(); this.onHeld(false); });
  }
  release() {
    try { this.child?.stdin.end("release"); } catch { /* it went first */ }
  }
}

class InGameWindow {
  // `getWin` → the window; `python` and `listPads` for holding the pads;
  // `send(kind, payload)` reaches the page.
  constructor({ getWin, python, listPads, emit, send }) {
    this.getWin = getWin;
    this.listPads = listPads;
    this.send = send;
    this.up = false;
    this.moved = false;        // not as the player left it, until back()
    this.wasFullscreen = true;
    this.tick = null;
    this.combo = new ComboWatch(() => {
      const win = getWin();
      // With this window focused the pad is already Ludo's.
      if (win && !this.up && !win.isFocused()) send("romm:ingame", "combo");
    });
    this.grab = new PadGrab(python, emit, (held) => send("romm:pads-held", held));
  }
  show(port) {
    const win = this.getWin();
    if (!win) return;
    this.untick();
    if (!this.moved) this.wasFullscreen = win.isFullScreen();
    this.up = this.moved = true;
    if (win.isMinimized()) win.restore();
    if (!win.isFullScreen()) win.setFullScreen(true);
    win.hide();
    win.show();
    win.focus();
    this.grab.start(Number(port) || 55355, this.listPads() || []);
  }
  // Back to the game. Hidden, not lowered: only that hands focus over.
  hide() {
    this.grab.release();
    this.up = false;
    const win = this.getWin();
    if (win) win.hide();
    // The page looks for the game's end on these. Its own timers can't be
    // used: Chromium slows a hidden page's down to one a minute.
    this.untick();
    this.tick = setInterval(() => this.send("romm:ingame", "tick"), 1000);
  }
  untick() { clearInterval(this.tick); this.tick = null; }
  // The game is over: this window is what the player should be looking at.
  back() {
    this.grab.release();
    this.untick();
    const win = this.getWin();
    const moved = this.moved;
    this.up = this.moved = false;
    if (!win || !moved) return;
    if (!win.isVisible()) { win.show(); win.focus(); }
    if (!this.wasFullscreen) win.setFullScreen(false);
  }
  stop() { this.combo.stop(); this.grab.release(); this.untick(); }
}

module.exports = { ComboWatch, PadGrab, InGameWindow, HOLD_MS };
