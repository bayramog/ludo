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

    def test_node_spec_reporter_counts_are_not_treated_as_empty(self):
        output = "\u2139 tests 12\n\u2139 pass 12\n\u2139 fail 0\n\u2139 skipped 0\n"
        measured = baseline.counts(output)
        self.assertEqual(measured["node_pass"], 12)
        self.assertEqual(baseline.result_status(0, output, measured, True), "automated-only")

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
