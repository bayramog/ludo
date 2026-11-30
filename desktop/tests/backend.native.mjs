// Native CI: real interpreters, backend, pipes, bind and profile RPC.
// Windows CI supplies an embedded interpreter; POSIX uses the CI installation.
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { once } from "node:events";
import fs from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { bootShell } from "./support/backend-shell.mjs";

const repo = fileURLToPath(new URL("../../", import.meta.url));
const next = (events, name) => once(events, name, { signal: AbortSignal.timeout(75000) });
for (const mode of ["development", "repository venv", "packaged layout", "occupied port", "noisy startup", "import failure"]) {
  test(mode + " with the real " + process.platform + " backend", async t => {
    const windows = process.platform === "win32";
    const root = fs.mkdtempSync(path.join(os.tmpdir(), "Ludo İzmir 東京 "));
    const children = [];
    const reserve = net.createServer();
    t.after(async () => {
      for (const child of children) {
        if (child.exitCode === null && child.signalCode === null && child.pid) {
          const exited = once(child, "exit", { signal: AbortSignal.timeout(5000) });
          child.kill("SIGKILL");
          await exited;
        }
      }
      if (reserve.listening) await new Promise(resolve => reserve.close(resolve));
      fs.rmSync(root, { recursive: true, force: true, maxRetries: 5 });
    });
    const packaged = mode === "packaged layout" || mode === "occupied port";
    const resources = path.join(root, "resources");
    const desktop = packaged ? path.join(resources, "app-src", "desktop") : path.join(root, "desktop");
    fs.mkdirSync(path.join(desktop, "backend"), { recursive: true });
    for (const file of ["server.py", "windows_lifetime.py"]) {
      const source = path.join(repo, "desktop", "backend", file);
      const target = path.join(desktop, "backend", file);
      fs.copyFileSync(source, target);
      assert.deepEqual(fs.readFileSync(target), fs.readFileSync(source));
    }
    const entry = path.join(desktop, "backend", "server.py");
    const source = fs.readFileSync(entry, "utf8");
    if (mode === "noisy startup") {
      fs.writeFileSync(entry, [
        "import sys",
        "for _ in range(128):",
        "    print('東京' * 4096, flush=True)",
        "    print('İzmir' * 4096, file=sys.stderr, flush=True)",
        source,
      ].join("\n"));
    } else if (mode === "import failure") {
      fs.writeFileSync(entry, "import ludo_fixture_missing_module\n" + source);
    }
    fs.copyFileSync(path.join(repo, "desktop", "package.json"), path.join(desktop, "package.json"));
    const py = (...args) => execFileSync("python", args, { cwd: repo, encoding: "utf8" }).trim();
    if (packaged) {
      if (windows) {
        assert.ok(process.env.LUDO_TEST_EMBEDDED_PYTHON, "Windows CI must supply embedded Python");
        fs.cpSync(process.env.LUDO_TEST_EMBEDDED_PYTHON, path.join(resources, "python"), { recursive: true });
      } else {
        fs.symlinkSync(py("-c", "import sys; print(sys.prefix)"), path.join(resources, "python"), "dir");
      }
    } else {
      const venv = path.join(mode === "repository venv" ? root : desktop, ".venv");
      py("-m", "venv", "--system-site-packages", "--without-pip", venv);
      const venvPython = path.join(venv, windows ? "Scripts" : "bin", windows ? "python.exe" : "python");
      const sitePackages = execFileSync(venvPython, ["-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
        { encoding: "utf8" }).trim();
      fs.writeFileSync(path.join(sitePackages, "ludo-fixture.pth"),
        `import site; site.addsitedir(${JSON.stringify(py("-c", "import sysconfig; print(sysconfig.get_path('purelib'))"))})\n`);
    }
    reserve.listen(0, "127.0.0.1");
    await once(reserve, "listening");
    const port = reserve.address().port;
    const closeListener = () => new Promise(resolve => reserve.close(resolve));
    if (mode !== "occupied port") await closeListener();

    const allowed = /^(PATH|SYSTEMROOT|WINDIR|COMSPEC|PATHEXT|SYSTEMDRIVE|LANG|LC_ALL|USER|USERNAME|LOGNAME)$/i;
    const env = Object.fromEntries(Object.entries(process.env).filter(([key]) => allowed.test(key)));
    for (const directory of ["home", "local", "roaming", "tmp"]) {
      fs.mkdirSync(path.join(root, directory), { recursive: true });
    }
    Object.assign(env, {
      HOME: path.join(root, "home"), USERPROFILE: path.join(root, "home"),
      LOCALAPPDATA: path.join(root, "local"), APPDATA: path.join(root, "roaming"),
      XDG_CONFIG_HOME: path.join(root, "home", ".config"), XDG_CACHE_HOME: path.join(root, "home", ".cache"),
      TMPDIR: path.join(root, "tmp"), TMP: path.join(root, "tmp"), TEMP: path.join(root, "tmp"),
      PYTHONUNBUFFERED: "1", PYTHONIOENCODING: "utf-8",
    });
    env.ROMM_PORT = String(port);
    if (windows) env.PYTHONHOME = "poisoned parent Python home";
    const { events, ipc, app } = bootShell({
      packaged, desktop, resources, paths: path, platform: process.platform, env,
      spawn(exe, args, opts) {
        assert.equal(opts.windowsHide, windows);
        const child = spawn(exe, args, opts);
        children.push(child);
        return child;
      },
    });
    // A real startup error should fail immediately and include Python's diagnostic.
    const startup = Promise.race([
      next(events, "load").then(() => "loaded"), next(events, "dialog").then(([msg]) => msg),
    ]);
    if (mode === "occupied port" || mode === "import failure") {
      assert.match(await startup, mode === "occupied port"
        ? /10048|10013|address already in use/i : /ludo_fixture_missing_module/);
      assert.ok(children[0].exitCode);
      return;
    }
    assert.equal(await startup, "loaded");
    const rpc = async (method, ...args) => {
      const res = await fetch(`http://127.0.0.1:${port}/api/${method}`, {
        method: "POST", body: JSON.stringify({ args }), signal: AbortSignal.timeout(5000),
      });
      const body = await res.text();
      const diagnostic = `${method} returned HTTP ${res.status}: ${body}`;
      assert.ok(res.ok, diagnostic);
      const reply = JSON.parse(body);
      assert.ok(!Object.hasOwn(reply, "error"), diagnostic);
      return reply.result;
    };
    assert.equal((await rpc("get_profiles")).current, "default");
    const created = await rpc("create_profile", "İzmir 東京");
    assert.equal(created.status, "reload");
    const reloaded = next(events, "load");
    ipc.emit("romm:reload-backend");
    await reloaded;
    assert.equal(children.length, 2);
    assert.equal(children[0].exitCode, 0, "old backend exited gracefully before rebinding");
    assert.equal((await rpc("get_profiles")).current, created.id);
    const quit = next(events, "quit");
    app.quit();
    await quit;
    assert.equal(children[1].exitCode, 0);
  });
}
