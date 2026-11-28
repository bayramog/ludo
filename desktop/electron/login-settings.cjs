const fs = require("fs");
const path = require("path");

function loginSettings(app, executable, args) {
  const file = path.join(app.getPath("userData"), "login-settings.json");
  function read() {
    let text;
    try { text = fs.readFileSync(file, "utf8"); }
    catch (error) {
      if (error.code === "ENOENT") return false;
      throw error;
    }
    const settings = JSON.parse(text);
    if (typeof settings.openAtLogin !== "boolean") throw new Error("Invalid login settings");
    return settings.openAtLogin;
  }
  function apply(enabled) {
    app.setLoginItemSettings({ openAtLogin: enabled, path: executable, args });
  }
  return {
    get: read,
    reconcile() {
      // A new install must not register anything without an explicit opt-in.
      if (fs.existsSync(file)) apply(read());
    },
    set(enabled) {
      if (typeof enabled !== "boolean") throw new TypeError("openAtLogin must be a boolean");
      const previous = read();
      fs.mkdirSync(path.dirname(file), { recursive: true });
      const temporary = file + ".tmp";
      try {
        fs.writeFileSync(temporary, JSON.stringify({ openAtLogin: enabled }) + "\n");
        apply(enabled);
        fs.renameSync(temporary, file);
      } catch (error) {
        try { apply(previous); }
        catch (rollback) { throw new AggregateError([error, rollback], "Login setting and rollback failed"); }
        throw error;
      } finally {
        fs.rmSync(temporary, { force: true });
      }
      return enabled;
    },
  };
}

module.exports = { loginSettings };
