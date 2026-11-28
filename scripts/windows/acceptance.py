#!/usr/bin/env python3
"""Audit the pinned inventory; structural validity is not integration acceptance."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
FLOWS = {
    "clean-install-installer": "Windows 11 x64",
    "clean-install-portable": "Windows 11 x64",
    "upgrade-rollback": "Windows 11 x64",
    "two-device-round-trip": "Windows 11 x64",
    "external-launch": "Windows 11 x64",
    "offline-recovery": "Windows 11 x64",
    "retrobat-export": "Windows 11 x64",
    "es-de-export": "Windows 11 x64",
    "emudeck-resolution": "Windows 11 x64",
    "linux-desktop-regression": "Linux",
    "decky-regression": "Linux",
}
SHA = re.compile(r"[0-9a-f]{40}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def object_fields(value, required, optional=(), name="record"):
    require(isinstance(value, dict), f"{name} must be an object")
    require(set(required) <= set(value) <= set(required) | set(optional),
            f"Missing or unknown {name} fields")


def parse_json(content):
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"Duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(content, object_pairs_hook=unique_keys)


def load_json(path):
    return parse_json(path.read_text(encoding="utf-8"))


def inventory_digest(raw):
    # Git's Windows checkout may change LF to CRLF, but not inventory content.
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def write_generated_file(path, content):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def variants(matrix):
    matrix = acceptance_inventory(matrix)
    result = {}
    for row in matrix["systems"]:
        if row["scope"] != "included":
            continue
        for backend in row["backends"]:
            if backend.get("scope", "included") != "included":
                continue
            for core in backend["cores"] or [None]:
                issue = (f"CORE-{core}" if backend["emulator"] == "libretro"
                         else f"EMU-{backend['emulator']}")
                key = backend.get("id") or f"{row['id']}/{backend['emulator']}/{core or '-'}"
                require(key not in result, f"Duplicate launch variant: {key}")
                require(issue in backend["tracking_ids"], f"Missing tracking ID: {key}")
                result[key] = issue
    return result


def acceptance_inventory(matrix):
    """Project the owner's variant inventory without regenerating its scope."""
    if matrix.get("schema_version") != 2:
        return matrix
    systems = []
    pending = set()
    review = []
    for row in matrix["systems"]:
        backends = []
        for variant in row["variants"]:
            require(variant["scope"] in {"included", "excluded", "review-needed"},
                    f"Unknown variant scope: {variant['id']}")
            if variant["scope"] == "excluded":
                continue
            if variant["scope"] == "review-needed":
                review.append((variant["id"], variant["scope_reason"]))
                if variant["tracking_id"]:
                    pending.add(variant["tracking_id"])
            backends.append({
                "id": variant["id"], "scope": variant["scope"],
                "emulator": variant["emulator"],
                "cores": [variant["core"]] if variant["core"] else [],
                "tracking_ids": [variant["tracking_id"]] if variant["tracking_id"] else [],
            })
        systems.append({**row, "backends": backends})
    return {**matrix, "schema_version": 1, "systems": systems,
            "pending_tracking": pending, "scope_review": review}


def validate_inventory(matrix, tracking):
    matrix = acceptance_inventory(matrix)
    require(matrix["schema_version"] == 1, "Unsupported inventory schema")
    require(tracking["schema_version"] == 1 and tracking["repository"] == "bayramog/ludo",
            "Unsupported issue receipts")
    require(isinstance(matrix["systems"], list) and matrix["systems"],
            "Inventory needs system rows")
    require(isinstance(tracking["issues"], dict), "Issue receipts must be an object")
    for row in matrix["systems"]:
        require(isinstance(row, dict) and isinstance(row.get("id"), str) and row["id"],
                "Inventory row needs an ID")
        require(isinstance(row.get("backends"), list),
                f"Inventory backends must be a list: {row['id']}")
        for backend in row["backends"]:
            require(isinstance(backend, dict) and
                    isinstance(backend.get("emulator"), str) and backend["emulator"] and
                    isinstance(backend.get("cores"), list) and
                    all(isinstance(core, str) and core for core in backend["cores"]) and
                    isinstance(backend.get("tracking_ids"), list) and
                    all(isinstance(key, str) for key in backend["tracking_ids"]),
                    f"Invalid inventory backend: {row['id']}")
            require(backend["emulator"] != "libretro" or backend["cores"] or
                    backend.get("scope") == "review-needed" or
                    row["scope"] != "included", f"Included libretro backend needs cores: {row['id']}")
    ids = [row["id"] for row in matrix["systems"]]
    require(len(ids) == len(set(ids)), "Duplicate inventory row ID")
    for row in matrix["systems"]:
        require(row["scope"] in {"included", "excluded", "review-needed"}, f"Unknown scope: {row['id']}")
        require(row["backends"] or row["scope"] != "included",
                f"Included row has no backend: {row['id']}")
    required_issues = set(variants(matrix).values()) | matrix.get("pending_tracking", set())
    for issue in required_issues:
        receipt = tracking["issues"].get(issue)
        require(receipt is not None, f"Untracked issue: {issue}")
        require(receipt["url"] == f"https://github.com/bayramog/ludo/issues/{receipt['number']}",
                f"Invalid issue receipt: {issue}")
    recorded = {key for key in tracking["issues"] if key.startswith(("EMU-", "CORE-"))}
    require(recorded == required_issues, "Inventory/issue coverage differs")
    numbers = [tracking["issues"][key]["number"] for key in recorded]
    require(all(type(number) is int and number > 0 for number in numbers) and
            len(numbers) == len(set(numbers)), "Invalid or duplicate EMU/CORE issue numbers")


def audit(matrix, ledger):
    matrix = acceptance_inventory(matrix)
    object_fields(ledger, ("schema_version", "target_commit", "rows", "variants", "flows", "evidence"),
                  ("inventory_sha256",), "ledger")
    require(ledger["schema_version"] == 1, "Unsupported evidence schema")
    commit = ledger["target_commit"]
    require(commit is None or isinstance(commit, str) and SHA.fullmatch(commit),
            "target_commit must be a full commit SHA or null")
    rows = {row["id"] for row in matrix["systems"] if row["scope"] == "included"}
    launch_variants = variants(matrix)
    expected = {
        "rows": rows,
        "variants": set(launch_variants),
        "flows": set(FLOWS),
    }
    evidence = ledger["evidence"]
    require(isinstance(evidence, dict), "evidence must be an object")
    for category, keys in expected.items():
        require(isinstance(ledger[category], dict), f"{category} must be an object")
        require(set(ledger[category]) <= keys, f"Unknown or excluded {category} entry")
    allowed_subjects = {f"mapping:{row}" for row in rows}
    allowed_subjects |= {f"{capability}:{key}" for key in launch_variants
                         for capability in ("save", "savestate", "launch-sync")}
    allowed_subjects |= {f"flow:{key}" for key in FLOWS}
    for name, proof in evidence.items():
        require(isinstance(name, str) and re.fullmatch(r"[\w./:-]+", name),
                "Evidence ID must not contain Markdown or whitespace")
        object_fields(proof, ("kind", "result", "commit", "os", "procedure",
                              "versions", "subjects", "artifacts"), name=f"evidence {name}")
        require(isinstance(proof["kind"], str) and proof["kind"] in {"live", "automated", "authoritative"},
                f"Unknown evidence kind: {name}")
        require(isinstance(proof["result"], str) and proof["result"] in {"pass", "fail"},
                f"Unknown evidence result: {name}")
        require(isinstance(proof["commit"], str) and SHA.fullmatch(proof["commit"]),
                f"Evidence needs a full commit SHA: {name}")
        require(all(isinstance(proof[field], str) and proof[field].strip()
                    for field in ("os", "procedure")),
                f"Evidence needs OS and procedure: {name}")
        versions = proof["versions"]
        require(isinstance(versions, dict) and versions and
                all(isinstance(v, str) and v.strip() for v in versions.values()),
                f"Evidence needs runtime/emulator versions: {name}")
        require(isinstance(proof["subjects"], list) and proof["subjects"] and
                all(isinstance(subject, str) for subject in proof["subjects"]) and
                set(proof["subjects"]) <= allowed_subjects, f"Unknown evidence subject: {name}")
        require(isinstance(proof["artifacts"], list) and proof["artifacts"],
                f"Evidence needs linked artifacts: {name}")
        for link in proof["artifacts"]:
            require(isinstance(link, str) and urlparse(link).scheme == "https" and
                    urlparse(link).hostname and urlparse(link).username is None and
                    urlparse(link).password is None and not re.search(r"[\s<>|\x00-\x1f\x7f]", link),
                    f"Evidence needs an HTTPS artifact link without credentials: {name}")

    checks = []

    def check(subject, record, os_name, capability=False, mapping=False):
        object_fields(record, (), ("status", "evidence", "platform_id") if mapping else
                      ("status", "evidence"), subject)
        status = record.get("status", "open")
        allowed = {"open", "supported"}
        if capability:
            allowed.add("native-not-applicable")
        if mapping:
            allowed = {"open", "resolved"}
        require(isinstance(status, str) and status in allowed,
                f"Unknown status for {subject}: {status}")
        refs = record.get("evidence", [])
        require(isinstance(refs, list) and all(isinstance(ref, str) and ref in evidence for ref in refs),
                f"Missing evidence reference: {subject}")
        proofs = [evidence[ref] for ref in refs]
        require(all(subject in proof["subjects"] for proof in proofs),
                f"Evidence does not name this variant/flow: {subject}")
        done = False
        reason = "No accepted evidence"
        if status != "open":
            require(refs, f"Claim without evidence: {subject}")
            kind = "authoritative" if mapping or status == "native-not-applicable" else "live"
            done = any(proof["kind"] == kind and proof["result"] == "pass" and
                       (kind == "authoritative" or
                        proof["commit"] == commit and proof["os"] == os_name)
                       for proof in proofs)
            reason = "" if done else f"Needs passing {kind} evidence for target commit / {os_name}"
            if any(proof["result"] == "fail" for proof in proofs):
                done = False
                reason = "Linked evidence includes a recorded failure"
        if mapping and status == "resolved":
            platform = record.get("platform_id")
            require(type(platform) is int and platform > 0,
                    f"Resolved mapping needs a positive RomM platform ID: {subject}")
        checks.append({"subject": subject, "status": status, "done": done,
                       "reason": reason, "evidence": refs})

    for row in sorted(rows):
        check(f"mapping:{row}", ledger["rows"].get(row, {}), None, mapping=True)
    for key in sorted(launch_variants):
        record = ledger["variants"].get(key, {})
        require(isinstance(record, dict) and set(record) <= {"save", "savestate", "launch-sync"},
                f"Unknown variant capability: {key}")
        for capability in ("save", "savestate", "launch-sync"):
            check(f"{capability}:{key}", record.get(capability, {}),
                  "Windows 11 x64", capability=capability != "launch-sync")
    for flow, os_name in FLOWS.items():
        check(f"flow:{flow}", ledger["flows"].get(flow, {}), os_name)
    for key, reason in matrix.get("scope_review", []):
        checks.append({"subject": f"scope:{key}", "status": "open", "done": False,
                       "evidence": [], "reason": reason})
    return checks


def render(matrix, tracking, ledger, checks):
    matrix = acceptance_inventory(matrix)
    done = sum(check["done"] for check in checks)
    lines = [
        "# Windows integration acceptance matrix",
        "",
        "<!-- Generated by scripts/windows/acceptance.py --write-report; do not edit. -->",
        "",
        f"**Gate: {'COMPLETE' if done == len(checks) else 'OPEN'}** "
        f"({done}/{len(checks)} evidence checks accepted).",
        f"Target commit: `{ledger['target_commit'] or 'not recorded'}`.",
        "",
        "This pinned RetroBat inventory is not a support claim. Missing records are",
        "explicitly open. Automated evidence cannot satisfy live device acceptance.",
        "Each standalone backend core and each libretro core is checked separately.",
        "",
        "| Check | Status | Evidence / remaining requirement |",
        "| --- | --- | --- |",
    ]
    for check in checks:
        refs = ", ".join(f"[{ref}](<{ledger['evidence'][ref]['artifacts'][0]}>)"
                         for ref in check["evidence"])
        status = check["status"] if check["done"] else "open"
        detail = refs if check["done"] else "; ".join(filter(None, (refs, check["reason"])))
        lines.append(f"| `{check['subject']}` | {status} | {detail} |")
    lines += ["", "## EMU/CORE issue coverage", "",
              "An issue is accepted only when every associated included variant passes",
              "its RomM mapping, save, savestate (or authoritative native N/A) and",
              "live launch/sync checks.",
              "", "| Issue | Launch variants | Accepted |", "| --- | ---: | ---: |"]
    launch_variants = variants(matrix)
    by_subject = {check["subject"]: check["done"] for check in checks}
    for issue in sorted(set(launch_variants.values())):
        keys = [key for key, value in launch_variants.items() if value == issue]
        accepted = sum(by_subject[f"mapping:{key.split('/')[0]}"] and
                       all(by_subject[f"{cap}:{key}"] for cap in
                           ("save", "savestate", "launch-sync")) for key in keys)
        lines.append(f"| [{issue}]({tracking['issues'][issue]['url']}) | "
                     f"{len(keys)} | {accepted} |")
    lines += ["", "## Excluded inventory rows", "",
              "Exclusions retain the reviewed scope reason; they are not native N/A claims.",
              "", "| Row | Reason |", "| --- | --- |"]
    for row in matrix["systems"]:
        if row["scope"] == "excluded":
            lines.append(f"| `{row['id']}` | {row['scope_reason']} |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, default=ROOT / "docs/windows/acceptance-evidence.json")
    parser.add_argument("--report", type=Path, default=ROOT / "docs/windows/acceptance-matrix.md")
    parser.add_argument("--write-report", action="store_true")
    parser.add_argument("--require-complete", action="store_true")
    parser.add_argument("--expected-commit", help="Frozen integration SHA; defaults to checkout HEAD for the final gate")
    args = parser.parse_args()
    try:
        inventory = ROOT / "docs/windows/support-matrix.json"
        raw = inventory.read_bytes()
        matrix = parse_json(raw)
        tracking = load_json(ROOT / "docs/windows/tracking.json")
        ledger = load_json(args.ledger)
        require(isinstance(ledger, dict) and
                ledger.get("inventory_sha256") == inventory_digest(raw),
                "Inventory fingerprint changed; explicitly review and rebind the ledger")
        validate_inventory(matrix, tracking)
        checks = audit(matrix, ledger)
        report = render(matrix, tracking, ledger, checks)
        if args.write_report:
            write_generated_file(args.report, report)
        else:
            require(args.report.read_text(encoding="utf-8") == report,
                    "Acceptance report is stale; regenerate with --write-report")
        done = sum(check["done"] for check in checks)
        target_matches = True
        if args.require_complete:
            expected_commit = args.expected_commit
            if expected_commit is None:
                expected_commit = subprocess.check_output(
                    ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
            require(SHA.fullmatch(expected_commit), "Expected integration commit must be a full SHA")
            target_matches = ledger["target_commit"] == expected_commit
        complete = done == len(checks) and target_matches
        print(f"Structural audit passed; acceptance {'COMPLETE' if complete else 'OPEN'}: "
              f"{done}/{len(checks)} checks")
        if not target_matches:
            print("Ledger target does not match the expected integration commit")
        return 1 if args.require_complete and not complete else 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        print(f"Acceptance audit failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
