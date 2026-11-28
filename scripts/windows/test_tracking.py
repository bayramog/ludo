import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch


DIRECTORY = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("verify_tracking", DIRECTORY / "verify-tracking.py")
VERIFY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFY)
DOCS = DIRECTORY.parents[1] / "docs" / "windows"


class TrackingTests(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads((DOCS / "issue-catalog.json").read_text(encoding="utf-8"))
        self.tracking = json.loads((DOCS / "tracking.json").read_text(encoding="utf-8"))

    def test_archived_plan_is_consistent(self):
        VERIFY.validate_tracking(self.catalog, self.tracking)

    def test_missing_receipt_or_epic_is_rejected(self):
        for issue_id in ("F0-01", "EPIC"):
            with self.subTest(issue_id=issue_id):
                tracking = copy.deepcopy(self.tracking)
                del tracking["issues"][issue_id]
                with self.assertRaisesRegex(ValueError, "Receipts"):
                    VERIFY.validate_tracking(self.catalog, tracking)

    def test_upstream_issue_url_is_rejected(self):
        self.tracking["issues"]["F0-01"]["url"] = "https://github.com/rommapp/ludo/issues/2"
        with self.assertRaisesRegex(ValueError, "issue URL"):
            VERIFY.validate_tracking(self.catalog, self.tracking)

    def test_unknown_milestone_is_rejected(self):
        self.catalog["issues"][0]["milestone"] = "F6"
        with self.assertRaisesRegex(ValueError, "Unknown milestone"):
            VERIFY.validate_tracking(self.catalog, self.tracking)

    def test_unknown_dependency_is_rejected(self):
        self.catalog["issues"][0]["dependencies"] = ["missing"]
        with self.assertRaisesRegex(ValueError, "Unknown dependency"):
            VERIFY.validate_tracking(self.catalog, self.tracking)

    def test_dependency_body_drift_is_rejected(self):
        self.catalog["issues"][1]["dependencies"] = []
        with self.assertRaisesRegex(ValueError, "body differs"):
            VERIFY.validate_tracking(self.catalog, self.tracking)

    def test_cycle_is_rejected(self):
        issue = self.catalog["issues"][0]
        issue["dependencies"] = ["F0-02"]
        issue["body"] = issue["body"].replace("None; program entry point.", "F0-02")
        with self.assertRaisesRegex(ValueError, "Dependency cycle"):
            VERIFY.validate_tracking(self.catalog, self.tracking)

    def test_duplicate_plan_id_is_rejected(self):
        self.catalog["issues"].append(copy.deepcopy(self.catalog["issues"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate plan ID"):
            VERIFY.validate_tracking(self.catalog, self.tracking)

    def test_incorrect_merge_parents_are_rejected(self):
        baseline = json.loads((DOCS / "baseline.json").read_text(encoding="utf-8"))
        with patch.object(VERIFY.subprocess, "check_output", return_value="wrong parents"):
            with self.assertRaisesRegex(ValueError, "Merge parents differ"):
                VERIFY.validate_baseline(baseline)

    def test_missing_ancestor_fails_instead_of_reporting_success(self):
        baseline = {"merges": [], "required_ancestors": ["missing"]}
        error = subprocess.CalledProcessError(1, ["git", "merge-base"])
        with patch.object(VERIFY.subprocess, "run", side_effect=error):
            with self.assertRaises(subprocess.CalledProcessError):
                VERIFY.validate_baseline(baseline)


if __name__ == "__main__":
    unittest.main()
