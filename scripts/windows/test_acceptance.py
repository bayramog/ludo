"""Fail-closed acceptance contracts, runnable on Windows and POSIX."""
import copy
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import acceptance

COMMIT = "a" * 40
MATRIX = {"schema_version": 1, "systems": [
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

    def test_inventory_rejects_coverage_loss_and_duplicate_issue_receipts(self):
        root = Path(__file__).resolve().parents[2]
        matrix = json.loads((root / "docs/windows/support-matrix.json").read_text(encoding="utf-8"))
        tracking = json.loads((root / "docs/windows/tracking.json").read_text(encoding="utf-8"))
        acceptance.validate_inventory(matrix, tracking)
        for mutate in ("duplicate-row", "missing-issue", "empty-libretro", "duplicate-issue-number"):
            with self.subTest(mutate=mutate):
                changed_matrix, changed_tracking = copy.deepcopy(matrix), copy.deepcopy(tracking)
                if mutate == "duplicate-row":
                    changed_matrix["systems"].append(copy.deepcopy(matrix["systems"][0]))
                elif mutate == "missing-issue":
                    del changed_tracking["issues"]["CORE-snes9x"]
                elif mutate == "empty-libretro":
                    backend = next(b for r in changed_matrix["systems"] if r["scope"] == "included"
                                   for b in r["variants"] if b["emulator"] == "libretro")
                    backend["core"] = None
                else:
                    changed_tracking["issues"]["CORE-snes9x"] = copy.deepcopy(
                        changed_tracking["issues"]["CORE-mgba"])
                with self.assertRaises(ValueError):
                    acceptance.validate_inventory(changed_matrix, changed_tracking)

    def test_malformed_or_unknown_evidence_fields_are_rejected(self):
        subject = "save:included/emu/one"
        self.claim(subject)
        for mutate in ("ledger-typo", "proof-not-object", "proof-typo", "record-typo",
                       "unhashable-subject", "unhashable-reference", "markdown-id"):
            with self.subTest(mutate=mutate):
                ledger = copy.deepcopy(self.ledger)
                if mutate == "ledger-typo":
                    ledger["varaints"] = {}
                elif mutate == "proof-not-object":
                    ledger["evidence"][subject] = []
                elif mutate == "proof-typo":
                    ledger["evidence"][subject]["reslut"] = "fail"
                elif mutate == "record-typo":
                    ledger["variants"]["included/emu/one"]["save"]["stats"] = "open"
                elif mutate == "unhashable-subject":
                    ledger["evidence"][subject]["subjects"] = [{}]
                elif mutate == "unhashable-reference":
                    ledger["variants"]["included/emu/one"]["save"]["evidence"] = [{}]
                else:
                    ledger["evidence"]["fake | supported\n"] = ledger["evidence"].pop(subject)
                with self.assertRaises(ValueError):
                    acceptance.audit(MATRIX, ledger)

    def test_duplicate_json_keys_cannot_hide_a_recorded_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "ledger.json"
            path.write_text('{"result": "fail", "result": "pass"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
                acceptance.load_json(path)

    def test_artifact_links_reject_userinfo_and_report_breaking_characters(self):
        proof = self.claim("save:included/emu/one")
        for link in ("http://example.test/proof", "https://@example.test/proof",
                     "https://:redacted@example.test/proof", "https://example.test/a\nb",
                     "https://example.test/a\x00b", "https://example.test/a|b"):
            with self.subTest(link=link):
                proof["artifacts"] = [link]
                with self.assertRaisesRegex(ValueError, "HTTPS artifact link"):
                    acceptance.audit(MATRIX, self.ledger)

    def test_inventory_fingerprint_survives_crlf_but_not_content_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "inventory.json"
            path.write_bytes(b'{"systems": []}\n')
            digest = acceptance.inventory_digest(path.read_bytes())
            path.write_bytes(b'{"systems": []}\r\n')
            self.assertEqual(acceptance.inventory_digest(path.read_bytes()), digest)
            path.write_bytes(b'{"systems": [{}]}\r\n')
            self.assertNotEqual(acceptance.inventory_digest(path.read_bytes()), digest)

    def test_failed_report_replace_preserves_previous_file_and_closes_temporary(self):
        with tempfile.TemporaryDirectory(prefix="ludo \u00e9 %50 ") as temp:
            path = Path(temp) / "report.md"
            path.write_text("previous", encoding="utf-8")
            with patch("acceptance.os.replace", side_effect=PermissionError("sharing violation")):
                with self.assertRaises(PermissionError):
                    acceptance.write_generated_file(path, "replacement\n")
            self.assertEqual(path.read_text(encoding="utf-8"), "previous")
            self.assertEqual(list(Path(temp).iterdir()), [path])
            with self.assertRaises(UnicodeEncodeError):
                acceptance.write_generated_file(path, "invalid surrogate \ud800")
            self.assertEqual(path.read_text(encoding="utf-8"), "previous")
            self.assertEqual(list(Path(temp).iterdir()), [path])
            acceptance.write_generated_file(path, "replacement\n")
            self.assertEqual(path.read_bytes(), b"replacement\n")

    def test_cli_accepts_crlf_checkout_in_unicode_spaced_path_and_writes_lf(self):
        with tempfile.TemporaryDirectory(prefix="ludo \u00e9 %50 ") as temp:
            root = Path(temp)
            docs = root / "docs/windows"
            docs.mkdir(parents=True)
            for name in ("support-matrix.json", "tracking.json", "acceptance-evidence.json",
                         "acceptance-matrix.md"):
                raw = (acceptance.ROOT / "docs/windows" / name).read_bytes()
                (docs / name).write_bytes(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
            with patch("acceptance.ROOT", root):
                with patch("sys.argv", ["acceptance"]):
                    self.assertEqual(acceptance.main(), 0)
                with patch("sys.argv", ["acceptance", "--write-report"]):
                    self.assertEqual(acceptance.main(), 0)
            self.assertNotIn(b"\r\n", (docs / "acceptance-matrix.md").read_bytes())

    def test_concurrent_inventory_rebind_cannot_accept_a_different_loaded_snapshot(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            docs = root / "docs/windows"
            docs.mkdir(parents=True)
            for name in ("support-matrix.json", "tracking.json", "acceptance-evidence.json",
                         "acceptance-matrix.md"):
                (docs / name).write_bytes((acceptance.ROOT / "docs/windows" / name).read_bytes())
            load_json = acceptance.load_json

            def rebind_during_read(path):
                ledger = load_json(path)
                if path.name == "acceptance-evidence.json":
                    inventory = docs / "support-matrix.json"
                    changed = load_json(inventory)
                    changed["systems"] = [row for row in changed["systems"] if row["id"] != "snes"]
                    inventory.write_text(json.dumps(changed), encoding="utf-8")
                    ledger["inventory_sha256"] = acceptance.inventory_digest(inventory.read_bytes())
                return ledger

            with patch("acceptance.ROOT", root), patch("sys.argv", ["acceptance"]), \
                    patch("acceptance.load_json", side_effect=rebind_during_read):
                self.assertEqual(acceptance.main(), 2)

    def test_final_gate_rejects_a_complete_ledger_for_another_integration_commit(self):
        for check in acceptance.audit(MATRIX, self.ledger):
            subject = check["subject"]
            if subject.startswith("mapping:"):
                self.claim(subject, kind="authoritative", status="resolved")
            else:
                self.claim(subject, os_name=acceptance.FLOWS.get(
                    subject.removeprefix("flow:"), "Windows 11 x64"))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            docs = root / "docs/windows"
            docs.mkdir(parents=True)
            matrix = copy.deepcopy(MATRIX)
            matrix["systems"][1]["scope_reason"] = "Fixture exclusion"
            tracking = {"schema_version": 1, "repository": "bayramog/ludo", "issues": {
                "CORE-core": {"number": 1, "url": "https://github.com/bayramog/ludo/issues/1"},
                "EMU-emu": {"number": 2, "url": "https://github.com/bayramog/ludo/issues/2"},
            }}
            for name, value in (("support-matrix", matrix), ("tracking", tracking)):
                (docs / f"{name}.json").write_text(json.dumps(value), encoding="utf-8")
            self.ledger["inventory_sha256"] = acceptance.inventory_digest(
                (docs / "support-matrix.json").read_bytes())
            ledger = docs / "acceptance-evidence.json"
            ledger.write_text(json.dumps(self.ledger), encoding="utf-8")
            report = docs / "report.md"
            base_args = ["acceptance", "--ledger", str(ledger), "--report", str(report)]
            with patch("acceptance.ROOT", root):
                with patch("sys.argv", base_args + ["--write-report"]):
                    self.assertEqual(acceptance.main(), 0)
                for commit, result in ((COMMIT, 0), ("b" * 40, 1)):
                    with patch("sys.argv", base_args + ["--require-complete", "--expected-commit", commit]):
                        output = io.StringIO()
                        with redirect_stdout(output):
                            self.assertEqual(acceptance.main(), result)
                        if result:
                            self.assertNotIn("acceptance COMPLETE", output.getvalue())

    def test_generator_rejects_changed_source_without_overwriting_inventory(self):
        script = Path(__file__).with_name("generate-plan.py")
        with tempfile.TemporaryDirectory(prefix="ludo \u00e9 %50 ") as temp:
            source, output = Path(temp) / "source.cfg", Path(temp) / "inventory.json"
            source.write_text("<systemList/>", encoding="utf-8")
            output.write_text("previous inventory", encoding="utf-8")
            result = subprocess.run([sys.executable, str(script), "--source", str(source),
                                     "--output", str(output)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Source differs", result.stderr)
            self.assertEqual(output.read_text(encoding="utf-8"), "previous inventory")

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
