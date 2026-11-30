import test from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync, readFileSync, rmSync, existsSync } from "node:fs";
import { spawn } from "node:child_process";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { runTests, testCounts, testsPassed } from "../tools/test-ci.mjs";

test("CI accepts complete TAP counts with Windows line endings", () => {
  const counts = testCounts("# tests 2\r\n# pass 2\r\n# fail 0\r\n# cancelled 0\r\n# skipped 0\r\n# todo 0\r\n");
  assert.equal(testsPassed(counts), true);
});

test("CI rejects zero tests, skipped rendering, failures and incomplete evidence", () => {
  const passed = { tests: 2, pass: 2, fail: 0, cancelled: 0, skipped: 0, todo: 0 };
  for (const counts of [
    { ...passed, tests: 0, pass: 0 },
    { ...passed, pass: 1, skipped: 1 },
    { ...passed, pass: 1, fail: 1 },
    { ...passed, pass: 1, cancelled: 1 },
    { ...passed, todo: 1 },
  ]) assert.equal(testsPassed(counts), false);
  assert.throws(() => testCounts("# tests 2\n# pass 2\n"));
  assert.throws(() => testCounts("# tests 2\n# tests 2\n"));
});

test("CI cannot count an empty render file as a passing test", async () => {
  const cwd = mkdtempSync(join(tmpdir(), "ludo-ci-caf\u00e9 space-"));
  try {
    writeFileSync(join(cwd, "host.test.mjs"),
      "import test from 'node:test'; test('real contract', () => {});");
    writeFileSync(join(cwd, "render.test.mjs"), "export const unused = true;");
    const { report } = await runTests(["host.test.mjs", "render.test.mjs"], { cwd });
    assert.equal(report.status, "failed");
    assert.equal(report.failure, "missing_execution_evidence");
  } finally {
    rmSync(cwd, { recursive: true });
  }
});

test("CI rejects real skipped/todo cases and accepts executed cases with private names", async () => {
  const cwd = mkdtempSync(join(tmpdir(), "ludo-ci-"));
  try {
    for (const disposition of ["", ".skip", ".todo"]) {
      writeFileSync(join(cwd, "fixture.test.mjs"),
        `import test from 'node:test'; test${disposition}('private-fixture-value', () => {});`);
      const { report, stdout, stderr } = await runTests(["fixture.test.mjs"], { cwd });
      assert.equal(report.status, disposition ? "failed" : "passed", stdout + stderr);
      assert.equal(report.file_evidence["fixture.test.mjs"].tests, 1);
      assert.equal(JSON.stringify(report).includes("private-fixture-value"), false);
    }
  } finally {
    rmSync(cwd, { recursive: true });
  }
});

test("CI timeout kills the test process and its descendants", async () => {
  const cwd = mkdtempSync(join(tmpdir(), "ludo-ci-"));
  const ready = join(cwd, "ready"), survived = join(cwd, "survived");
  try {
    const descendant = `require('node:fs').writeFileSync(${JSON.stringify(ready)}, '');
      setTimeout(() => require('node:fs').writeFileSync(${JSON.stringify(survived)}, ''), 4000);`;
    writeFileSync(join(cwd, "fixture.test.mjs"), `
      import test from 'node:test';
      import { spawn } from 'node:child_process';
      test('hang with a descendant', async () => {
        spawn(process.execPath, ['-e', ${JSON.stringify(descendant)}], { stdio: 'inherit' });
        await new Promise(() => {});
      });`);
    const { report } = await runTests(["fixture.test.mjs"], { cwd, timeout: 3000 });
    assert.equal(existsSync(ready), true, "descendant never started");
    assert.equal(report.status, "failed");
    assert.equal(report.failure, "timeout");
    await new Promise((done) => setTimeout(done, 4100));
    assert.equal(existsSync(survived), false, "descendant escaped timeout cleanup");
  } finally {
    rmSync(cwd, { recursive: true });
  }
});

test("interrupting CI also stops its owned test process", async () => {
  const cwd = mkdtempSync(join(tmpdir(), "ludo-ci-"));
  const ready = join(cwd, "ready"), receipt = join(cwd, "receipt.json");
  let child;
  try {
    writeFileSync(join(cwd, "fixture.test.mjs"), `
      import test from 'node:test';
      import { writeFileSync } from 'node:fs';
      test('wait for interruption', async () => {
        writeFileSync(${JSON.stringify(ready)}, '');
        await new Promise((done) => setTimeout(done, 30_000));
      });`);
    writeFileSync(join(cwd, "wrapper.mjs"), `
      import { runTests } from ${JSON.stringify(new URL("../tools/test-ci.mjs", import.meta.url).href)};
      import { writeFileSync } from 'node:fs';
      process.on('message', () => process.emit('SIGTERM'));
      const { report } = await runTests(['fixture.test.mjs'], { cwd: ${JSON.stringify(cwd)} });
      writeFileSync(${JSON.stringify(receipt)}, JSON.stringify(report));
      process.disconnect();`);
    const env = { ...process.env };
    delete env.NODE_TEST_CONTEXT;
    child = spawn(process.execPath, [join(cwd, "wrapper.mjs")],
      { env, stdio: ["ignore", "ignore", "ignore", "ipc"] });
    const closed = new Promise((done, reject) => {
      child.once("error", reject);
      child.once("close", done);
    });
    const deadline = Date.now() + 10_000;
    while (!existsSync(ready)) {
      assert.ok(Date.now() < deadline, "test process never became ready");
      await new Promise((done) => setTimeout(done, 20));
    }
    // Windows TerminateProcess does not deliver a POSIX signal to Node.
    if (process.platform === "win32") child.send("interrupt");
    else child.kill("SIGTERM");
    await closed;
    const report = JSON.parse(readFileSync(receipt, "utf8"));
    assert.equal(report.status, "failed");
    assert.equal(report.failure, "interrupted");
  } finally {
    if (child?.exitCode === null && child.signalCode === null) child.kill("SIGTERM");
    rmSync(cwd, { recursive: true });
  }
});

test("nested CI groups cannot survive abrupt owner exit", async () => {
  const cwd = mkdtempSync(join(tmpdir(), "ludo-ci-"));
  const ready = join(cwd, "ready"), survived = join(cwd, "survived");
  let child;
  try {
    const descendant = `require('node:fs').writeFileSync(${JSON.stringify(ready)}, '');
      setTimeout(() => require('node:fs').writeFileSync(${JSON.stringify(survived)}, ''), 4000);`;
    writeFileSync(join(cwd, "fixture.test.mjs"), `
      import test from 'node:test';
      import { spawn } from 'node:child_process';
      test('hang in a nested group', async () => {
        spawn(process.execPath, ['-e', ${JSON.stringify(descendant)}], { stdio: 'inherit' });
        await new Promise(() => {});
      });`);
    writeFileSync(join(cwd, "wrapper.mjs"), `
      import { runTests } from ${JSON.stringify(new URL("../tools/test-ci.mjs", import.meta.url).href)};
      await runTests(['fixture.test.mjs'], { cwd: ${JSON.stringify(cwd)} });`);
    const env = { ...process.env };
    delete env.NODE_TEST_CONTEXT;
    child = spawn(process.execPath, [join(cwd, "wrapper.mjs")], { env, stdio: "ignore" });
    const closed = new Promise((done, reject) => {
      child.once("error", reject);
      child.once("close", done);
    });
    const deadline = Date.now() + 10_000;
    while (!existsSync(ready)) {
      assert.ok(Date.now() < deadline, "descendant never started");
      await new Promise((done) => setTimeout(done, 20));
    }
    child.kill("SIGKILL");
    await closed;
    await new Promise((done) => setTimeout(done, 4100));
    assert.equal(existsSync(survived), false, "nested group survived its owner");
  } finally {
    if (child?.exitCode === null && child.signalCode === null) child.kill("SIGKILL");
    rmSync(cwd, { recursive: true });
  }
});
