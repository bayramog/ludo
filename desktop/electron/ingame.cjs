// The in-game menu's window side: notice its buttons held while a game has the
// screen, put this window in front of it, and give the screen back.
//
// Coming to the front: GNOME and KDE both refuse focus() from behind a
// fullscreen game, and both accept a window that is shown anew. So: hide, show.
// It must not be minimized first, which comes back without focus. KDE animates a
// window that appears, though, so there KWin is asked to change over (kwin.cjs),
// and this is only for when that doesn't work.

const fs = require("fs");
const path = require("path");
const { spawn } = require("child_process");
const { PadReader } = require("./native-input.cjs");
const kwin = require("./kwin.cjs");

// native-input.cjs's buttons by the names the setting has (engine pad_combo.py).
const NAMES = { 1: "a", 2: "b", 3: "x", 4: "y", 5: "start", 6: "select", 7: "l2", 8: "r2",
  9: "l1", 10: "r1", 15: "l3", 16: "r3" };
const HOLD_MS = 900;
// How long KWin gets to change over before it is done the other way.
const KWIN_MS = 400;

// Fires `onHold` once per press-and-hold of the chosen buttons on one
// device. An empty choice never fires.
class ComboWatch {
  constructor(onHold, ms = HOLD_MS) {
    this.onHold = onHold;
    this.ms = ms;
    this.chosen = ["l3", "r3"];
    this.held = new Map();   // evdev node → Set of what is down
    this.timer = null;
  }
  choose(names) {
    this.chosen = Array.isArray(names) ? names : [];
    clearTimeout(this.timer);
    this.timer = null;       // counts from the next press
  }
  all() {
    return this.chosen.length > 1
      && [...this.held.values()].some((s) => this.chosen.every((n) => s.has(n)));
  }
  button(id, down, node) {
    const name = NAMES[id];
    if (!name) return;
    let s = this.held.get(node);
    if (!s) this.held.set(node, s = new Set());
    if (down) s.add(name); else s.delete(name);
    this.check();
  }
  gone(node) { this.held.delete(node); this.check(); }
  check() {
    if (this.all()) {
      if (!this.timer) this.timer = setTimeout(() => { if (this.all()) this.onHold(); }, this.ms);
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
  // `wm`: how to change over without hiding (kwin.cjs), null where there is no way.
  constructor({ getWin, python, listPads, emit, send, wm = kwin.isKde() ? kwin : null }) {
    this.getWin = getWin;
    this.wm = wm;
    this.turn = 0;             // the latest change of windows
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
    const anew = () => { win.hide(); win.show(); win.focus(); };
    // From these it changes shape on the way, or has no place behind the game.
    const plain = win.isMinimized() || !win.isVisible() || !win.isFullScreen();
    if (win.isMinimized()) win.restore();
    if (!win.isFullScreen()) win.setFullScreen(true);
    if (this.wm && !plain) this.change(this.wm.front, () => win.isFocused(), anew);
    else { this.turn++; anew(); }
    this.grab.start(Number(port) || 55355, this.listPads() || []);
  }
  // Back to the game. Hidden, not lowered: only that hands focus over.
  hide() {
    this.grab.release();
    this.up = false;
    const win = this.getWin();
    if (win) {
      if (this.wm) this.change(this.wm.under, () => !win.isFocused(), () => win.hide());
      else win.hide();
    }
    // The page looks for the game's end on these. Its own timers can't be
    // used: Chromium slows a hidden page's down to one a minute.
    this.untick();
    this.tick = setInterval(() => this.send("romm:ingame", "tick"), 1000);
  }
  // Ask the window manager; when it isn't `done` in time, `otherwise`.
  change(ask, done, otherwise) {
    const turn = ++this.turn;
    const end = Date.now() + KWIN_MS;
    const look = () => {
      const win = this.getWin();
      if (turn !== this.turn || !win || win.isDestroyed?.() || done()) return;
      if (Date.now() < end) { setTimeout(look, 20); return; }
      console.error("[ingame] KWin was too slow to change windows");
      otherwise();
    };
    ask().then(look, (e) => {
      console.error("[ingame] KWin didn't change windows:", e.message);
      if (turn === this.turn && this.getWin()) otherwise();
    });
  }
  untick() { clearInterval(this.tick); this.tick = null; }
  // The game is over: this window is what the player should be looking at.
  back() {
    this.grab.release();
    this.untick();
    this.turn++;
    const win = this.getWin();
    const moved = this.moved;
    this.up = this.moved = false;
    if (!win || !moved) return;
    if (!win.isVisible()) { win.show(); win.focus(); }
    else if (this.wm) this.change(this.wm.alone, () => win.isFocused(), () => win.focus());
    if (!this.wasFullscreen) win.setFullScreen(false);
  }
  stop() { this.combo.stop(); this.grab.release(); this.untick(); }
}

module.exports = { ComboWatch, PadGrab, InGameWindow, HOLD_MS };
