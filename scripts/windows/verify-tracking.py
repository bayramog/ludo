#!/usr/bin/env python3
"""Check the archived fork plan offline; this does not query GitHub."""

import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[2]


def validate_tracking(catalog, tracking):
    if catalog["schema_version"] != 1 or tracking["schema_version"] != 1:
        raise ValueError("Unsupported tracking schema")
    repository = tracking["repository"]
    if repository != "bayramog/ludo":
        raise ValueError("Planning must stay in the fork")
    prefix = f"https://github.com/{repository}"
    milestones = tracking["milestones"]
    if set(milestones) != {f"F{i}" for i in range(6)}:
        raise ValueError("Expected six program milestones")
    numbers = set()
    for milestone in milestones.values():
        number = milestone["number"]
        if number in numbers or milestone["url"] != f"{prefix}/milestone/{number}":
            raise ValueError("Duplicate milestone or incorrect milestone URL")
        numbers.add(number)

    issues = {issue["id"]: issue for issue in catalog["issues"]}
    if len(issues) != len(catalog["issues"]):
        raise ValueError("Duplicate plan ID")
    if set(tracking["issues"]) != set(issues) | {"EPIC"}:
        raise ValueError("Receipts must cover every work issue and the epic")
    numbers = set()
    for receipt in tracking["issues"].values():
        number = receipt["number"]
        if number in numbers or receipt["url"] != f"{prefix}/issues/{number}":
            raise ValueError("Duplicate issue number or incorrect issue URL")
        numbers.add(number)

    for issue in issues.values():
        if issue["milestone"] not in milestones:
            raise ValueError(f"Unknown milestone for {issue['id']}")
        dependencies = issue["dependencies"]
        if len(set(dependencies)) != len(dependencies):
            raise ValueError(f"Duplicate dependency for {issue['id']}")
        if any(dependency not in issues for dependency in dependencies):
            raise ValueError(f"Unknown dependency for {issue['id']}")
        expected = ", ".join(dependencies) if dependencies else "None; program entry point."
        sections = issue["body"].split("## Dependencies\n\n", 1)
        if len(sections) != 2:
            raise ValueError(f"Missing dependency section for {issue['id']}")
        section = sections[1].split("\n\n", 1)[0]
        if section != expected:
            raise ValueError(f"Dependency body differs from graph for {issue['id']}")

    visited = set()
    active = set()

    def visit(issue_id):
        if issue_id in active:
            raise ValueError(f"Dependency cycle at {issue_id}")
        if issue_id in visited:
            return
        active.add(issue_id)
        for dependency in issues[issue_id]["dependencies"]:
            visit(dependency)
        active.remove(issue_id)
        visited.add(issue_id)

    for issue_id in issues:
        visit(issue_id)


def validate_baseline(baseline, root=ROOT):
    def git(*args):
        return subprocess.check_output(
            ["git", *args], cwd=root, text=True
        ).strip()

    for merge in baseline["merges"]:
        parents = git("show", "-s", "--format=%P", merge["commit"]).split()
        if parents != merge["parents"]:
            raise ValueError(f"Merge parents differ for {merge['commit']}")
    for commit in baseline["required_ancestors"]:
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", commit, "HEAD"],
            cwd=root, check=True,
        )


def main():
    directory = ROOT / "docs" / "windows"
    catalog = json.loads((directory / "issue-catalog.json").read_text(encoding="utf-8"))
    tracking = json.loads((directory / "tracking.json").read_text(encoding="utf-8"))
    baseline = json.loads((directory / "baseline.json").read_text(encoding="utf-8"))
    validate_tracking(catalog, tracking)
    validate_baseline(baseline)
    print(
        f"PASS: {len(catalog['issues'])} work issues, one epic, six milestones, "
        "acyclic dependencies and preserved source ancestry (offline only)"
    )


if __name__ == "__main__":
    main()
