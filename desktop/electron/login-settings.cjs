const fs = require("fs");
const path = require("path");

function loginSettings(app, executable, args) {
  const file = path.join(app.getPath("userData"), "login-settings.json");
  function read() {
    let text;
    try { text = fs.readFileSync(file, "utf8"); }
    catch (error) {
      if (error.code === "ENOENT") return {};
      throw error;
    }
    let settings;
    try { settings = JSON.parse(text); }
    catch {
      console.error("[settings] Invalid host settings; using defaults");
      return {};
    }
    if (!settings || typeof settings !== "object" || Array.isArray(settings)) {
      console.error("[settings] Invalid host settings; using defaults");
      return {};
    }
    for (const key of ["openAtLogin", "keepRunningInTray"]) {
      if (key in settings && typeof settings[key] !== "boolean") {
        console.error(`[settings] Invalid ${key}; using default`);
        delete settings[key];
      }
    }
    return settings;
  }
  function apply(enabled) {
    app.setLoginItemSettings({ openAtLogin: enabled, path: executable, args });
  }
  function persist(settings, beforeCommit = () => {}) {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    const temporary = file + ".tmp";
    try {
      fs.writeFileSync(temporary, JSON.stringify(settings) + "\n");
      beforeCommit();
      fs.renameSync(temporary, file);
    } finally {
      fs.rmSync(temporary, { force: true });
    }
  }
  return {
    get: () => read().openAtLogin ?? false,
    getKeepRunningInTray: () => read().keepRunningInTray ?? true,
    reconcile() {
      // A new install must not register anything without an explicit opt-in.
      if (fs.existsSync(file)) apply(read().openAtLogin ?? false);
    },
    set(enabled) {
      if (typeof enabled !== "boolean") throw new TypeError("openAtLogin must be a boolean");
      const previous = read();
      try {
        persist({ ...previous, openAtLogin: enabled }, () => apply(enabled));
      } catch (error) {
        try { apply(previous.openAtLogin ?? false); }
        catch (rollback) { throw new AggregateError([error, rollback], "Login setting and rollback failed"); }
        throw error;
      }
      return enabled;
    },
    setKeepRunningInTray(enabled) {
      if (typeof enabled !== "boolean") throw new TypeError("keepRunningInTray must be a boolean");
      persist({ ...read(), keepRunningInTray: enabled });
      return enabled;
    },
  };
}

module.exports = { loginSettings };
