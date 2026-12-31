// One Desktop process, one BrowserWindow and one Python backend.
function showDesktop(win) {
  if (!win || win.isDestroyed()) return;
  if (win.isMinimized()) win.restore();
  if (!win.isVisible()) win.show();
  win.focus();
}

function createTray({ Tray, Menu, icon, win, quit, quitting }) {
  let tray;
  let closeToTray = false;
  let ending = false;
  const show = () => { if (!quitting()) showDesktop(win); };
  const hide = () => { if (!quitting() && !win.isDestroyed()) win.hide(); };
  try {
    tray = new Tray(icon);
    tray.setToolTip("Ludo");
    tray.setContextMenu(Menu.buildFromTemplate([
      { label: "Show Ludo", click: show },
      { label: "Hide to tray", click: hide },
      { label: "Close to tray", type: "checkbox", checked: closeToTray,
        click: item => { closeToTray = item.checked; } },
      { type: "separator" },
      { label: "Quit Ludo", click: quit },
    ]));
    tray.on("click", show);
  } catch (err) {
    tray?.destroy();
    // A missing tray must never leave a hidden window with no way back.
    return null;
  }
  win.on("session-end", () => { ending = true; });
  win.on("query-session-end", () => { ending = true; });
  win.on("close", event => {
    if (ending || quitting() || !closeToTray || tray.isDestroyed()) return;
    event.preventDefault();
    hide();
  });
  return tray;
}

module.exports = { createTray, showDesktop };
