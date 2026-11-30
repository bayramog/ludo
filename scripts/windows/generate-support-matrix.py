#!/usr/bin/env python3
"""Generate/check the offline F0-04 inventory. See docs/windows/SUPPORT-MATRIX.md."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

from romm_sync_engine.retrobat_inventory import (  # noqa: E402
    PINNED_COMMIT, PINNED_SHA256, PINNED_TAG, SOURCE_URL,
    parse_manifest, reconcile_manifests,
)

DOCS = ROOT / "docs/windows"
CANDIDATE_COMMIT = "fe51b2d22b88d9b20a347851f83416596acde0ff"
CANDIDATE_SHA256 = "217e19443cecfebdf6843cc82534717dbf3de6328598500e9cc8499430eeadeb"


def generate():
    pinned = parse_manifest((DOCS / "sources/es_systems-8.3.1.cfg").read_bytes(), require_pin=True)
    receipts = json.loads((DOCS / "tracking.json").read_text(encoding="utf-8"))["issues"]
    if not isinstance(receipts, dict):
        raise ValueError("Expected an issue receipt object.")
    issue_numbers = set()
    for tracking_id, receipt in receipts.items():
        if not isinstance(receipt, dict):
            raise ValueError(f"Invalid issue receipt: {tracking_id}")
        number = receipt.get("number")
        if (
            type(number) is not int or number <= 0 or number in issue_numbers
            or receipt.get("url") != f"https://github.com/bayramog/ludo/issues/{number}"
        ):
            raise ValueError(f"Invalid or duplicate issue receipt: {tracking_id}")
        issue_numbers.add(number)
    adapters = defaultdict(list)
    for system in pinned:
        for variant in system["variants"]:
            receipt = receipts.get(variant["tracking_id"])
            if receipt is not None:
                variant["issue"] = receipt["url"]
            elif variant["scope"] == "included":
                raise ValueError(f"Included variant has no issue: {variant['id']}")
            else:
                variant["issue"] = None
            if variant["tracking_id"]:
                adapters[variant["tracking_id"]].append(variant["id"])
    matrix = {
        "schema_version": 2,
        "source": {"tag": PINNED_TAG, "commit": PINNED_COMMIT, "sha256": PINNED_SHA256, "url": SOURCE_URL},
        "policy": {
            "target": "Windows 11 x64",
            "status": "inventory only; no support claimed",
            "lifetime": "unchanged; F0-03 decision pending",
            "aliases": "Explicit user mapping to an inventory row; frontend platform tokens are not RomM IDs.",
            "backend_overrides": "Exact emulator/core selection; no manifest-order or launcher-precedence inference.",
        },
        "counts": {
            "systems": len(pinned),
            "scope": dict(sorted(Counter(s["scope"] for s in pinned).items())),
            "variants": sum(len(s["variants"]) for s in pinned),
            "variant_scope": dict(sorted(Counter(
                v["scope"] for s in pinned for v in s["variants"]
            ).items())),
        },
        "duplicate_systems": {
            name: [s["id"] for s in pinned if s["system"] == name]
            for name, count in Counter(s["system"] for s in pinned).items() if count > 1
        },
        "adapters": dict(sorted(adapters.items())),
        "systems": pinned,
    }
    raw = (DOCS / "sources/es_systems-fe51b2d.cfg").read_bytes()
    if hashlib.sha256(raw).hexdigest() != CANDIDATE_SHA256:
        raise ValueError("Candidate fixture changed; review its revision and reconciliation before updating.")
    candidate = parse_manifest(raw)
    reconciliation = {
        "source": {
            "commit": CANDIDATE_COMMIT,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "url": SOURCE_URL.replace(PINNED_COMMIT, CANDIDATE_COMMIT),
            "observed_on": "2026-11-28",
        },
        **reconcile_manifests(pinned, candidate),
        "untracked_candidate_variants": sorted(
            v["id"] for s in candidate for v in s["variants"]
            if v["scope"] != "excluded" and v["tracking_id"] not in receipts
        ),
    }
    return {"support-matrix.json": matrix, "manifest-reconciliation.json": reconciliation}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail on stale artifacts; never write.")
    args = parser.parse_args()
    for name, value in generate().items():
        text = json.dumps(value, indent=2, ensure_ascii=False) + "\n"
        path = DOCS / name
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                raise SystemExit(f"Stale artifact: {path}; run {Path(__file__).name}.")
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
        print(f"{'checked' if args.check else 'generated'} {name}")


if __name__ == "__main__":
    main()
