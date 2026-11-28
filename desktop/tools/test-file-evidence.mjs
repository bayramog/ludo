import { resolve } from "node:path";

export default async function* fileEvidence(events) {
  const files = {};
  for await (const { type, data } of events) {
    if (!["test:pass", "test:fail"].includes(type) || !data.file
      || data.details.type !== "test") continue;
    // Node invents a passing file-level test for a module with no tests.
    if (resolve(data.name) === resolve(data.file)) continue;
    const counts = files[data.entryFile ?? data.file] ??= { tests: 0, pass: 0, fail: 0, skipped: 0, todo: 0 };
    counts.tests++;
    if (data.skip) counts.skipped++;
    else if (data.todo) counts.todo++;
    else counts[type === "test:pass" ? "pass" : "fail"]++;
  }
  yield JSON.stringify(files);
}
