// Ludo — Electron desktop shell. Linux AppImages and Windows x64 packages.
// Windows backend lifecycle has native CI fixtures, not device acceptance.
//
// Replaces an earlier GTK3/WebKit2GTK shell. Spawn the
// existing Python backend (backend/server.py) on a free localhost port at launch,
// load a BrowserWindow at it. Windows defaults to tray residency, optionally
// stopping on window close; Linux always stops on window close.
//
// Two deliberate departures from that GTK shell:
//   • Gamepad input uses Chromium's native Gamepad API (see preload.js), not the
//     libmanette bridge — that native workaround existed only for a WebKitGTK
//     Bluetooth-pad bug that Chromium doesn't share.
//   • No __NV_DISABLE_EXPLICIT_SYNC: that's a WebKitGTK/NVIDIA-Wayland bug and
//     doesn't apply to Electron's Chromium renderer.

const { app, BrowserWindow, dialog, ipcMain, protocol, net: enet, Tray, Menu, powerMonitor } = require("electron");
const { spawn } = require("child_process");
const net = require("net");
const path = require("path");
const fs = require("fs");
const { listNativePads } = require("./native-pads.cjs");
const { startNativeInput } = require("./native-input.cjs");
const { backendEnv } = require("./backend-env.cjs");
const { loginSettings } = require("./login-settings.cjs");

// --profile=<name or id> opens that profile whatever Steam account launched us
// (romm_sync_engine.profiles). The backend reads it as LUDO_PROFILE.
{
  const arg = process.argv.find((a) => a.startsWith("--profile="));
  if (arg) process.env.LUDO_PROFILE = arg.slice("--profile=".length);
}

// The name Electron reports for itself — window titles it derives, the shell's
// window list, notifications. It comes from the packaged package.json, and
// electron-builder writes only `name` there ("ludo-desktop"); `productName`,
// which is what we'd want, stays behind in the source manifest as build config.
// So without this the app introduces itself as "ludo-desktop".
//
// setName also moves userData (~/.config/<name>), which is where Chromium keeps
// this app's cookies and localStorage — renaming it would silently strand every
// existing install's stored UI state. Pin the path to what it resolved to before
// the rename so only the display name changes.
const userDataPath = app.getPath("userData");
app.setName("Ludo");
app.setPath("userData", userDataPath);

// ── GPU / compositing (Linux) ────────────────────────────────────────────────
//
// Chromium (and so Steam Big Picture, which is CEF) performs badly on Linux when
// its GPU process fails to initialize: it either drops to the software
// rasterizer or renders through XWayland, where a hardcoded 60Hz vsync path
// stutters. On a Wayland session we ask Ozone to run NATIVELY on Wayland
// (`auto` = Wayland when in a Wayland session, X11 otherwise), which restores
// GPU compositing and proper frame pacing instead of the XWayland fallback.
// Opt out with ROMM_OZONE=0 (or force a backend, e.g. ROMM_OZONE=x11) if a
// specific driver misbehaves.
if (process.platform === "linux") {
  const ozone = process.env.ROMM_OZONE ?? "auto";
  if (ozone && !["0", "false", "no"].includes(ozone.toLowerCase())) {
    app.commandLine.appendSwitch("ozone-platform-hint", ozone);
    app.commandLine.appendSwitch("enable-features", "WaylandWindowDecorations");
  }

  // A desktop's shell doesn't take the window's icon from BrowserWindow's `icon`
  // on Wayland — it identifies the window by its app_id (WM_CLASS on X11), looks
  // up the .desktop entry that claims that id, and draws *that* entry's Icon.
  // Chromium derives the id from the executable name, which electron-builder
  // takes from package.json's `name` ("ludo-desktop"), while the entry it
  // generates advertises StartupWMClass from `productName` ("Ludo"). Nothing
  // claims "ludo-desktop", so GNOME finds no entry and falls back to a generic
  // icon in the dock and Alt-Tab — even though the entry in the app grid, which
  // is read straight off the file, looks correct.
  //
  // Pin the id to the name the entry already advertises rather than the other
  // way round: exported entries are copies sitting in users' home directories
  // that we can't retroactively edit, so the shipped binary has to match them.
  app.commandLine.appendSwitch("class", "Ludo");
}

// Chromium blocks audio until the document has been "activated" by a real
// click/keypress. The UI's navigation sounds are triggered by the CONTROLLER,
// which is injected programmatically and never counts as activation — so on a
// pad-only session the app would stay mute forever. This is a kiosk-style app
// the user launched deliberately, not a web page that might autoplay an ad.
app.commandLine.appendSwitch("autoplay-policy", "no-user-gesture-required");

// ── Stable app origin ────────────────────────────────────────────────────────
//
// The backend binds a random free port each launch, so loading it directly gives
// the page a different origin every time (http://127.0.0.1:<random>) — and
// localStorage/sessionStorage/IndexedDB are keyed by origin. Every launch
// therefore started with empty web storage, which silently defeated all the
// renderer's caches (the account-identity pill, platform icons, the browse
// lists): they wrote to a bucket nothing would ever read again.
//
// So the window loads `ludo://app/` instead, and this scheme proxies every
// request through to whatever port the backend actually got. The origin is now
// constant across launches, web storage persists, and the renderer needs no
// changes — its requests are all same-origin relative paths (/api/…).
const APP_SCHEME = "ludo";
const APP_ORIGIN = `${APP_SCHEME}://app`;
// Must be declared before `ready`. `standard` is what makes it a real origin
// (and makes relative URLs and history.pushState resolve); the rest let fetch,
// XHR and streamed media work as they do over http.
protocol.registerSchemesAsPrivileged([
  {
    scheme: APP_SCHEME,
    privileges: { standard: true, secure: true, supportFetchAPI: true, stream: true, corsEnabled: true },
  },
]);

// Point the scheme at the live backend. Called once the port is known.
function registerAppScheme(host, port) {
  protocol.handle(APP_SCHEME, async (request) => {
    const src = new URL(request.url);
    const target = `http://${host}:${port}${src.pathname}${src.search}`;
    // Forward only the headers the backend cares about. Passing the request's own
    // headers wholesale fails: they carry ludo:// values (Referer, Origin) that
    // Chromium's network stack rejects on an http request, and every subresource
    // came back ERR_FAILED.
    const headers = {};
    for (const name of ["accept", "accept-language", "content-type", "range", "cache-control"]) {
      const v = request.headers.get(name);
      if (v) headers[name] = v;
    }
    const init = { method: request.method, headers, redirect: "follow" };
    if (request.body) {
      init.body = request.body;
      // Required when a request body is a stream, which it always is here.
      init.duplex = "half";
    }
    try {
      return await enet.fetch(target, init);
    } catch (err) {
      // The backend died or hasn't finished binding. A 502 surfaces as a failed
      // fetch in the renderer (which already handles RPC failures) instead of a
      // silently hanging request.
      console.error(`[proxy] ${request.method} ${src.pathname} failed:`, err);
      return new Response("backend unavailable", { status: 502 });
    }
  });
}

const DESKTOP_DIR = path.resolve(__dirname, "..");

// Packaged builds carry their own interpreter and a mirror of the repo layout
// under resources/ (see tools/prepare-runtime.sh). From source we use the tree
// we are sitting in. Everything below branches on this one flag.
const PACKAGED = app.isPackaged;
const RES = process.resourcesPath || "";
const SRC_ROOT = PACKAGED ? path.join(RES, "app-src", "desktop") : DESKTOP_DIR;
const SERVER_PY = path.join(SRC_ROOT, "backend", "server.py");

// Window icon. This is separate from the AppImage's icon (build.linux.icon in
// package.json, which feeds the .desktop entry): the desktop entry is what most
// launchers read, but some Wayland/X11 setups take the icon from the window
// itself rather than matching StartupWMClass, and would otherwise fall back to
// Electron's stock logo. Both point at the same file — electron-builder copies
// it to resources/icon.png via extraResources.
const ICON = PACKAGED
  ? path.join(RES, "icon.png")
  : path.join(DESKTOP_DIR, "..", "assets", "icons", "romm_icon.png");

// The plugin UI is authored against the Deck's fixed 1280x800 gamepad viewport,
// where SteamOS scales the whole design to the screen. We reproduce that by
// zooming the page so the 800px design height fills the window height.
const DESIGN_HEIGHT = 800;
const MIN_ZOOM = 0.5;

let backend = null; // the Python child process
let stopping = null; // shared by profile switch and quit
let quitting = false;
let win = null;
let keepRunningInTray = true;
let tray = null;
let sessionWindow = null;
let pendingOpen = false;
let stopNativeInput = null; // teardown for the kernel pad reader (native-input.cjs)

// ── Backend lifecycle ────────────────────────────────────────────────────────

// Grab an ephemeral port from the OS and hand it back: bind port 0, read what
// the kernel assigned, close. Tiny TOCTOU window, but on loopback with a random
// high port a collision is vanishingly unlikely and a failed bind is loud, not
// silent.
function freePort(host = "127.0.0.1") {
  return new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.on("error", reject);
    srv.listen(0, host, () => {
      const { port } = srv.address();
      srv.close(() => resolve(port));
    });
  });
}

// Locate the Python interpreter. A packaged build must never fall back to the
// user's system Python: it would be missing the engine and the backend deps,
// and would fail confusingly at import time rather than here.
//
// Unpackaged Windows must also refuse the Microsoft Store alias: a 0-byte
// WindowsApps\python.exe on PATH, which `python` often resolves to. Spawning
// it looks like a successful start, then the backend exits immediately with
// "Backend exited before listening" and no useful cause.
function isUsableWindowsPython(candidate) {
  if (!candidate || typeof candidate !== "string") return false;
  const normalized = path.win32.normalize(candidate).toLowerCase();
  if (normalized.split(/[\\/]/).includes("windowsapps")) return false;
  if (!fs.existsSync(candidate)) return false;
  if (typeof fs.statSync !== "function") return true;
  try {
    const st = fs.statSync(candidate);
    if (typeof st.isFile === "function" && !st.isFile()) return false;
    if (st.size === 0) return false;
  } catch {
    return false;
  }
  return true;
}

function windowsPythonCandidates() {
  const pf = process.env.ProgramFiles || "C:\\Program Files";
  const pf86 = process.env["ProgramFiles(x86)"] || "C:\\Program Files (x86)";
  const local = process.env.LOCALAPPDATA
    || (process.env.USERPROFILE && path.win32.join(process.env.USERPROFILE, "AppData", "Local"))
    || "";
  const versions = ["Python313", "Python312", "Python311", "Python310", "Python39"];
  const out = [];
  // Sidecar copies used by unpackaged test checkouts (repo/tools/python, or
  // <checkout>/tools/python next to src/desktop — the Xbox Ally layout).
  out.push(path.join(DESKTOP_DIR, "..", "tools", "python", "python.exe"));
  out.push(path.join(DESKTOP_DIR, "..", "..", "tools", "python", "python.exe"));
  for (const ver of versions) {
    out.push(path.win32.join(pf, ver, "python.exe"));
    out.push(path.win32.join(pf86, ver, "python.exe"));
    if (local) out.push(path.win32.join(local, "Programs", "Python", ver, "python.exe"));
  }
  for (const dir of (process.env.PATH || "").split(path.delimiter)) {
    if (!dir) continue;
    out.push(path.win32.join(dir, "python.exe"));
  }
  return out;
}

function pythonExe() {
  const windows = process.platform === "win32";
  const requested = process.env.ROMM_PYTHON;
  if (requested && (!PACKAGED || !windows)) {
    if (!windows || isUsableWindowsPython(requested)) return requested;
    throw new Error(
      `ROMM_PYTHON points at ${requested}, which is not a usable Python `
      + "interpreter (the Windows `python` command is often a 0-byte Microsoft "
      + "Store placeholder under WindowsApps). Set ROMM_PYTHON to a real "
      + "python.exe, or unset it and install Python 3 from python.org.");
  }

  if (PACKAGED) {
    const bundled = windows
      ? path.join(RES, "python", "python.exe")
      : path.join(RES, "python", "bin", "python3");
    if (fs.existsSync(bundled)) return bundled;
    throw new Error(
      `Bundled Python runtime missing at ${bundled}. The build is incomplete.`);
  }

  for (const root of [DESKTOP_DIR, path.dirname(DESKTOP_DIR)]) {
    const venv = windows
      ? path.join(root, ".venv", "Scripts", "python.exe")
      : path.join(root, ".venv", "bin", "python");
    if (windows ? isUsableWindowsPython(venv) : fs.existsSync(venv)) return venv;
  }
  if (!windows) return "python3";
  for (const candidate of windowsPythonCandidates()) {
    if (isUsableWindowsPython(candidate)) return candidate;
  }
  throw new Error(
    "No usable Python interpreter was found. On Windows the `python` command "
    + "is often a Microsoft Store placeholder (a 0-byte WindowsApps\\python.exe) "
    + "that cannot start the Ludo backend.\n\n"
    + "Install Python 3 from https://www.python.org/downloads/windows/ and tick "
    + '"Add python.exe to PATH", or create a virtual environment at '
    + "desktop\\.venv, or set ROMM_PYTHON to a real python.exe.");
}

// Mirroring the backend's output is a convenience for terminal launches. When
// the app is started from a desktop entry or a file manager, stdout is a pipe
// with no reader: it closes, the write throws EPIPE, and an uncaught exception
// in the main process takes the whole app down. Logging is never worth
// crashing over, so failures here are swallowed.
function mirror(stream, text) {
  try { if (!stream.writableNeedDrain) stream.write(text); } catch { /* no reader; drop it */ }
}

// write() can also surface EPIPE asynchronously, which bypasses the try/catch
// above and would reach the uncaught-exception handler.
for (const stream of [process.stdout, process.stderr]) {
  stream.on("error", (err) => {
    if (err && (err.code === "EPIPE" || err.code === "ERR_STREAM_DESTROYED")) return;
    console.error("stdio error:", err);
  });
}

// Start backend/server.py on `host:port` and resolve once it announces it's
// listening. server.serve() announces readiness only after the engine is ready, so
// the "[server] listening" line means the URL is loadable.
function startBackend(host, port) {
  const windows = process.platform === "win32";
  const env = backendEnv(process.env, host, port, PACKAGED, process.platform);
  const child = spawn(pythonExe(), windows ? ["-B", SERVER_PY] : [SERVER_PY], {
    env, windowsHide: windows,
    stdio: [windows ? "pipe" : "ignore", "pipe", "pipe"],
  });
  backend = child;
  child.stdin?.on("error", err => {
    if (err.code !== "EPIPE" && err.code !== "ECONNRESET") console.error("[backend] stdin:", err);
  });

  return new Promise((resolve, reject) => {
    let ready = false;
    let exited = false;
    let failed = false;
    let tail = "";
    let line = "";
    const banner = `[server] listening on http://${host}:${port}`;
    const timeout = setTimeout(() => {
      failed = true;
      reject(new Error(`Backend startup timed out at ${host}:${port}.\n${tail}`));
    }, 75000);
    child.stdout.setEncoding("utf8");
    child.stderr.setEncoding("utf8");
    child.stdout.on("data", text => {
      mirror(process.stdout, text);
      if (ready || exited || failed || backend !== child) return;
      const lines = (line + text).split("\n");
      line = lines.pop().slice(-banner.length - 1);
      if (lines.some(s => s.trimEnd() === banner)) {
        clearTimeout(timeout);
        ready = true;
        resolve();
      }
    });
    child.stderr.on("data", text => {
      mirror(process.stderr, text);
      tail = (tail + text).slice(-4096);
    });
    child.once("error", err => {
      clearTimeout(timeout);
      failed = true;
      reject(err);
    });
    child.once("exit", (code, signal) => {
      exited = true;
      if (backend !== child) return;
      backend = null;
      if (ready) backendFailure(new Error(`Backend exited unexpectedly (${signal ?? code}).\n${tail.trim()}`));
    });
    // close follows the last stderr bytes, including Python's bind/import error.
    child.once("close", (code, signal) => {
      clearTimeout(timeout);
      if (backend === child) backend = null;
      if (!ready) reject(new Error(`Backend exited before listening on ${host}:${port} (${signal ?? code}).\n${tail.trim()}`));
    });
  });
}

function stopBackend() {
  if (stopping) return stopping;
  if (!backend) return Promise.resolve();
  const child = backend;
  backend = null;
  const windows = process.platform === "win32";
  stopping = new Promise((resolve, reject) => {
    if (!child.pid || child.exitCode !== null || child.signalCode !== null) return resolve();
    const grace = windows ? 11000 : 3000;
    let force;
    let deadline;
    const finish = error => {
      clearTimeout(force);
      clearTimeout(deadline);
      child.removeListener("exit", onExit);
      child.removeListener("error", onError);
      if (error) reject(error);
      else resolve();
    };
    const onExit = () => finish();
    const onError = error => console.error("[backend] stop:", error);
    child.once("exit", onExit);
    child.once("error", onError);
    force = setTimeout(() => {
      try {
        if (!child.kill("SIGKILL")) console.error("[backend] forced stop signal was not delivered");
      } catch (err) {
        console.error("[backend] forced stop:", err);
      }
    }, grace);
    deadline = setTimeout(() => finish(new Error("Backend did not exit after forced stop")), grace + 2000);
    try {
      if (windows) child.stdin.end("Q");
      else child.kill("SIGINT");
    } catch (err) {
      console.error("[backend] graceful stop:", err);
    }
  }).finally(() => { stopping = null; });
  return stopping;
}

function backendFailure(error) {
  console.error("[electron] backend failed:", error);
  if (!quitting) dialog.showErrorBox("Ludo backend", error.message || String(error));
  app.quit();
}

// Where the backend listens, kept so a profile switch can start a new one on
// the same address (the ludo:// proxy and the page both point at it).
let backendAddr = null;
// The page the window first opened, which a profile switch returns to: the
// new profile starts from the front of the app, not from wherever the last
// one was (a signed-out profile's setup wizard, a game page it may not have).
let appUrl = null;

// ── Window ───────────────────────────────────────────────────────────────────

// Zoom so the 800px design height fills the
// actual content height, re-applied on every resize/(un)fullscreen/monitor move.
function applyZoom() {
  if (!win) return;
  const [, height] = win.getContentSize();
  const zoom = Math.max(MIN_ZOOM, height / DESIGN_HEIGHT);
  win.webContents.setZoomFactor(zoom);
}

// Chromium does not fail loudly when it cannot reach the GPU — it falls back to
// the SwiftShader software rasterizer and carries on, correct and slow. On a
// high-DPI display that is the difference between ~175fps and a UI that feels
// broken, with nothing in the log to say why.
//
// The fallback that prompted this: running inside a distrobox/toolbox container
// on an NVIDIA host. `/dev/dri` is passed through, but NVIDIA's GL/EGL lives in
// proprietary userspace libs that must version-match the host kernel module, and
// those are absent unless the box was created with `--nvidia`. Mesa has no such
// split — the driver ships in the image and needs only the device node — so the
// same container is perfectly fast on AMD, which makes the failure look like an
// app bug rather than a missing driver. Launching from the host fixes it; see
// desktop/README.md.
//
// Must run after a BrowserWindow exists: with no window there is no compositing
// surface, the GPU process never initializes, and every feature reads as
// software even on a healthy host.
function warnIfSoftwareRendering() {
  // A frame has to be composited before the status is meaningful, and that
  // cannot happen synchronously from window construction.
  setTimeout(() => {
    try {
      const status = app.getGPUFeatureStatus() || {};
      if (!String(status.gpu_compositing || "").startsWith("disabled_software")) return;
      console.warn(
        "[gpu] SOFTWARE RENDERING — no GPU acceleration. The UI will be slow.\n" +
        "[gpu]   gpu_compositing=" + status.gpu_compositing +
        "  rasterization=" + status.rasterization + "  webgl=" + status.webgl + "\n" +
        "[gpu]   On Linux this usually means the app was launched inside a\n" +
        "[gpu]   container without the host's GPU userspace drivers. Run it from\n" +
        "[gpu]   the host instead (see desktop/README.md)."
      );
    } catch (err) {
      console.warn("[gpu] could not read GPU feature status:", err.message);
    }
  }, 3000);
}

function createWindow(url, fullscreen) {
  win = new BrowserWindow({
    width: 1280,
    height: 800,
    title: "Ludo",
    icon: ICON,
    backgroundColor: "#07070f",
    fullscreen,
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      // The page and preload share one world so the gamepad poller can call the
      // window.__rommGamepad API the app installs. This is a local, first-party
      // bundle over loopback — no remote content — so it's a safe trade.
      contextIsolation: false,
      nodeIntegration: false,
      // setZoomFactor must not be clamped/undone by pinch or Ctrl+wheel.
      zoomFactor: 1,
    },
  });

  win.setMenuBarVisibility(false);
  if (process.platform === "win32") handleSessionEnd(win);

  warnIfSoftwareRendering();

  // Keep zoom tracking the height. setZoomFactor only sticks once a document is
  // committed, so (re)apply on load and on every resize.
  win.webContents.on("did-finish-load", applyZoom);
  win.on("resize", applyZoom);
  win.on("enter-full-screen", applyZoom);
  win.on("leave-full-screen", applyZoom);
  // A window manager that maximises the window (or re-maximises it when the
  // display mode changes) reports that as maximize, not always as resize.
  win.on("maximize", applyZoom);
  win.on("unmaximize", applyZoom);

  // F11 toggles fullscreen. before-input-event fires
  // ahead of the renderer, so anything preventDefault'd here never reaches the
  // UI; Escape is the UI's back/cancel key, so the window must not claim it.
  win.webContents.on("before-input-event", (event, input) => {
    if (input.type !== "keyDown") return;
    if (input.key === "F11") {
      win.setFullScreen(!win.isFullScreen());
      event.preventDefault();
    }
  });

  // Kernel-level pad reading, for controllers Chromium refuses to expose to the
  // renderer (see native-input.cjs — a pad switched on after launch never reaches
  // navigator.getGamepads()). preload.cjs MERGES these with Chromium's own poll by
  // union instead of picking a winner, so a pad both paths can see still produces
  // a single press, and a pad only one path can see still works.
  //
  // Focus gating lives in the renderer, not here: preload.cjs already drops input
  // while the window is unfocused (a running game owns the pad) and, crucially,
  // releases everything it had held when focus goes — a button that happens to be
  // down at that moment would otherwise stay stuck down forever.
  // The interpreter is passed in so the reader can ask the kernel for each pad's
  // real axis range (EVIOCGABS — see native-input.cjs); pythonExe() throws on an
  // incomplete packaged build, and a missing range only costs us its fallback
  // guess, so a failure here must not take the whole window down with it.
  let padPython = null;
  try { padPython = pythonExe(); } catch { /* fall back to the guesses */ }
  stopNativeInput = startNativeInput({
    button(id, down, node, pad) { sendPadEvent(win, "button", { id, down, node, pad }); },
    direction(dir, node, pad) { sendPadEvent(win, "direction", { dir, node, pad }); },
    gone(node, pad) { sendPadEvent(win, "gone", { node, pad }); },
  }, padPython);
  win.on("closed", () => {
    win = null;
    if (stopNativeInput) { stopNativeInput(); stopNativeInput = null; }
    if (process.platform === "win32" && !keepRunningInTray && !quitting) app.quit();
  });
  win.loadURL(url);
}

function handleSessionEnd(window) {
  window.on("query-session-end", event => {
    event.preventDefault();
    app.quit();
  });
  window.on("session-end", () => app.quit());
}

function openWindow() {
  if (quitting) return;
  if (!appUrl) { pendingOpen = true; return; }
  if (!win || win.isDestroyed()) createWindow(appUrl, false);
  if (win.isMinimized()) win.restore();
  win.show();
  win.focus();
}

function createTray() {
  tray = new Tray(ICON);
  tray.setToolTip("Ludo");
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: "Open", click: openWindow },
    { label: "Quit", click: () => app.quit() },
  ]));
  tray.on("double-click", openWindow);
}

function createSessionWindow() {
  // Windows session-end events are window messages. Keep a hidden receiver
  // with no app UI loaded after the last UI window has been destroyed.
  sessionWindow = new BrowserWindow({ show: false, skipTaskbar: true, width: 1, height: 1 });
  handleSessionEnd(sessionWindow);
}

function sendPadEvent(target, kind, payload) {
  if (!target || target.isDestroyed()) return;
  try { target.webContents.send("romm:native-pad", kind, payload); }
  catch { /* renderer went away mid-send */ }
}

// ── Boot ─────────────────────────────────────────────────────────────────────

// ── Launcher entry upkeep ────────────────────────────────────────────────────

/** Refresh the exported .desktop entry this AppImage was launched from.
 *
 * AppImage managers (Gear Lever, AppImageLauncher, `--install` style scripts)
 * copy the image's internal .desktop into ~/.local/share/applications and
 * extract its icon alongside, both at install time. They never look at the file
 * again — but the in-app updater swaps the image underneath them, so the entry
 * keeps advertising the version and icon of whatever was installed originally.
 * Gear Lever's own config stores only the file path, so the .desktop is the one
 * place its version display comes from.
 *
 * Doing this at startup rather than in apply_appimage_update is deliberate: the
 * process applying an update is the OLD build, and would have to dig the new
 * version and icon out of a file it has not run yet. Here they are simply ours.
 *
 * Conservative by construction — it only rewrites entries that already point at
 * our own $APPIMAGE and were exported by a manager (they carry X-AppImage-*
 * keys), and only ever touches those keys. Every failure is silent: a launcher
 * showing a stale version is a blemish, not a reason to disturb a working start.
 */
function syncLauncherEntry() {
  try {
    const appImage = process.env.APPIMAGE;
    if (!appImage) return; // running from source, or an unpacked build

    const appsDir = path.join(app.getPath("home"), ".local", "share", "applications");
    if (!fs.existsSync(appsDir)) return;

    // Managers record the path they installed from, which can spell the same
    // file differently than the runtime reports it — /home vs /var/home on an
    // ostree system like this one. Compare resolved paths, not strings.
    const real = (p) => { try { return fs.realpathSync(p); } catch { return p; } };
    const target = real(appImage);
    const version = app.getVersion();

    for (const name of fs.readdirSync(appsDir)) {
      if (!name.endsWith(".desktop")) continue;
      const entryPath = path.join(appsDir, name);
      let text;
      try { text = fs.readFileSync(entryPath, "utf8"); } catch { continue; }

      // Must be a manager's export of *this* image. The X-AppImage-Version key
      // is what marks it as managed; without it this is somebody else's
      // launcher that merely mentions the path, and not ours to rewrite.
      if (!/^X-AppImage-Version=/m.test(text)) continue;
      const exec = text.match(/^(?:Exec|TryExec)=.*$/gm) || [];
      if (!exec.some((line) => line.includes(appImage) || line.includes(target))) continue;

      let out = text.replace(/^X-AppImage-Version=.*$/m, `X-AppImage-Version=${version}`);

      // The icon is a copy taken at install time, so a changed icon needs the
      // bytes replaced, not the path rewritten. Only overwrite a plain file the
      // entry points at absolutely: a bare name is a themed icon we don't own.
      const icon = (text.match(/^Icon=(.*)$/m) || [])[1];
      if (icon && path.isAbsolute(icon) && fs.existsSync(ICON)) {
        try {
          if (fs.statSync(icon).isFile()) fs.copyFileSync(ICON, icon);
        } catch { /* icon left as-is */ }
      }

      if (out !== text) {
        fs.writeFileSync(entryPath, out);
        console.log(`[launcher] refreshed ${name} to v${version}`);
      }
    }
  } catch (e) {
    console.log(`[launcher] entry refresh skipped: ${e.message}`);
  }
}

async function boot() {
  // Cheap, best-effort, and independent of everything below.
  syncLauncherEntry();

  const host = process.env.ROMM_HOST || "127.0.0.1";
  const port = process.env.ROMM_PORT
    ? parseInt(process.env.ROMM_PORT, 10)
    : await freePort(host);

  if (quitting) return;
  backendAddr = { host, port };
  await startBackend(host, port);

  if (quitting) return;

  // Fullscreen by default (matches the Deck feel); ROMM_FULLSCREEN=0 for a normal
  // window. F11 toggles fullscreen at runtime.
  const fullscreen = !["0", "false", "no"].includes(
    (process.env.ROMM_FULLSCREEN || "1").toLowerCase()
  );

  // ROMM_URL lets a dev point at the Vite server (which proxies /api to the
  // backend on ROMM_PORT) — that's already a stable origin, so it skips the
  // proxy scheme. Default loads the backend-served built UI through ludo://,
  // for an origin that survives the port changing between launches.
  let url = process.env.ROMM_URL;
  if (!url) {
    registerAppScheme(host, port);
    url = `${APP_ORIGIN}/`;
  }
  appUrl = url;
  if (process.platform === "win32") {
    createTray();
    if (keepRunningInTray && process.argv.includes("--hidden") && !pendingOpen) {
      createSessionWindow();
      return;
    }
  }
  createWindow(url, fullscreen);
  if (process.platform === "win32") createSessionWindow();
}

// Single instance: a second launch focuses the existing window rather than
// spawning a rival backend.
if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  if (process.platform === "win32") {
    const login = loginSettings(app, process.execPath,
      PACKAGED ? ["--hidden"] : [DESKTOP_DIR, "--hidden"]);
    keepRunningInTray = login.getKeepRunningInTray();
    ipcMain.handle("romm:get-keep-running-in-tray", () => keepRunningInTray);
    ipcMain.handle("romm:set-keep-running-in-tray", (_event, enabled) => {
      keepRunningInTray = login.setKeepRunningInTray(enabled);
      if (!keepRunningInTray && appUrl && (!win || win.isDestroyed())) app.quit();
      return keepRunningInTray;
    });
    ipcMain.handle("romm:get-open-at-login", () => login.get());
    ipcMain.handle("romm:set-open-at-login", (_event, enabled) => login.set(enabled));
    app.whenReady().then(() => {
      powerMonitor.on("shutdown", event => {
        event.preventDefault();
        app.quit();
      });
      login.reconcile();
    }).catch(backendFailure);
  }
  // Renderer's Exit row (desktop-only UserMenu item) asks the shell to quit.
  ipcMain.on("romm:quit", () => app.quit());

  // Profile switch: the backend chose its profile at startup (it reads that
  // profile's state at import), so switching means a new backend on the same
  // port, then a reload so the page starts clean against it.
  let reloading = false;
  ipcMain.on("romm:reload-backend", async () => {
    if (quitting || reloading || !backendAddr) return;
    reloading = true;
    try {
      await stopBackend();
      if (quitting) return;
      await startBackend(backendAddr.host, backendAddr.port);
      if (quitting) return;
      if (appUrl) win?.loadURL(appUrl);
      else win?.webContents.reload();
    } catch (err) {
      backendFailure(err);
    } finally {
      reloading = false;
    }
  });

  // Restart after a self-update. The AppImage on disk has already been
  // swapped, so relaunching picks up the new build. app.relaunch() re-execs
  // $APPIMAGE rather than the mounted binary, whose mountpoint disappears the
  // moment we exit.
  ipcMain.on("romm:restart", async () => {
    const appImage = process.env.APPIMAGE;
    console.log(`[restart] APPIMAGE=${appImage || "(unset)"}`);

    if (appImage) {
      // app.relaunch() is unreliable here: it re-execs as this process exits,
      // which is exactly when the AppImage's FUSE mount is being torn down —
      // the new process can end up pointing at a mountpoint that is going
      // away. Spawning a fully detached child first, and only then exiting,
      // keeps the two lifetimes independent. The child mounts its own copy.
      try {
        quitting = true;
        await stopBackend();
        const child = spawn(appImage, [], {
          detached: true,
          stdio: "ignore",
          env: { ...process.env },
        });
        child.unref();
        console.log(`[restart] spawned replacement pid=${child.pid}`);
        // Give the child a moment to exec before this process (and its mount)
        // goes away.
        setTimeout(() => app.exit(0), 500);
        return;
      } catch (err) {
        console.error("[restart] detached spawn failed, falling back:", err);
      }
    }

    app.relaunch();
    app.quit();
  });

  // The OS file chooser. The renderer has an in-app picker as a fallback (the
  // GTK shell has no Electron IPC and a browser can't enumerate the FS), but
  // when we're running under Electron the real GTK dialog is better in every
  // way: bookmarks, typed paths, hidden files, mounted drives.
  ipcMain.handle("romm:pick-folder", async (_e, opts) => {
    const o = opts || {};
    try {
      const res = await dialog.showOpenDialog(BrowserWindow.getFocusedWindow(), {
        title: o.title || "Choose a folder",
        defaultPath: o.startPath || app.getPath("home"),
        buttonLabel: "Select",
        // showHiddenFiles: RetroArch and RetroDECK keep saves and BIOS under
        // dotted directories, so hiding them would hide the useful answers.
        properties: [
          o.includeFiles ? "openFile" : "openDirectory",
          "createDirectory",
          "showHiddenFiles",
        ],
      });
      if (res.canceled || !res.filePaths.length) return null;
      return res.filePaths[0];
    } catch (err) {
      console.error("[pick-folder]", err);
      return null;
    }
  });

  // Physically-attached gamepads, which the renderer can't discover itself
  // (Chromium hides pads until one is pressed). Synchronous: it's a handful of
  // small sysfs reads and the renderer needs it during startup. Returns null on
  // platforms that can't answer — "unknown", never "no pad".
  ipcMain.on("romm:list-pads", (e) => {
    try { e.returnValue = listNativePads(); }
    catch { e.returnValue = null; }
  });

  // How to relaunch this shell, for the backend's Steam shortcut writer. Only
  // the main process knows how it was started, and the three cases launch
  // differently:
  //   • AppImage      — $APPIMAGE is the single file to run.
  //   • packaged app  — process.execPath IS the app binary, no args.
  //   • dev checkout  — execPath is the electron binary and the app dir must be
  //                     passed as an argument (same as electron/launch.cjs).
  // Steam stores Exe quoted when it contains spaces, and derives the artwork
  // appid from exe+name, so the quoting here has to match what Steam expects.
  ipcMain.on("romm:launch-spec", (e) => {
    try {
      const quote = (p) => (/\s/.test(p) ? `"${p}"` : p);
      const appImage = process.env.APPIMAGE;
      if (appImage) {
        e.returnValue = { exe: quote(appImage), startDir: path.dirname(appImage), args: "" };
      } else if (app.isPackaged) {
        e.returnValue = { exe: quote(process.execPath), startDir: path.dirname(process.execPath), args: "" };
      } else {
        const appDir = path.resolve(__dirname, "..");
        e.returnValue = { exe: quote(process.execPath), startDir: appDir, args: quote(appDir) };
      }
    } catch { e.returnValue = null; }
  });

  app.on("second-instance", () => {
    if (process.platform === "win32") openWindow();
    else if (win) { if (win.isMinimized()) win.restore(); win.focus(); }
  });

  app.whenReady().then(boot).catch(backendFailure);

  app.on("window-all-closed", () => {
    if (process.platform !== "win32" || !keepRunningInTray) app.quit();
  });
  app.on("will-quit", () => {
    tray?.destroy();
    tray = null;
  });
  app.on("before-quit", event => {
    const alreadyQuitting = quitting;
    quitting = true;
    if (!backend && !stopping) return;
    event.preventDefault();
    if (alreadyQuitting && stopping) return;
    stopBackend().catch(err => console.error("[backend] quit:", err)).finally(() => app.quit());
  });
  // process.exit() bypasses Electron's asynchronous quit event. Windows
  // observes the closed owner pipe; POSIX still gets its synchronous SIGINT.
  process.once("exit", () => {
    if (backend && process.platform !== "win32") backend.kill("SIGINT");
  });
  for (const sig of ["SIGTERM", "SIGHUP"]) process.on(sig, () => app.quit());
}
