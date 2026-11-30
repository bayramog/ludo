#!/usr/bin/env python3
"""Retain compatibility evidence without treating automation as live acceptance."""
import argparse
from datetime import datetime, timezone
import hashlib
from importlib import metadata
import json
import os
import platform
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = (
    "test_windows_paths.py",
    "test_settings_key.py",
    "test_process_lock.py",
    "test_switch_mods_import.py",
)
COLLECTOR_WINDOWS_EXCLUSIONS = {
    "test_test_runner.RunnerTests.test_bash_reuses_existing_venv_offline_when_path_python_lacks_deps":
        "POSIX Bash bootstrap only; Windows installs deps explicitly (#11)",
    "test_test_runner.RunnerTests.test_bash_invalid_explicit_interpreter_does_not_install_or_fall_back":
        "POSIX Bash bootstrap only; Windows invokes its selected Python (#11)",
    "test_test_runner.RunnerTests.test_bash_explicit_python_and_filter_work_without_dependency_install":
        "POSIX Bash adapter only; Windows uses run.py (F1-06/#11)",
}


def commands(suite):
    python = sys.executable
    npm = shutil.which("npm")
    pnpm = shutil.which("pnpm")
    if suite == "collector":
        return [("collector", ROOT, [
            python, "-m", "unittest", "discover", "-s", "scripts/tests", "-v",
        ])]
    if suite == "app":
        return [("app", ROOT / "app", [python, "-m", "pytest", "-q"])]
    if suite == "engine":
        return [("engine", ROOT / "engine", [python, "tests/run.py", "--native"])]
    if suite == "windows-contracts":
        return [
            (Path(name).stem, ROOT / "engine", [python, f"tests/{name}"])
            for name in CONTRACTS
        ] + [("backend-contracts", ROOT / "app", [
            python, "-m", "pytest", "-q", "tests/test_path_fixture.py",
            "tests/test_settings_persistence.py", "tests/test_device_installs.py",
            "tests/test_autosync_restart.py",
        ]), ("clean-user-startup", ROOT, [
            python, "-m", "unittest", "discover", "-s", "scripts/tests",
            "-p", "test_clean_user_startup.py", "-v",
        ])]
    if suite == "desktop":
        return [(f"desktop-{step}", ROOT / "desktop", [npm, "run", step])
                for step in ("typecheck", "build")] + [
                    ("desktop-test", ROOT / "desktop",
                     [shutil.which("node"), "tools/test-ci.mjs"])]
    if suite == "decky":
        manager = [pnpm] if pnpm else [shutil.which("npx"), "-y", "pnpm@9"]
        return [(f"decky-{step}", ROOT / "decky_plugin", [*manager, "run", step])
                for step in ("typecheck", "build")]
    raise ValueError(f"Unknown suite: {suite}")


def plain_output(output):
    return re.sub(r"\x1b\[[0-9;]*m", "", output).replace("\r\n", "\n")


def counts(output):
    """Keep file, case and custom-harness counts distinct."""
    output = plain_output(output)
    result = {}
    summaries = "\n".join(re.findall(
        r"^\s*(?:=+\s*)?\d+ (?:passed|failed|skipped|errors?|xfailed|xpassed)\b.*$",
        output, re.MULTILINE,
    ))
    for label in ("passed", "failed", "skipped", "errors", "xfailed", "xpassed"):
        matches = re.findall(rf"\b(\d+) {'errors?' if label == 'errors' else label}\b", summaries)
        if matches:
            result[f"pytest_{label}"] = int(matches[-1])
    for label in ("tests", "pass", "fail", "skipped", "cancelled", "todo"):
        matches = re.findall(rf"^(?:#|\u2139) {label} (\d+)\s*$", output, re.MULTILINE)
        if matches:
            result[f"node_{label}"] = int(matches[-1])
    files = re.findall(r"^(test_\S+\.py)\s+(PASS|FAIL)$", output, re.MULTILINE)
    if files:
        result["engine_files_passed"] = sum(status == "PASS" for _, status in files)
        result["engine_files_failed"] = sum(status == "FAIL" for _, status in files)
        result["engine_failed_files"] = [name for name, status in files if status == "FAIL"]
    cases = re.findall(r"^Ran (\d+) tests? in ", output, re.MULTILINE)
    if cases:
        result["unittest_cases"] = int(cases[-1])
        outcome = output[output.rfind("\nRan "):] if "\nRan " in output else output
        for label in ("failures", "errors", "skipped"):
            matches = re.findall(rf"^(?:OK|FAILED) \([^\n]*\b{label}=(\d+)",
                                 outcome, re.MULTILINE)
            if matches:
                result[f"unittest_{label}"] = int(matches[-1])
    assertions = re.findall(r"^[ \t]*ok[ \t]+\S", output, re.MULTILINE)
    if assertions and not files and not cases:
        result["custom_checks_passed"] = len(assertions)
    failures = re.findall(r"^[ \t]*FAIL(?:[ \t]|:)", output, re.MULTILINE)
    if failures and not files and not cases:
        result["custom_checks_failed"] = len(failures)
    if (not files and not cases and not assertions
            and re.search(r"^(?:ok|all [^\n]*checks passed)\s*$", output, re.MULTILINE)):
        result["custom_scripts_completed"] = 1
    return result


def collector_exclusions(suite, output):
    """Account only for exact, declared skips in Windows collector output."""
    if suite != "collector" or sys.platform != "win32":
        return {}
    excluded = {}
    for method, test_id, reason in re.findall(
            r"^(\w+) \(([\w.]+)\) \.\.\. skipped (.+)$",
            plain_output(output), re.MULTILINE):
        declared = COLLECTOR_WINDOWS_EXCLUSIONS.get(test_id)
        if (declared is not None and method == test_id.rsplit(".", 1)[-1]
                and reason == repr(declared)):
            if test_id in excluded:
                return {}
            excluded[test_id] = {
                "reason": declared, "platform": "win32", "issue": "bayramog/ludo#11",
            }
    return excluded


def result_status(returncode, output, measured, test_command, excluded_unittest=None):
    allowed_skips = len(excluded_unittest or {})
    output = plain_output(output)
    if "unittest_cases" in measured and "\nRan " in output:
        output = output[output.rfind("\nRan "):]
    if returncode != 0:
        return "failed"
    if any(measured.get(key, 0) for key in (
        "pytest_failed", "pytest_errors", "node_fail", "engine_files_failed",
        "unittest_failures", "unittest_errors", "custom_checks_failed",
    )):
        return "failed"
    if (measured.get("pytest_skipped", 0) or measured.get("node_skipped", 0)
            or measured.get("unittest_skipped", 0) != allowed_skips
            or measured.get("pytest_xfailed", 0) or measured.get("pytest_xpassed", 0)
            or measured.get("node_cancelled", 0) or measured.get("node_todo", 0)
            or "unexpected successes=" in output
            or re.search(r"skipping render tests|no build at|^[ \t]*SKIP(?:PED)?\b",
                         output, re.IGNORECASE | re.MULTILINE)):
        return "incomplete"
    if ("node_tests" in measured
            and measured["node_tests"] != measured.get("node_pass", 0)):
        return "incomplete"
    if "unittest_cases" in measured:
        if measured["unittest_cases"] <= allowed_skips:
            return "incomplete"
        completion = (rf"^OK \(skipped={allowed_skips}\)\s*$"
                      if allowed_skips else r"^OK\s*$")
        if not re.search(completion, output, re.MULTILINE):
            return "incomplete"
    if test_command and not any(measured.get(key, 0) for key in (
        "pytest_passed", "node_pass", "engine_files_passed", "custom_checks_passed",
        "unittest_cases", "custom_scripts_completed",
    )):
        return "incomplete"
    return "automated-only"


def version(command):
    executable = shutil.which(command)
    if executable is None:
        return None
    return subprocess.check_output(
        [executable, "--version"], text=True, encoding="utf-8",
    ).strip()


def inventory():
    packages = {}
    for name in ("ludo-app", "romm-sync-engine", "pytest", "requests", "watchdog",
                 "cryptography", "Pillow", "psutil", "py7zr", "python-socketio"):
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            packages[name] = None
    frontends = {}
    for shell in ("desktop", "decky_plugin"):
        package = json.loads((ROOT / shell / "package.json").read_text(encoding="utf-8"))
        installed = {}
        for name in ("electron", "vite", "react", "typescript", "playwright",
                     "@decky/api", "@decky/ui", "rollup"):
            path = ROOT / shell / "node_modules" / name / "package.json"
            if path.is_file():
                installed[name] = json.loads(path.read_text(encoding="utf-8"))["version"]
        frontends[shell] = {
            "application_version": package["version"],
            "installed_packages": installed,
            "live_shell_version": None,
        }
    libraries = {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted((ROOT / "engine/romm_sync_engine/bin").rglob("*.so"))
    }
    return {
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
        ).strip(),
        "dirty": bool(subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=ROOT, text=True,
        ).strip()),
        "os": platform.platform(),
        "architecture": platform.machine(),
        "python": sys.version,
        "python_packages": packages,
        "node": version("node"),
        "npm": version("npm"),
        "pnpm": version("pnpm"),
        "frontends": frontends,
        "bundled_sigil_sha256": libraries,
        "emulators": {"status": "not-collected", "versions": {}},
        "live_acceptance": "not-performed",
    }


def collect(suites, destination):
    selected = [(suite, *entry) for suite in suites for entry in commands(suite)]
    destination.mkdir(parents=True, exist_ok=False)
    report = {"schema_version": 1, "started_utc": datetime.now(timezone.utc).isoformat(),
              "inventory": inventory(), "results": []}
    env = dict(os.environ, LUDO_TEST_PYTHON=sys.executable,
               PYTHONIOENCODING="utf-8", NO_COLOR="1")
    env.pop("LUDO_TEST_LOG_DIR", None)
    (destination / "summary.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8",
    )
    for suite, name, cwd, command in selected:
        print(f"{name}: {command}", flush=True)
        started = time.monotonic()
        log = destination / f"{name}.log"
        command_env = dict(env)
        if suite == "engine":
            command = [*command, "--report-dir", str((destination / "engine-files").resolve())]
        with log.open("w", encoding="utf-8") as stream:
            try:
                if None in command:
                    raise FileNotFoundError("Required package manager is not installed")
                child = subprocess.run(
                    command, cwd=cwd, env=command_env, stdout=stream,
                    stderr=subprocess.STDOUT, check=False,
                )
                returncode = child.returncode
            except OSError as error:
                stream.write(f"Could not launch {name}: {error}\n")
                returncode = None
        output = log.read_text(encoding="utf-8", errors="replace")
        measured = counts(output)
        test_command = suite in ("app", "engine", "windows-contracts", "collector") or name == "desktop-test"
        excluded = collector_exclusions(suite, output)
        status = result_status(returncode, output, measured, test_command, excluded)
        files = []
        if suite == "engine":
            structural = destination / "engine-files" / "summary.json"
            if structural.is_file():
                evidence = json.loads(structural.read_text(encoding="utf-8"))
                excluded = evidence["excluded"]
                files = [{
                    "name": item["files"][0], "counts": item["evidence"],
                    "status": "automated-only" if item["status"] == "passed" else "failed",
                    "failure": item["failure"],
                } for item in evidence["results"]]
                measured["engine_files_passed"] = sum(item["status"] == "automated-only" for item in files)
                measured["engine_files_failed"] = sum(item["status"] == "failed" for item in files)
                measured["engine_failed_files"] = [item["name"] for item in files if item["status"] == "failed"]
                passed = (returncode == 0 and files
                          and len(files) == evidence["selected_files"]
                          and evidence["status"] == "passed"
                          and all(item["status"] == "automated-only" for item in files))
                status = ("incomplete" if excluded else "automated-only") if passed else "failed"
            else:
                status = "incomplete" if returncode == 0 else "failed"
        report["results"].append({
            "name": name, "suite": suite, "cwd": str(cwd.relative_to(ROOT)),
            "command": command, "returncode": returncode, "status": status,
            "seconds": round(time.monotonic() - started, 3),
            "counts": measured, "log": log.name,
            "boundary": "fixture/browser automation; not live shell, emulator or device acceptance",
            **({"files": files, "excluded": excluded} if suite == "engine" else {}),
            **({"excluded": excluded} if suite == "collector" else {}),
        })
        print(f"{name}: {status} {measured}", flush=True)
        (destination / "summary.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8",
        )
    return 0 if all(item["status"] == "automated-only" for item in report["results"]) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", action="append", required=True,
                        choices=("app", "engine", "windows-contracts", "desktop", "decky", "collector"))
    parser.add_argument("--output", type=Path, required=True,
                        help="New directory; existing evidence is never overwritten")
    args = parser.parse_args()
    if len(set(args.suite)) != len(args.suite):
        parser.error("Suites must be unique")
    return collect(args.suite, args.output.resolve())


if __name__ == "__main__":
    sys.exit(main())
