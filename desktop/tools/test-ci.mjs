import { readdirSync, mkdirSync, writeFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { platform, release, arch } from "node:os";
import { fileURLToPath } from "node:url";
import { resolve } from "node:path";

export function testCounts(output) {
  const counts = {};
  for (const key of ["tests", "pass", "fail", "cancelled", "skipped"]) {
    const matches = [...output.matchAll(new RegExp(`^# ${key} (\\d+)\\r?$`, "gm"))];
    if (matches.length !== 1) throw new Error(`Missing or ambiguous TAP count: ${key}`);
    counts[key] = Number(matches[0][1]);
  }
  return counts;
}

export function testsPassed(counts) {
  return counts.tests > 0 && counts.pass === counts.tests
    && counts.fail === 0 && counts.cancelled === 0 && counts.skipped === 0;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const files = readdirSync("tests").filter((name) => name.endsWith(".test.mjs")).sort();
  if (!files.includes("routes.render.test.mjs") || !files.includes("host-shell.test.mjs")) {
    throw new Error("Built-dist render and host contract tests must be selected");
  }
  const child = spawnSync(process.execPath,
    ["--test", "--test-reporter=tap", ...files.map((name) => `tests/${name}`)],
    { encoding: "utf8", maxBuffer: 16 * 1024 * 1024, timeout: 15 * 60 * 1000 });
  process.stdout.write(child.stdout ?? "");
  process.stderr.write(child.stderr ?? "");
  const report = {
    commit: process.env.GITHUB_SHA ?? "local",
    os: platform(), os_release: release(), machine: arch(), node: process.version,
    selected_files: files.length, exit_code: child.status, status: "failed",
    failure: child.error ? child.error.code : null,
  };
  try {
    report.counts = testCounts(child.stdout ?? "");
    if (!child.error && child.status === 0 && testsPassed(report.counts)) {
      report.status = "passed";
    }
  } catch (error) {
    console.error(error.message);
  }
  mkdirSync("test-evidence", { recursive: true });
  writeFileSync("test-evidence/summary.json", JSON.stringify(report, null, 2) + "\n");
  process.exitCode = report.status === "passed" ? 0 : 1;
}
