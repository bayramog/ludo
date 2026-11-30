import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

function toPath(file) {
  if (typeof file === "string" && file.startsWith("file:")) return fileURLToPath(file);
  return file;
}

const lostOwner = () => {
  if (process.platform === "win32") {
    const killed = spawnSync("taskkill", ["/PID", String(process.pid), "/T", "/F"],
      { timeout: 10_000, stdio: "ignore", windowsHide: true });
    if (killed.error || killed.status !== 0) {
      console.error("[test-ci] owned tree cleanup failed after owner exit");
    }
    process.kill(process.pid, "SIGKILL");
  } else {
    process.kill(-process.pid, "SIGKILL");
  }
};
if (process.send && process.env.LUDO_TEST_OWNER_PID && !process.env.NODE_TEST_CONTEXT) {
  // Nested fixture runners have their own groups. EOF from their owner must
  // tear those groups down even if the owner was killed without running hooks.
  if (!process.connected || process.env.LUDO_TEST_OWNER_PID !== String(process.ppid)) lostOwner();
  process.once("disconnect", lostOwner);
  process.channel?.unref();
}

export default async function* fileEvidence(events) {
  const files = {};
  for await (const { type, data } of events) {
    if (!["test:pass", "test:fail"].includes(type) || !data.file) continue;
    if (data.details && data.details.type !== "test") continue;
    const file = toPath(data.entryFile ?? data.file);
    const name = toPath(data.name);
    // Node invents a passing file-level test for a module with no tests.
    if (resolve(name) === resolve(file)) continue;
    const counts = files[file] ??= { tests: 0, pass: 0, fail: 0, skipped: 0, todo: 0 };
    counts.tests++;
    if (data.skip) counts.skipped++;
    else if (data.todo) counts.todo++;
    else counts[type === "test:pass" ? "pass" : "fail"]++;
  }
  process.off("disconnect", lostOwner);
  yield JSON.stringify(files);
}
