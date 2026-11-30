import { readdirSync, mkdirSync, writeFileSync, readFileSync, realpathSync, mkdtempSync, rmSync, existsSync } from "node:fs";
import { spawn, spawnSync } from "node:child_process";
import { platform, release, arch, tmpdir } from "node:os";
import { fileURLToPath, pathToFileURL } from "node:url";
import { resolve, dirname, join } from "node:path";

function toPath(file) {
  if (typeof file === "string" && file.startsWith("file:")) return fileURLToPath(file);
  return file;
}

const HERE = dirname(fileURLToPath(import.meta.url));

export function testCounts(output) {
  const counts = {};
  for (const key of ["tests", "pass", "fail", "cancelled", "skipped", "todo"]) {
    const matches = [...output.matchAll(new RegExp(`^# ${key} (\\d+)\\r?$`, "gm"))];
    if (matches.length !== 1) throw new Error(`Missing or ambiguous TAP count: ${key}`);
    counts[key] = Number(matches[0][1]);
  }
  return counts;
}

export function testsPassed(counts) {
  return counts.tests > 0 && counts.pass === counts.tests
    && counts.fail === 0 && counts.cancelled === 0 && counts.skipped === 0 && counts.todo === 0;
}

export async function runTests(files, { cwd = resolve(HERE, ".."), timeout = 15 * 60 * 1000 } = {}) {
  const temporary = mkdtempSync(join(tmpdir(), "ludo-desktop-tests-"));
  const evidence = join(temporary, "files.json");
  let stdout = "", stderr = "", bytes = 0;
  const report = {
    commit: process.env.GITHUB_SHA ?? "local",
    os: platform(), os_release: release(), machine: arch(), node: process.version,
    selected_files: files.length, exit_code: null, status: "failed", failure: null,
  };
  try {
    const env = { ...process.env };
    delete env.NODE_TEST_CONTEXT;
    env.LUDO_TEST_OWNER_PID = String(process.pid);
    const child = spawn(process.execPath, [
      "--test", "--test-reporter=tap", "--test-reporter-destination=stdout",
      `--test-reporter=${pathToFileURL(join(HERE, "test-file-evidence.mjs"))}`,
      `--test-reporter-destination=${evidence}`, ...files,
    ], { cwd, env, detached: process.platform !== "win32", stdio: ["ignore", "pipe", "pipe", "ipc"] });
    let stopping = false;
    const stop = () => {
      if (stopping || !child.pid) return;
      stopping = true;
      if (process.platform === "win32") {
        const killed = spawnSync("taskkill", ["/PID", String(child.pid), "/T", "/F"],
          { timeout: 10_000, encoding: "utf8", windowsHide: true });
        if (killed.error || killed.status !== 0) {
          report.failure = "tree_cleanup_error";
          child.kill();
        }
      } else {
        try { process.kill(-child.pid, "SIGKILL"); }
        catch (error) { if (error.code !== "ESRCH") throw error; }
      }
    };
    const timer = setTimeout(() => { report.failure = "timeout"; stop(); }, timeout);
    const interrupt = () => { report.failure = "interrupted"; stop(); };
    process.on("SIGINT", interrupt);
    process.on("SIGTERM", interrupt);
    const capture = (chunk, target) => {
      bytes += chunk.length;
      if (bytes > 16 * 1024 * 1024) {
        report.failure ??= "output_limit";
        stop();
      } else if (target === "stdout") stdout += chunk.toString("utf8");
      else stderr += chunk.toString("utf8");
    };
    child.stdout.on("data", (chunk) => capture(chunk, "stdout"));
    child.stderr.on("data", (chunk) => capture(chunk, "stderr"));
    try {
      report.exit_code = await new Promise((done, reject) => {
        child.once("error", reject);
        child.once("close", done);
      });
    } finally {
      clearTimeout(timer);
      process.off("SIGINT", interrupt);
      process.off("SIGTERM", interrupt);
      if (process.platform !== "win32") stop();
    }
    report.counts = testCounts(stdout);
    const canonical = (file) => {
      const path = realpathSync(toPath(file));
      return process.platform === "win32" ? path.toLowerCase() : path;
    };
    const raw = Object.fromEntries(Object.entries(JSON.parse(readFileSync(evidence, "utf8")))
      .map(([file, counts]) => [canonical(file), counts]));
    report.file_evidence = {};
    for (const file of files) {
      const counts = raw[canonical(resolve(cwd, file))];
      if (!counts || Object.values(counts).some((v) => !Number.isSafeInteger(v) || v < 0)) {
        throw new Error("Missing per-file execution evidence");
      }
      report.file_evidence[file] = counts;
    }
    if (!report.failure && report.exit_code === 0 && testsPassed(report.counts)
      && Object.values(report.file_evidence).every((c) => c.tests > 0
        && c.pass === c.tests && c.fail === 0 && c.skipped === 0 && c.todo === 0)) {
      report.status = "passed";
    }
  } catch (error) {
    report.failure ??= "missing_execution_evidence";
    stderr += `${error.message}\n`;
  } finally {
    rmSync(temporary, { recursive: true });
  }
  return { report, stdout, stderr };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const cwd = resolve(HERE, "..");
  const files = readdirSync(join(cwd, "tests")).filter((name) => name.endsWith(".test.mjs")).sort();
  if (!files.includes("routes.render.test.mjs") || !files.includes("host-shell.test.mjs")) {
    throw new Error("Built-dist render and host contract tests must be selected");
  }
  const destination = join(cwd, "test-evidence", "summary.json");
  if (existsSync(destination)) throw new Error("Choose fresh evidence; summary.json already exists");
  const { report, stdout, stderr } = await runTests(files.map((name) => `tests/${name}`));
  process.stdout.write(stdout);
  process.stderr.write(stderr);
  mkdirSync(dirname(destination), { recursive: true });
  writeFileSync(destination, JSON.stringify(report, null, 2) + "\n");
  process.exitCode = report.status === "passed" ? 0 : 1;
}
