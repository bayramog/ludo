import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "compat_baseline", Path(__file__).resolve().parents[1] / "compat_baseline.py",
)
baseline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline)


class BaselineTests(unittest.TestCase):
    def test_individual_engine_failures_override_misleading_exit_zero(self):
        output = "test_paths.py PASS\ntest_title_ids.py FAIL\n    ok check in failed file\n"
        measured = baseline.counts(output)
        self.assertEqual(measured["engine_failed_files"], ["test_title_ids.py"])
        self.assertNotIn("custom_checks_passed", measured)
        self.assertEqual(baseline.result_status(0, output, measured, True), "failed")

    def test_skipped_or_empty_execution_never_passes(self):
        for output in ("", "# pass 0\n# skipped 1\n", "3 passed, 1 skipped",
                       "# pass 1\n# cancelled 1\n", "# pass 1\n# todo 1\n",
                       "3 passed, 1 xfailed",
                       "15 passed\nSKIP unsupported platform",
                       "Ran 3 tests in 0.1s\nOK (skipped=1)\n",
                       "Ran 3 tests in 0.1s\n",
                       "# tests 12\n# pass 11\n# fail 0\n",
                       "Ran 3 tests in 0.1s\nFAILED (unexpected successes=1)\n",
                       "[routes.render] no build at dist"):
            with self.subTest(output=output):
                self.assertEqual(
                    baseline.result_status(0, output, baseline.counts(output), True),
                    "incomplete",
                )

    def test_case_and_file_counts_are_separate(self):
        output = "257 passed in 1.0s\n# tests 12\n# pass 11\n# fail 1\n# skipped 0\n"
        measured = baseline.counts(output)
        self.assertEqual(measured["pytest_passed"], 257)
        self.assertEqual(measured["node_fail"], 1)
        self.assertNotIn("engine_files_passed", measured)
        self.assertEqual(baseline.result_status(0, output, measured, True), "failed")

    def test_unittest_completion_is_counted_without_borrowing_ok_lines(self):
        output = "test_lock ... ok\nok\nRan 19 tests in 1.2s\n\nOK\n"
        measured = baseline.counts(output)
        self.assertEqual(measured, {"unittest_cases": 19})
        self.assertEqual(baseline.result_status(0, output, measured, True), "automated-only")

    def test_unittest_failure_cannot_be_hidden_by_exit_zero(self):
        output = "Ran 3 tests in 0.1s\nFAILED (failures=1, errors=1)\n"
        self.assertEqual(
            baseline.result_status(0, output, baseline.counts(output), True), "failed",
        )

    def test_collector_does_not_borrow_failures_from_negative_child_tests(self):
        inner = ('ok check\nFAIL expected negative check\nSKIP expected negative check\n'
                 'Ran 1 test in 0.1s\nFAILED (failures=1, errors=1)\n')
        for final, expected, measured in (
                ('OK', 'automated-only', {'unittest_cases': 53}),
                ('OK (skipped=3)', 'incomplete',
                 {'unittest_cases': 53, 'unittest_skipped': 3}),
                ('FAILED (errors=2)', 'failed',
                 {'unittest_cases': 53, 'unittest_errors': 2})):
            with self.subTest(final=final):
                output = inner + f'Ran 53 tests in 1.0s\n{final}\n'
                self.assertEqual(baseline.counts(output), measured)
                self.assertEqual(baseline.result_status(0, output, measured, True), expected)

    def test_failed_engine_without_structural_report_stays_failed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(baseline, 'inventory', return_value={}), \
                    patch.object(baseline, 'commands', return_value=[
                        ('engine', root, [sys.executable, '-c', 'raise SystemExit(2)'])]), \
                    patch.object(baseline, 'ROOT', root):
                destination = root / 'evidence'
                self.assertEqual(baseline.collect(['engine'], destination), 1)
            result = json.loads((destination / 'summary.json').read_text())['results'][0]
            self.assertEqual(result['returncode'], 2)
            self.assertEqual(result['status'], 'failed')

    def test_node_spec_reporter_counts_are_not_treated_as_empty(self):
        output = "\x1b[32m\u2139 tests 12\x1b[0m\r\n\u2139 pass 12\r\n\u2139 fail 0\r\n\u2139 skipped 0\r\n"
        measured = baseline.counts(output)
        self.assertEqual(measured["node_pass"], 12)
        self.assertEqual(baseline.result_status(0, output, measured, True), "automated-only")

    def test_log_messages_are_not_pytest_completion(self):
        output = "fixture says 12 passed before the test runner starts\n"
        self.assertEqual(
            baseline.result_status(0, output, baseline.counts(output), True), "incomplete",
        )

    def test_custom_failures_override_successful_checks_and_zero_exit(self):
        output = "ok first check\nFAIL second check: got=False want=True\n"
        self.assertEqual(
            baseline.result_status(0, output, baseline.counts(output), True), "failed",
        )

    def test_bare_script_completion_is_not_invented_case_counts(self):
        output = "ok\n"
        measured = baseline.counts(output)
        self.assertEqual(measured, {"custom_scripts_completed": 1})
        self.assertEqual(baseline.result_status(0, output, measured, True), "automated-only")
        output = "skip: native library unavailable\nok\n"
        self.assertEqual(
            baseline.result_status(0, output, baseline.counts(output), True), "incomplete",
        )

    def test_launch_error_is_retained_and_does_not_prevent_remaining_commands(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            selected = [
                ("missing", root, [str(root / "nonexistent")]),
                ("missing-manager", root, [None, "run", "test"]),
                ("success", root, [sys.executable, "-c", "print('1 passed')"]),
            ]
            with patch.object(baseline, "inventory", return_value={}), \
                    patch.object(baseline, "commands", return_value=selected), \
                    patch.object(baseline, "ROOT", root):
                destination = root / "evidence"
                self.assertEqual(baseline.collect(["app"], destination), 1)
                report = json.loads((destination / "summary.json").read_text())
                self.assertEqual([r["status"] for r in report["results"]],
                                 ["failed", "failed", "automated-only"])
                self.assertIsNone(report["results"][0]["returncode"])
                self.assertIn("Could not launch missing", (destination / "missing.log").read_text())

    def test_engine_structural_evidence_rejects_skips_and_empty_files(self):
        with tempfile.TemporaryDirectory(prefix="baseline spaces \u00f6\u011f ") as temp:
            root = Path(temp)
            tests = root / "tests"
            tests.mkdir()
            (tests / "test_skipped.py").write_text("print('skip: unsupported platform')\n")
            (tests / "test_empty.py").write_text("")
            (tests / "test_passed.py").write_text("print('ok actual check')\n")
            driver = """
import json
from pathlib import Path
import sys
logs = Path(sys.argv[sys.argv.index("--report-dir") + 1])
logs.mkdir()
results = [
    {"files": ["test_empty.py"], "status": "failed", "failure": "zero_tests", "evidence": {}},
    {"files": ["test_passed.py"], "status": "passed", "failure": None, "evidence": {"ok_lines": 1}},
    {"files": ["test_skipped.py"], "status": "failed", "failure": "unexpected_skip", "evidence": {"skipped": 1}},
]
(logs / "summary.json").write_text(json.dumps({
    "results": results, "selected_files": 3, "excluded": {}, "status": "failed",
}))
"""
            selected = [("engine", root, [sys.executable, "-c", driver])]
            with patch.object(baseline, "inventory", return_value={}), \
                    patch.object(baseline, "commands", return_value=selected), \
                    patch.object(baseline, "ROOT", root):
                destination = root / "evidence"
                self.assertEqual(baseline.collect(["engine"], destination), 1)
                report = json.loads((destination / "summary.json").read_text())
                result = report["results"][0]
                self.assertEqual(result["returncode"], 0)
                self.assertEqual(result["status"], "failed")
                self.assertEqual({f["name"]: f["status"] for f in result["files"]}, {
                    "test_empty.py": "failed", "test_passed.py": "automated-only",
                    "test_skipped.py": "failed",
                })
                self.assertEqual(result["counts"]["engine_failed_files"],
                                 ["test_empty.py", "test_skipped.py"])
                self.assertFalse((destination / "engine-files/test_skipped.py.log").exists())

    def test_native_exclusions_are_retained_without_counting_them_as_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            driver = """
import json
from pathlib import Path
import sys
logs = Path(sys.argv[sys.argv.index("--report-dir") + 1])
logs.mkdir()
(logs / "summary.json").write_text(json.dumps({
    "results": [{"files": ["test_portable.py"], "status": "passed",
                 "failure": None, "evidence": {"ok_lines": 1}}],
    "selected_files": 1, "status": "passed",
    "excluded": {"test_native.py": {"reason": "Native dependency unavailable", "issue": "#8"}},
}))
"""
            with patch.object(baseline, "inventory", return_value={}), \
                    patch.object(baseline, "commands", return_value=[
                        ("engine", root, [sys.executable, "-c", driver])]), \
                    patch.object(baseline, "ROOT", root):
                destination = root / "evidence"
                self.assertEqual(baseline.collect(["engine"], destination), 1)
            result = json.loads((destination / "summary.json").read_text())["results"][0]
            self.assertEqual(result["status"], "incomplete")
            self.assertIn("test_native.py", result["excluded"])
            self.assertEqual(result["counts"]["engine_files_passed"], 1)
            self.assertEqual(result["counts"]["engine_files_failed"], 0)

    def test_collect_keeps_failed_log_and_runs_remaining_commands(self):
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp) / "evidence"
            commands = [
                ("failure", Path(temp), [sys.executable, "-c", "print('failed'); exit(2)"]),
                ("success", Path(temp), [sys.executable, "-c", "print('1 passed')"]),
            ]
            with patch.object(baseline, "inventory", return_value={"live_acceptance": "not-performed"}), \
                    patch.object(baseline, "commands", return_value=commands), \
                    patch.object(baseline, "ROOT", Path(temp)):
                self.assertEqual(baseline.collect(["app"], destination), 1)
                self.assertEqual((destination / "failure.log").read_text(), "failed\n")
                self.assertTrue((destination / "success.log").exists())
                report = json.loads((destination / "summary.json").read_text())
                self.assertEqual([r["status"] for r in report["results"]],
                                 ["failed", "automated-only"])
                with self.assertRaises(FileExistsError):
                    baseline.collect(["app"], destination)


if __name__ == "__main__":
    unittest.main()
