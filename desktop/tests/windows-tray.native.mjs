// Windows-only, human-free: real Electron, production backend, native Job Object.
// Only tray-menu observation and disposable descendant fixtures are instrumented.
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { once } from "node:events";
import fs from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import { _electron as electron } from "playwright";

assert.equal(process.platform, "win32", "Run this native probe on Windows");
const require = createRequire(import.meta.url);
const executablePath = require("electron");
const repo = fileURLToPath(new URL("../../", import.meta.url));
function longPath(value) {
  if (process.platform !== "win32") return value;
  try { return fs.realpathSync.native(value); } catch { return value; }
}
const python = process.env.ROMM_PYTHON || "python";
const probe = path.join(repo, "desktop/tests/windows_tray_probe.py");
const py = (...args) => JSON.parse(execFileSync(python, [probe, ...args], { encoding: "utf8", timeout: 5000 }));
const mergeTrees = (tree, latest) => [
  ...tree, ...latest.filter(p => !tree.some(old => old.pid === p.pid && old.created === p.created)),
];
function hardKill(identity) {
  if (!py("gone", JSON.stringify([identity])).length) return;
  try {
    execFileSync("taskkill.exe", ["/F", "/PID", String(identity.pid)], { stdio: "pipe", timeout: 5000 });
  } catch (error) {
    if (py("gone", JSON.stringify([identity])).length) throw error;
  }
}
async function until(check, bound = 15000) {
  const end = Date.now() + bound;
  while (!(await check())) {
    assert.ok(Date.now() < end, `Condition did not complete within ${bound}ms`);
    await new Promise(resolve => setTimeout(resolve, 50));
  }
}

for (const mode of ["ON Quit", "ON kill Electron", "OFF close"]) {
  test(mode + ": live close policy and bounded owned-tree cleanup", { timeout: 120000 }, async () => {
    const root = longPath(fs.mkdtempSync(path.join(longPath(os.tmpdir()), "Ludo tray İzmir ")));
    let application, owner, second, mainProcess, bodyError, tree = [];
    const desktop = path.join(root, "desktop");
    try {
      for (const directory of ["electron", "backend", "dist"]) {
        fs.cpSync(path.join(repo, "desktop", directory), path.join(desktop, directory), { recursive: true });
      }
      fs.copyFileSync(path.join(repo, "desktop/package.json"), path.join(desktop, "package.json"));
      fs.mkdirSync(path.join(root, "assets/icons"), { recursive: true });
      fs.copyFileSync(path.join(repo, "assets/icons/romm_icon.png"), path.join(root, "assets/icons/romm_icon.png"));
      const entry = path.join(desktop, "electron/main.cjs");
      const main = fs.readFileSync(entry, "utf8");
      assert.ok(main.includes("tray.setContextMenu(Menu.buildFromTemplate(["));
      fs.writeFileSync(entry, main.replace("tray.setContextMenu(Menu.buildFromTemplate([",
        "tray.setContextMenu(global.__ludoTestTrayMenu = Menu.buildFromTemplate(["));
      const server = path.join(desktop, "backend/server.py");
      const source = fs.readFileSync(server, "utf8");
      assert.ok(source.includes("    _owner_stop = watch_owner()"));
      fs.writeFileSync(server, source.replace("    _owner_stop = watch_owner()",
        `    _owner_stop = watch_owner()\n    import subprocess\n    subprocess.Popen([sys.executable, ${JSON.stringify(probe)}, 'middle', ${JSON.stringify(root)}], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)`));
      const reserve = net.createServer().listen(0, "127.0.0.1");
      await once(reserve, "listening");
      const port = reserve.address().port;
      await new Promise(resolve => reserve.close(resolve));
      const env = Object.fromEntries(Object.entries(process.env).filter(([key]) =>
        /^(PATH|SYSTEMROOT|WINDIR|COMSPEC|PATHEXT|SYSTEMDRIVE|LANG|USERNAME)$/i.test(key)));
      for (const dir of ["home", "local", "roaming", "tmp", "user-data"]) fs.mkdirSync(path.join(root, dir));
      Object.assign(env, {
        HOME: path.join(root, "home"), USERPROFILE: path.join(root, "home"),
        LOCALAPPDATA: path.join(root, "local"), APPDATA: path.join(root, "roaming"),
        TEMP: path.join(root, "tmp"), TMP: path.join(root, "tmp"),
        ROMM_PYTHON: execFileSync(python, ["-c", "import sys; print(sys.executable)"], { encoding: "utf8" }).trim(),
        ROMM_PORT: String(port), ROMM_FULLSCREEN: "0", PYTHONUTF8: "1",
      });
      const args = [desktop, `--user-data-dir=${path.join(root, "user-data")}`];
      application = await electron.launch({ executablePath, args, env, timeout: 75000 });
      owner = application.process();
      const mainPid = await application.evaluate(() => process.pid);
      tree = py("tree", String(mainPid));
      mainProcess = tree.find(p => p.pid === mainPid);
      assert.ok(mainProcess, "real Electron main must be alive");
      await until(() => application.windows().some(p => p.url().startsWith("ludo:")), 75000);
      const page = application.windows().find(p => p.url().startsWith("ludo:"));
      await page.waitForURL("ludo://app/**", { timeout: 75000 });
      const rpc = async () => {
        const response = await fetch(`http://127.0.0.1:${port}/api/get_profiles`, {
          method: "POST", body: '{"args":[]}', signal: AbortSignal.timeout(5000),
        });
        const body = await response.text();
        const diagnostic = `get_profiles returned HTTP ${response.status}: ${body}`;
        assert.ok(response.ok, diagnostic);
        const reply = JSON.parse(body);
        assert.ok(!Object.hasOwn(reply, "error"), diagnostic);
        assert.equal(reply.result?.current, "default", diagnostic);
      };
      await rpc();
      await until(() => fs.existsSync(path.join(root, "middle-ready")));
      tree = mergeTrees(tree, py("tree", String(mainProcess.pid)));
      assert.equal(tree.filter(p => p.backendRoot).length, 1);
      assert.deepEqual(py("locks", root), [false, false]);
      assert.equal(await page.evaluate(() => window.__rommDesktop.getKeepRunningInTray()), true);
      if (mode === "OFF close") {
        assert.equal(await page.evaluate(() => window.__rommDesktop.setKeepRunningInTray(false)), false);
        assert.equal(await page.evaluate(() => window.__rommDesktop.getKeepRunningInTray()), false);
        const userData = await application.evaluate(({ app }) => app.getPath("userData"));
        assert.equal(JSON.parse(fs.readFileSync(path.join(userData, "login-settings.json"))).keepRunningInTray, false);
      } else {
        await application.evaluate(({ BrowserWindow }) => {
          BrowserWindow.getAllWindows().find(w => w.webContents.getURL().startsWith("ludo:")).close();
        });
        await until(() => application.evaluate(({ BrowserWindow }) =>
          BrowserWindow.getAllWindows().every(w => !w.webContents.getURL().startsWith("ludo:"))));
        await rpc();
        assert.deepEqual(py("gone", JSON.stringify([mainProcess])), [mainProcess.pid],
          "ON: close must not exit Electron");
        second = spawn(executablePath, args, { env, stdio: "ignore" });
        await once(second, "exit", { signal: AbortSignal.timeout(15000) });
        assert.equal(second.exitCode, 0);
        await until(() => application.evaluate(({ BrowserWindow }) =>
          BrowserWindow.getAllWindows().some(w => w.isVisible() && w.webContents.getURL().startsWith("ludo:"))));
        assert.deepEqual(py("tree", String(mainProcess.pid)).filter(p => p.backendRoot),
          tree.filter(p => p.backendRoot), "second launch must reuse the same backend");
        await rpc();
      }
      tree = mergeTrees(tree, py("tree", String(mainProcess.pid)));
      const start = Date.now();
      if (mode === "OFF close") {
        await application.evaluate(({ BrowserWindow }) => {
          BrowserWindow.getAllWindows().find(w => w.webContents.getURL().startsWith("ludo:")).close();
        });
      } else if (mode === "ON Quit") {
        await application.evaluate(() => global.__ludoTestTrayMenu.items.find(item => item.label === "Quit").click());
      } else {
        // No /T: production ownership, not taskkill, must reap the backend tree.
        hardKill(mainProcess);
      }
      await until(() => py("gone", JSON.stringify([mainProcess])).length === 0,
        15000 - (Date.now() - start));
      await until(() => py("gone", JSON.stringify(tree)).length === 0, 15000 - (Date.now() - start));
      assert.ok(Date.now() - start < 15000);
      assert.deepEqual(py("locks", root), [true, true], "kernel releases contained worker locks");
      await assert.rejects(rpc(), /fetch failed|ECONNREFUSED/);
      console.log(`${mode}: real owned tree and locks released in ${Date.now() - start}ms`);
    } catch (error) {
      bodyError = error;
      throw error;
    } finally {
      const errors = [];
      const attempt = async action => {
        try { await action(); } catch (error) { errors.push(error); }
      };
      // Include cmd wrappers and all launcher chains, even after a body failure.
      for (const child of [owner, second]) {
        if (child?.pid && child.exitCode === null && child.signalCode === null) {
          await attempt(() => { tree = mergeTrees(tree, py("tree", String(child.pid))); });
        }
      }
      if (mainProcess) {
        await attempt(() => {
          if (py("gone", JSON.stringify([mainProcess])).length) {
            tree = mergeTrees(tree, py("tree", String(mainProcess.pid)));
          }
        });
        await attempt(() => hardKill(mainProcess));
      }
      for (const child of [second, owner]) {
        if (child?.exitCode === null && child.signalCode === null) {
          await attempt(async () => {
            const exited = once(child, "exit", { signal: AbortSignal.timeout(5000) });
            child.kill("SIGKILL");
            await exited;
          });
        }
      }
      await attempt(() => until(() => py("gone", JSON.stringify(tree)).length === 0));
      // Emergency cleanup is outside acceptance and never hides its failure.
      let remaining = tree;
      await attempt(() => {
        const pids = py("gone", JSON.stringify(tree));
        remaining = tree.filter(identity => pids.includes(identity.pid));
      });
      for (const identity of remaining) await attempt(() => hardKill(identity));
      await attempt(() => until(() => py("gone", JSON.stringify(tree)).length === 0, 5000));
      await attempt(() => {
        assert.deepEqual(py("gone", JSON.stringify(tree)), [], "cleanup must leave no captured processes");
        fs.rmSync(root, { recursive: true, force: true, maxRetries: 5 });
      });
      if (errors.length) throw new AggregateError(bodyError ? [bodyError, ...errors] : errors, "Native probe cleanup failed");
    }
  });
}
