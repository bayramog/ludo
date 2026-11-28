import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest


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

    def test_incomplete_archived_plan_is_rejected(self):
        for remaining in (0, 241):
            with self.subTest(remaining=remaining):
                catalog = copy.deepcopy(self.catalog)
                tracking = copy.deepcopy(self.tracking)
                catalog["issues"] = catalog["issues"][:remaining]
                tracking["issues"] = {
                    issue_id: receipt for issue_id, receipt in tracking["issues"].items()
                    if issue_id in {issue["id"] for issue in catalog["issues"]} | {"EPIC"}
                }
                with self.assertRaisesRegex(ValueError, "all 242"):
                    VERIFY.validate_tracking(catalog, tracking)

    def test_invalid_receipt_numbers_are_rejected(self):
        for collection, path in (("milestones", "milestone"), ("issues", "issues")):
            for number in (0, -1, True, "2", 2.5):
                with self.subTest(collection=collection, number=number):
                    tracking = copy.deepcopy(self.tracking)
                    receipt = next(iter(tracking[collection].values()))
                    receipt["number"] = number
                    receipt["url"] = f"https://github.com/bayramog/ludo/{path}/{number}"
                    with self.assertRaisesRegex(ValueError, "positive integer"):
                        VERIFY.validate_tracking(self.catalog, tracking)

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
        self.catalog["issues"][-1] = copy.deepcopy(self.catalog["issues"][0])
        with self.assertRaisesRegex(ValueError, "Duplicate plan ID"):
            VERIFY.validate_tracking(self.catalog, self.tracking)


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="Ludo tracking \u00fc ")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.git("init", "--quiet")
        self.tree = self.git("mktree", input="")
        fork = self.commit("fork")
        beta = self.commit("beta.33")
        upstream = self.commit("upstream", beta)
        paths = self.commit("paths", fork)
        fork_dev = self.commit("fork merge", paths, beta)
        integration = self.commit("integration", fork_dev, upstream)
        self.git("update-ref", "HEAD", integration)
        self.baseline = {
            "fork_dev": fork_dev,
            "upstream_dev": upstream,
            "upstream_beta33": beta,
            "integration_base": integration,
            "historical_beta33_merge": {
                "commit": self.commit("historical", fork, beta),
                "parents": [fork, beta],
            },
            "merges": [
                {"commit": fork_dev, "parents": [paths, beta]},
                {"commit": integration, "parents": [fork_dev, upstream]},
            ],
        }

    def git(self, *args, input=None):
        return subprocess.check_output(
            ["git", "-c", "user.name=Tracking Test", "-c", "user.email=test@example.invalid",
             "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main", *args],
            cwd=self.root, input=input, text=True,
        ).strip()

    def commit(self, message, *parents):
        args = ["commit-tree", self.tree, "-m", message]
        for parent in parents:
            args.extend(["-p", parent])
        return self.git(*args)

    def test_preserved_history_passes_in_unicode_spaced_checkout(self):
        VERIFY.validate_baseline(self.baseline, self.root)

    def test_incorrect_merge_parents_are_rejected(self):
        self.baseline["merges"][0]["parents"].reverse()
        with self.assertRaisesRegex(ValueError, "Merge parents differ"):
            VERIFY.validate_baseline(self.baseline, self.root)

    def test_missing_merge_records_are_rejected(self):
        self.baseline["merges"] = []
        with self.assertRaisesRegex(ValueError, "merge records"):
            VERIFY.validate_baseline(self.baseline, self.root)

    def test_missing_sources_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Missing baseline"):
            VERIFY.validate_baseline({"merges": [], "required_ancestors": []}, self.root)

    def test_named_sources_cannot_drift_from_merge(self):
        self.baseline["upstream_dev"] = self.baseline["upstream_beta33"]
        with self.assertRaisesRegex(ValueError, "named sources"):
            VERIFY.validate_baseline(self.baseline, self.root)

    def test_revision_expressions_are_not_commit_identities(self):
        self.baseline["upstream_dev"] = "HEAD"
        with self.assertRaisesRegex(ValueError, "full commit SHAs"):
            VERIFY.validate_baseline(self.baseline, self.root)

    def test_missing_ancestor_fails_instead_of_reporting_success(self):
        self.baseline["historical_beta33_merge"]["parents"][0] = self.commit("unrelated fork")
        with self.assertRaises(subprocess.CalledProcessError):
            VERIFY.validate_baseline(self.baseline, self.root)

    def test_checkout_without_integration_is_rejected(self):
        self.git("update-ref", "HEAD", self.baseline["fork_dev"])
        with self.assertRaises(subprocess.CalledProcessError):
            VERIFY.validate_baseline(self.baseline, self.root)


class ReadbackTests(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads((DOCS / "issue-catalog.json").read_text(encoding="utf-8"))
        self.tracking = json.loads((DOCS / "tracking.json").read_text(encoding="utf-8"))
        self.repository = {"full_name": "bayramog/ludo", "fork": True, "has_issues": True}
        self.milestones = [
            {"number": receipt["number"], "html_url": receipt["url"], "title": f"{phase} - phase"}
            for phase, receipt in self.tracking["milestones"].items()
        ]
        self.records = []
        for issue in self.catalog["issues"]:
            receipt = self.tracking["issues"][issue["id"]]
            dependencies = ", ".join(
                f"{dependency} #{self.tracking['issues'][dependency]['number']}"
                for dependency in issue["dependencies"]
            ) if issue["dependencies"] else "None; program entry point."
            self.records.append({
                "number": receipt["number"], "html_url": receipt["url"],
                "title": issue["title"],
                "milestone": {"number": self.tracking["milestones"][issue["milestone"]]["number"]},
                "body": f"## Dependencies\r\n\r\n{dependencies}\r\n\r\n## Acceptance evidence\r\n",
            })
        epic = self.tracking["issues"]["EPIC"]
        self.records.append({
            "number": epic["number"], "html_url": epic["url"],
            "body": "\n".join(f"- [ ] #{issue['number']}" for issue in self.records),
        })

    def validate(self):
        VERIFY.validate_readback(
            self.catalog, self.tracking, self.repository, self.milestones, self.records
        )

    def test_returned_assignments_and_crlf_body_graph_pass(self):
        self.validate()

    def test_disabled_issues_are_rejected(self):
        self.repository["has_issues"] = False
        with self.assertRaisesRegex(ValueError, "Issues enabled"):
            self.validate()

    def test_returned_milestone_drift_is_rejected(self):
        self.records[0]["milestone"]["number"] = 2
        with self.assertRaisesRegex(ValueError, "title or milestone"):
            self.validate()

    def test_wrong_dependency_issue_link_is_rejected(self):
        self.records[1]["body"] = self.records[1]["body"].replace("#2", "#3")
        with self.assertRaisesRegex(ValueError, "dependency links"):
            self.validate()

    def test_missing_issue_or_pull_request_is_not_a_receipt(self):
        for pull_request in (False, True):
            with self.subTest(pull_request=pull_request):
                records = copy.deepcopy(self.records)
                if pull_request:
                    records[0]["pull_request"] = {}
                else:
                    del records[0]
                with self.assertRaisesRegex(ValueError, "Returned issue"):
                    VERIFY.validate_readback(
                        self.catalog, self.tracking, self.repository, self.milestones, records
                    )

    def test_incomplete_epic_is_rejected(self):
        self.records[-1]["body"] = "- [ ] #2"
        with self.assertRaisesRegex(ValueError, "epic"):
            self.validate()


if __name__ == "__main__":
    unittest.main()
