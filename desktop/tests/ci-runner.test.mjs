import test from "node:test";
import assert from "node:assert/strict";
import { testCounts, testsPassed } from "../tools/test-ci.mjs";

test("CI accepts complete TAP counts with Windows line endings", () => {
  const counts = testCounts("# tests 2\r\n# pass 2\r\n# fail 0\r\n# cancelled 0\r\n# skipped 0\r\n");
  assert.equal(testsPassed(counts), true);
});

test("CI rejects zero tests, skipped rendering, failures and incomplete evidence", () => {
  const passed = { tests: 2, pass: 2, fail: 0, cancelled: 0, skipped: 0 };
  for (const counts of [
    { ...passed, tests: 0, pass: 0 },
    { ...passed, pass: 1, skipped: 1 },
    { ...passed, pass: 1, fail: 1 },
    { ...passed, pass: 1, cancelled: 1 },
  ]) assert.equal(testsPassed(counts), false);
  assert.throws(() => testCounts("# tests 2\n# pass 2\n"));
  assert.throws(() => testCounts("# tests 2\n# tests 2\n"));
});
