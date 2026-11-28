"""Fail-closed acceptance contracts, runnable on Windows and POSIX."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import acceptance

COMMIT = "a" * 40
MATRIX = {"systems": [
    {"id": "included", "scope": "included", "backends": [
        {"emulator": "libretro", "cores": ["core"], "tracking_ids": ["CORE-core"]},
        {"emulator": "emu", "cores": ["one", "two"], "tracking_ids": ["EMU-emu"]},
    ]},
    {"id": "excluded", "scope": "excluded", "backends": []},
]}


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.ledger = {"schema_version": 1, "target_commit": COMMIT,
                       "rows": {}, "variants": {}, "flows": {}, "evidence": {}}

    def claim(self, subject, kind="live", status="supported", os_name="Windows 11 x64"):
        proof = {"kind": kind, "result": "pass", "commit": COMMIT, "os": os_name,
                 "versions": {"python": "3.13", "emulator": "fixture-1"},
                 "procedure": "Fixture round trip; not real device evidence",
                 "subjects": [subject], "artifacts": ["https://example.test/evidence"]}
        self.ledger["evidence"][subject] = proof
        record = {"status": status, "evidence": [subject]}
        category, key = subject.split(":", 1)
        if category == "mapping":
            record["platform_id"] = 12
            self.ledger["rows"][key] = record
        elif category == "flow":
            self.ledger["flows"][key] = record
        else:
            self.ledger["variants"].setdefault(key, {})[category] = record
        return proof

    def test_missing_inventory_cases_stay_open_and_standalone_cores_are_distinct(self):
        checks = acceptance.audit(MATRIX, self.ledger)
        self.assertEqual(len(checks), 1 + 3 * 3 + len(acceptance.FLOWS))
        self.assertFalse(any(check["done"] for check in checks))
        self.assertEqual(set(acceptance.variants(MATRIX)), {
            "included/libretro/core", "included/emu/one", "included/emu/two"})

    def test_automated_failed_stale_or_wrong_os_evidence_cannot_pass_live_gate(self):
        subject = "save:included/libretro/core"
        proof = self.claim(subject)
        for field, value in (("kind", "automated"), ("result", "fail"),
                             ("commit", "b" * 40), ("os", "macOS")):
            with self.subTest(field=field):
                original = proof[field]
                proof[field] = value
                checks = acceptance.audit(MATRIX, self.ledger)
                self.assertFalse(next(c["done"] for c in checks if c["subject"] == subject))
                proof[field] = original
        self.assertTrue(next(c["done"] for c in acceptance.audit(MATRIX, self.ledger)
                             if c["subject"] == subject))

    def test_native_not_applicable_needs_authoritative_proof_not_missing_ludo_support(self):
        subject = "savestate:included/emu/one"
        proof = self.claim(subject, status="native-not-applicable")
        self.assertFalse(any(c["done"] for c in acceptance.audit(MATRIX, self.ledger)))
        proof["kind"] = "authoritative"
        self.assertTrue(any(c["done"] for c in acceptance.audit(MATRIX, self.ledger)))
        self.claim("flow:external-launch", status="native-not-applicable")
        with self.assertRaisesRegex(ValueError, "Unknown status"):
            acceptance.audit(MATRIX, self.ledger)

    def test_mapping_requires_actual_romm_id_and_authoritative_evidence(self):
        self.claim("mapping:included", kind="authoritative", status="resolved")
        self.assertTrue(any(c["done"] for c in acceptance.audit(MATRIX, self.ledger)))
        for invalid in (None, True, 0, "frontend-platform-slug"):
            self.ledger["rows"]["included"]["platform_id"] = invalid
            with self.assertRaisesRegex(ValueError, "positive RomM platform ID"):
                acceptance.audit(MATRIX, self.ledger)

    def test_evidence_must_name_individual_variant(self):
        self.claim("save:included/emu/one")
        self.ledger["variants"]["included/emu/two"] = copy.deepcopy(
            self.ledger["variants"]["included/emu/one"])
        with self.assertRaisesRegex(ValueError, "does not name"):
            acceptance.audit(MATRIX, self.ledger)

    def test_linked_failure_is_not_hidden_by_another_pass(self):
        subject = "save:included/emu/one"
        proof = self.claim(subject)
        failed = copy.deepcopy(proof)
        failed["result"] = "fail"
        self.ledger["evidence"]["failed-attempt"] = failed
        self.ledger["variants"]["included/emu/one"]["save"]["evidence"].append("failed-attempt")
        check = next(c for c in acceptance.audit(MATRIX, self.ledger) if c["subject"] == subject)
        self.assertFalse(check["done"])
        self.assertIn("recorded failure", check["reason"])

    def test_unknown_excluded_and_typo_records_are_rejected(self):
        for category, key in (("rows", "excluded"), ("variants", "unknown"),
                              ("flows", "external-launch-typo")):
            with self.subTest(category=category):
                self.ledger[category][key] = {}
                with self.assertRaisesRegex(ValueError, "Unknown or excluded"):
                    acceptance.audit(MATRIX, self.ledger)
                self.ledger[category].clear()
        self.ledger["variants"]["included/emu/one"] = {"svae": {}}
        with self.assertRaisesRegex(ValueError, "Unknown variant capability"):
            acceptance.audit(MATRIX, self.ledger)

    def test_unknown_status_missing_links_and_incomplete_versions_are_errors(self):
        subject = "save:included/emu/one"
        proof = self.claim(subject)
        for field, value in (("artifacts", []), ("versions", {}), ("commit", "short"),
                             ("subjects", ["save:excluded/emu/one"])):
            with self.subTest(field=field):
                original = proof[field]
                proof[field] = value
                with self.assertRaises(ValueError):
                    acceptance.audit(MATRIX, self.ledger)
                proof[field] = original
        self.ledger["variants"]["included/emu/one"]["save"]["status"] = "unknown"
        with self.assertRaisesRegex(ValueError, "Unknown status"):
            acceptance.audit(MATRIX, self.ledger)

    def test_complete_fixture_requires_every_case_and_same_commit_linux_regressions(self):
        for check in acceptance.audit(MATRIX, self.ledger):
            subject = check["subject"]
            if subject.startswith("mapping:"):
                self.claim(subject, kind="authoritative", status="resolved")
            else:
                os_name = acceptance.FLOWS.get(subject.removeprefix("flow:"), "Windows 11 x64")
                self.claim(subject, os_name=os_name)
        self.assertTrue(all(c["done"] for c in acceptance.audit(MATRIX, self.ledger)))
        self.ledger["target_commit"] = "b" * 40
        self.assertFalse(all(c["done"] for c in acceptance.audit(MATRIX, self.ledger)))

    def test_issue_rollup_requires_mapping_as_well_as_variant_evidence(self):
        matrix = copy.deepcopy(MATRIX)
        matrix["systems"][1]["scope_reason"] = "Fixture exclusion"
        tracking = {"issues": {
            "CORE-core": {"url": "https://example.test/core"},
            "EMU-emu": {"url": "https://example.test/emu"},
        }}
        for cap in ("save", "savestate", "launch-sync"):
            self.claim(f"{cap}:included/libretro/core")
        report = acceptance.render(matrix, tracking, self.ledger,
                                   acceptance.audit(matrix, self.ledger))
        self.assertIn("| [CORE-core](https://example.test/core) | 1 | 0 |", report)
        self.claim("mapping:included", kind="authoritative", status="resolved")
        report = acceptance.render(matrix, tracking, self.ledger,
                                   acceptance.audit(matrix, self.ledger))
        self.assertIn("| [CORE-core](https://example.test/core) | 1 | 1 |", report)

    def test_checked_in_inventory_has_all_rows_issues_and_variants(self):
        root = Path(__file__).resolve().parents[2]
        matrix = json.loads((root / "docs/windows/support-matrix.json").read_text(encoding="utf-8"))
        tracking = json.loads((root / "docs/windows/tracking.json").read_text(encoding="utf-8"))
        acceptance.validate_inventory(matrix, tracking)
        self.assertEqual(len(matrix["systems"]), 244)
        self.assertEqual(sum(r["scope"] == "included" for r in matrix["systems"]), 173)
        self.assertEqual(len(acceptance.variants(matrix)), 613)
        self.assertEqual(len(set(acceptance.variants(matrix).values())), 217)

    def test_cli_stale_report_and_final_gate_exit_codes(self):
        with tempfile.TemporaryDirectory(prefix="ludo acceptance %50 ") as temp:
            report = Path(temp) / "report.md"
            with patch("sys.argv", ["acceptance", "--report", str(report), "--write-report"]):
                self.assertEqual(acceptance.main(), 0)
            with patch("sys.argv", ["acceptance", "--report", str(report), "--require-complete"]):
                self.assertEqual(acceptance.main(), 1)
            report.write_text("stale", encoding="utf-8")
            with patch("sys.argv", ["acceptance", "--report", str(report)]):
                self.assertEqual(acceptance.main(), 2)


if __name__ == "__main__":
    unittest.main()
