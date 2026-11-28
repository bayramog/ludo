#!/usr/bin/env python3
"""Check the archived fork plan, with optional read-only GitHub read-back."""

import argparse
import json
from pathlib import Path
import re
import subprocess
from urllib.request import Request, urlopen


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
        if type(number) is not int or number <= 0:
            raise ValueError("Milestone number must be a positive integer")
        if number in numbers or milestone["url"] != f"{prefix}/milestone/{number}":
            raise ValueError("Duplicate milestone or incorrect milestone URL")
        numbers.add(number)

    if len(catalog["issues"]) != 242:
        raise ValueError("Archived plan must contain all 242 work issues")
    issues = {issue["id"]: issue for issue in catalog["issues"]}
    if len(issues) != len(catalog["issues"]):
        raise ValueError("Duplicate plan ID")
    if set(tracking["issues"]) != set(issues) | {"EPIC"}:
        raise ValueError("Receipts must cover every work issue and the epic")
    numbers = set()
    for receipt in tracking["issues"].values():
        number = receipt["number"]
        if type(number) is not int or number <= 0:
            raise ValueError("Issue number must be a positive integer")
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
    sources = {"fork_dev", "upstream_dev", "upstream_beta33", "integration_base"}
    if not (sources | {"historical_beta33_merge", "merges"}) <= baseline.keys():
        raise ValueError("Missing baseline source or merge record")
    historical = baseline["historical_beta33_merge"]
    merges = baseline["merges"]
    commits = [baseline[source] for source in sources]
    commits.append(historical["commit"])
    commits.extend(historical["parents"])
    for merge in merges:
        commits.append(merge["commit"])
        commits.extend(merge["parents"])
    if any(not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit)
           for commit in commits):
        raise ValueError("Baseline identities must be full commit SHAs")
    if (len(historical["parents"]) != 2
            or historical["parents"][0] == historical["parents"][1]
            or historical["parents"][1] != baseline["upstream_beta33"]):
        raise ValueError("Historical beta.33 source parents differ")
    if (len(merges) != 2
            or {merge["commit"] for merge in merges}
            != {baseline["fork_dev"], baseline["integration_base"]}):
        raise ValueError("Expected fork and integration merge records")
    integration = next(
        merge for merge in merges if merge["commit"] == baseline["integration_base"]
    )
    if integration["parents"] != [baseline["fork_dev"], baseline["upstream_dev"]]:
        raise ValueError("Integration parents differ from named sources")

    def git(*args):
        return subprocess.check_output(
            ["git", *args], cwd=root, text=True
        ).strip()

    for merge in merges:
        if len(merge["parents"]) != 2 or len(set(merge["parents"])) != 2:
            raise ValueError("Expected two distinct merge parents")
        parents = git("show", "-s", "--format=%P", merge["commit"]).split()
        if parents != merge["parents"]:
            raise ValueError(f"Merge parents differ for {merge['commit']}")
    # Derive requirements from the source records, not an independently editable list.
    ancestors = {baseline[source] for source in sources} | set(historical["parents"])
    for commit in sorted(ancestors):
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", commit, "HEAD"],
            cwd=root, check=True,
        )


def validate_readback(catalog, tracking, repository, milestones, records):
    if (repository["full_name"] != tracking["repository"]
            or not repository["fork"] or not repository["has_issues"]):
        raise ValueError("Expected fork repository with Issues enabled")
    returned_milestones = {milestone["number"]: milestone for milestone in milestones}
    for phase, receipt in tracking["milestones"].items():
        milestone = returned_milestones.get(receipt["number"])
        if (milestone is None or milestone["html_url"] != receipt["url"]
                or not milestone["title"].startswith(f"{phase} ")):
            raise ValueError(f"Returned milestone differs for {phase}")
    issues = {issue["number"]: issue for issue in records if "pull_request" not in issue}
    for issue_id, receipt in tracking["issues"].items():
        issue = issues.get(receipt["number"])
        if issue is None or issue["html_url"] != receipt["url"]:
            raise ValueError(f"Returned issue differs for {issue_id}")
    for planned in catalog["issues"]:
        issue = issues[tracking["issues"][planned["id"]]["number"]]
        milestone = issue["milestone"]
        if (issue["title"] != planned["title"] or milestone is None
                or milestone["number"] != tracking["milestones"][planned["milestone"]]["number"]):
            raise ValueError(f"Returned title or milestone differs for {planned['id']}")
        expected = ", ".join(
            f"{dependency} #{tracking['issues'][dependency]['number']}"
            for dependency in planned["dependencies"]
        ) if planned["dependencies"] else "None; program entry point."
        sections = issue["body"].replace("\r\n", "\n").split("## Dependencies\n\n", 1)
        if len(sections) != 2 or sections[1].split("\n\n", 1)[0] != expected:
            raise ValueError(f"Returned dependency links differ for {planned['id']}")
    epic = issues[tracking["issues"]["EPIC"]["number"]]
    linked = {int(number) for number in re.findall(r"- \[[ xX]\] #(\d+)\b", epic["body"])}
    expected = {tracking["issues"][issue["id"]]["number"] for issue in catalog["issues"]}
    if linked != expected:
        raise ValueError("Returned epic does not cover the work issues")


def read_github_tracking(tracking):
    def get(path):
        request = Request(
            f"https://api.github.com/repos/{tracking['repository']}{path}",
            headers={"Accept": "application/vnd.github+json", "User-Agent": "ludo-tracking-review"},
        )
        with urlopen(request, timeout=30) as response:
            return json.load(response)

    repository = get("")
    milestones = get("/milestones?state=all&per_page=100")
    records = []
    missing = {receipt["number"] for receipt in tracking["issues"].values()}
    page = 1
    while missing:
        batch = get(f"/issues?state=all&sort=created&direction=asc&per_page=100&page={page}")
        records.extend(batch)
        missing -= {issue["number"] for issue in batch if "pull_request" not in issue}
        if len(batch) < 100:
            break
        page += 1
    return repository, milestones, records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--github-readback", action="store_true",
        help="also read public GitHub issue/milestone/body-graph evidence using GET only",
    )
    args = parser.parse_args()
    directory = ROOT / "docs" / "windows"
    catalog = json.loads((directory / "issue-catalog.json").read_text(encoding="utf-8"))
    tracking = json.loads((directory / "tracking.json").read_text(encoding="utf-8"))
    baseline = json.loads((directory / "baseline.json").read_text(encoding="utf-8"))
    validate_tracking(catalog, tracking)
    validate_baseline(baseline)
    print(
        f"PASS: {len(catalog['issues'])} work issues, one epic, six milestones, "
        f"{sum(len(issue['dependencies']) for issue in catalog['issues'])} "
        "acyclic dependency edges and preserved source ancestry (offline only)"
    )
    if args.github_readback:
        repository, milestones, records = read_github_tracking(tracking)
        validate_readback(catalog, tracking, repository, milestones, records)
        print(
            f"READ-BACK PASS: Issues enabled; {len(catalog['issues'])} work issue "
            "links/titles/milestones, epic coverage, six milestones and "
            f"{sum(len(issue['dependencies']) for issue in catalog['issues'])} "
            "documented dependency links match"
        )
        tracked = {receipt["number"] for receipt in tracking["issues"].values()}
        native_edges = sum(
            issue["issue_dependencies_summary"]["total_blocked_by"]
            for issue in records if issue["number"] in tracked and "pull_request" not in issue
        )
        print(
            f"Native GitHub dependency summary: {native_edges} blockers "
            "(separate from the documented body graph; edge identities not checked)"
        )


if __name__ == "__main__":
    main()
