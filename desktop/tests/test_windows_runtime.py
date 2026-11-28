"""Portable build-tool tests. No user settings or native interpreter are imported."""
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

TOOL = Path(__file__).resolve().parents[1] / "tools" / "prepare-windows-runtime.py"
spec = importlib.util.spec_from_file_location("windows_runtime", TOOL)
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)
checker_spec = importlib.util.spec_from_file_location(
    "windows_packages", TOOL.with_name("check-windows-packages.py"))
checker = importlib.util.module_from_spec(checker_spec)
checker_spec.loader.exec_module(checker)


class RuntimeTests(unittest.TestCase):
    def test_path_budget_counts_separator_and_windows_utf16_and_fails_over_limit(self):
        self.assertEqual(checker.assert_path_budget("r" * 85, "p" * 169), 255)
        self.assertEqual(checker.assert_path_budget("r" * 89, "p" * 169), 259)
        with self.assertRaisesRegex(RuntimeError, "96 chars.*169 chars = 266 > 259.*MAX_PATH"):
            checker.assert_path_budget("r" * 96, "p" * 169)
        self.assertEqual(checker.assert_path_budget("İ zmir", "a", limit=8), 8)
        self.assertEqual(checker.assert_path_budget("root", "\U0001f600"), 7)
        with self.assertRaisesRegex(RuntimeError, "> 240"):
            checker.assert_path_budget("r" * 80, "p" * 160, limit=240)

    def test_longest_relative_path_matches_zip_and_extracted_tree(self):
        paths = ["short", "nested/" + "x" * 20, "folder/"]
        self.assertEqual(checker.longest_relative_path(paths), paths[1])
        self.assertEqual(checker.longest_relative_path([]), "")
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            (package / paths[1]).parent.mkdir()
            (package / paths[1]).write_text("fixture")
            (package / "short").write_text("fixture")
            self.assertEqual(checker.tree_longest_relative_path(package), paths[1])

    def test_short_install_root_escapes_nested_temp_tree_and_keeps_unicode_spaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            nested = Path(tmp) / ("nested" * 12) / ("artifacts" * 8)
            nested.mkdir(parents=True)
            with patch.object(checker.tempfile, "gettempdir", return_value=str(nested)):
                with checker.short_install_directory("p" * 169) as install:
                    self.assertIn("İ zmir", install.name)
                    self.assertTrue(install.is_dir())
                    self.assertLessEqual(checker.assert_path_budget(install, "p" * 169), 240)
                    self.assertNotEqual(install.parent, nested)
                self.assertFalse(install.exists())

    def test_long_notice_shortening_is_deterministic_preserves_extension_and_source_prefix(self):
        original = Path("deep/" * 12) / ("LICENSE_" + "x" * 100 + ".txt")
        first = runtime.notice_path("fixture", original)
        self.assertEqual(first, runtime.notice_path("fixture", original))
        self.assertNotEqual(first, runtime.notice_path("fixture", Path("other") / original))
        self.assertEqual(first.suffix, ".txt")
        self.assertTrue(first.stem.startswith("LICENSE_"))
        self.assertLessEqual(runtime.windows_path_length(Path("resources/notices") / first), 160)
        self.assertEqual(runtime.notice_path("fixture", Path("LICENSE.txt")),
                         Path("python-packages/fixture/LICENSE.txt"))

    def test_runtime_path_guard_accepts_boundary_and_rejects_long_payloads_not_just_notices(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            for directory in ("python", "app-src", "notices"):
                parent = target / directory
                parent.mkdir()
                available = 160 - len(f"resources/{directory}/")
                boundary = parent / ("x" * available)
                boundary.write_text("fixture")
                runtime.assert_packaged_path_limit(target)
                too_long = parent / ("x" * (available + 1))
                too_long.write_text("fixture")
                with self.assertRaisesRegex(RuntimeError, "161 > 160.*NSIS MAX_PATH"):
                    runtime.assert_packaged_path_limit(target)
                too_long.unlink()

    def test_package_process_filter_includes_names_paths_commands_and_cwd(self):
        def process(pid, **fields):
            return {"ProcessId": pid, "Name": "other.exe", **fields}

        processes = [
            process(1, Name="LUDO.EXE"),
            process(2, ExecutablePath=r"C:\Installed İzmir\resources\python\python.exe"),
            process(3, CommandLine=r'crashpad.exe --database="C:\Installed İzmir\crashes"'),
            process(4, cwd=r"c:\INSTALLED İzmir"),
            process(5, ExecutablePath=r"C:\Installed İzmir-other\python.exe"),
            process(6, CommandLine=r'python.exe "C:\Installed İzmir-other\test.py"'),
            process(7, CommandLine=r'python.exe "D:\copy\C:\Installed İzmir\test.py"'),
            process(8, ExecutablePath=None, CommandLine=None, cwd=None),
            process(checker.os.getpid(), Name="Ludo.exe"),
        ]
        self.assertEqual([p["ProcessId"] for p in checker.package_processes(
            processes, r"c:\Installed İzmir")], [1, 2, 3, 4])

    def test_shutdown_wait_requires_continuously_quiet_process_listing(self):
        now = [0]
        survivor = {"ProcessId": 123, "Name": "Ludo.exe"}
        listing = MagicMock(side_effect=[[survivor], [], [survivor], [], [], [], []])

        def sleep(seconds):
            now[0] += seconds

        checker.wait_for_package_exit(r"C:\app", timeout=10, quiet_period=1,
                                      listing=listing, clock=lambda: now[0], sleep=sleep)
        self.assertEqual(listing.call_count, 6)
        self.assertEqual(now[0], 2.5)

    def test_shutdown_timeout_lists_survivors_and_bounds_queries(self):
        now = [0]
        listing = MagicMock(return_value=[
            {"ProcessId": 123, "Name": "python.exe", "cwd": r"C:\app"}])

        def sleep(seconds):
            now[0] += seconds

        with self.assertRaisesRegex(RuntimeError, "Survivors:.*123.*python.exe"):
            checker.wait_for_package_exit(r"C:\app", timeout=1, listing=listing,
                                          clock=lambda: now[0], sleep=sleep)
        self.assertEqual(listing.call_args_list[0].kwargs["timeout"], 1)
        self.assertEqual(listing.call_args_list[1].kwargs["timeout"], .5)

    def test_timeout_captures_descendant_dialogs_before_killing_tree(self):
        child = MagicMock(pid=42)
        processes = [
            {"ProcessId": 44, "ParentProcessId": 43, "Name": "uninstaller.exe"},
            {"ProcessId": 43, "ParentProcessId": 42, "Name": "helper.exe"},
            {"ProcessId": 42, "ParentProcessId": 1, "Name": "setup.exe"},
            {"ProcessId": 50, "ParentProcessId": 1, "Name": "unrelated.exe"},
        ]
        events = []
        listing = MagicMock(return_value=processes)

        def windows(pids):
            self.assertEqual(pids, {42, 43, 44})
            events.append("diagnose")
            return ["Ludo Kurulumu", "Failed to uninstall old application files.: 2", "Tamam"]

        def execute(command, **kwargs):
            events.append("kill")
            self.assertEqual(command, ["taskkill", "/PID", "42", "/T", "/F"])
            self.assertEqual(kwargs["timeout"], 15)

        message = checker.diagnose_timeout(child, "setup /S", listing=listing,
                                          windows=windows, execute=execute)
        self.assertIn("Ludo Kurulumu", message)
        self.assertIn("application files.: 2", message)
        self.assertIn("uninstaller.exe", message)
        self.assertEqual(events, ["diagnose", "kill"])
        child.wait.assert_called_once_with(timeout=15)

    def test_timeout_still_kills_when_diagnostics_fail_and_reports_kill_failure(self):
        child = MagicMock(pid=42)
        listing = MagicMock(side_effect=subprocess.TimeoutExpired("powershell", 15))
        execute = MagicMock(side_effect=subprocess.CalledProcessError(1, "taskkill"))
        windows = MagicMock(return_value=["busy dialog"])
        message = checker.diagnose_timeout(child, "setup /S", listing=listing,
                                          windows=windows, execute=execute)
        self.assertIn("Diagnostic collection failed", message)
        self.assertIn("busy dialog", message)
        windows.assert_called_once_with({42})
        self.assertIn("Process-tree termination failed", message)
        child.kill.assert_called_once()
        child.wait.assert_called_once_with(timeout=15)

    def test_shutdown_enumeration_failure_is_not_treated_as_an_empty_listing(self):
        listing = MagicMock(side_effect=subprocess.TimeoutExpired("powershell", 15))
        with self.assertRaisesRegex(RuntimeError, "Cannot verify package shutdown.*process enumeration"):
            checker.wait_for_package_exit(r"C:\app", listing=listing)

    def test_timeout_reports_a_process_that_will_not_exit_without_waiting_forever(self):
        child = MagicMock(pid=42)
        child.wait.side_effect = subprocess.TimeoutExpired("setup", 15)
        message = checker.diagnose_timeout(
            child, "setup /S", listing=lambda **kwargs: [], windows=lambda pids: [],
            execute=MagicMock())
        self.assertIn("Process did not exit after termination", message)

    def test_package_command_waits_before_launch_and_preserves_nsis_directory_argument(self):
        package = Path("fixture root") / "installed İzmir"
        command = f'"setup.exe" /S /D={package}'
        child = MagicMock(pid=42)
        child.wait.return_value = 0
        with patch.object(checker, "wait_for_package_exit") as wait, \
                patch.object(checker.subprocess, "Popen", return_value=child) as launch:
            checker.run_package_command(command, package, {"fixture": "env"})
            wait.assert_called_once_with(package)
            launch.assert_called_once_with(command, env={"fixture": "env"}, cwd=package.parent)
            child.wait.assert_called_once_with(timeout=180)

    def test_package_command_timeout_is_diagnosed_and_nonzero_exit_is_not_hidden(self):
        child = MagicMock(pid=42)
        with patch.object(checker, "wait_for_package_exit"), \
                patch.object(checker.subprocess, "Popen", return_value=child), \
                patch.object(checker, "diagnose_timeout", return_value="dialog: busy") as diagnose:
            child.wait.side_effect = subprocess.TimeoutExpired("setup", 180)
            with self.assertRaisesRegex(RuntimeError, "dialog: busy"):
                checker.run_package_command("setup", Path("fixture/app"), {})
            diagnose.assert_called_once_with(child, "setup")
            child.wait.side_effect = None
            child.wait.return_value = 2
            with self.assertRaisesRegex(RuntimeError, "code 2.*First suspect.*MAX_PATH") as error:
                checker.run_package_command("setup", Path("fixture/app"), {})
            self.assertEqual(error.exception.__cause__.returncode, 2)
            child.wait.return_value = 3
            with self.assertRaises(subprocess.CalledProcessError) as error:
                checker.run_package_command("setup", Path("fixture/app"), {})
            self.assertEqual(error.exception.returncode, 3)

    def test_application_smoke_waits_for_remaining_app_tree(self):
        with patch.object(checker.shutil, "which", return_value="node"), \
                patch.object(checker.subprocess, "run"), \
                patch.object(checker, "wait_for_package_exit") as wait:
            checker.smoke_application(Path("fixture"), {})
            wait.assert_called_once_with(Path("fixture"))

    def test_read_only_acl_denies_only_writes_and_proves_both_operations(self):
        package = Path("fixture-package")
        with patch.object(checker.subprocess, "run") as execute, \
                patch.object(Path, "write_text", side_effect=PermissionError) as write, \
                patch.object(Path, "mkdir", side_effect=PermissionError) as mkdir:
            with checker.read_only_install(package, "fixture-sid"):
                write.assert_called_once_with("probe")
                mkdir.assert_called_once_with()
                self.assertEqual(execute.call_count, 1)
            deny = execute.call_args_list[0].args[0]
            self.assertEqual(deny[:3], ["icacls", str(package), "/deny"])
            rights = deny[3].removeprefix("*fixture-sid:(OI)(CI)(").removesuffix(")")
            self.assertEqual(set(rights.split(",")), {"WD", "AD", "WEA", "WA", "DC"})
            self.assertTrue({"W", "S", "RC", "D"}.isdisjoint(rights.split(",")))
            execute.assert_called_with(
                ["icacls", str(package), "/remove:d", "*fixture-sid", "/T", "/C"], check=True)

    def test_read_only_acl_rejects_writable_files_or_directories_and_cleans_up(self):
        for writable in ("file writes", "directory creation"):
            with self.subTest(writable=writable), \
                    patch.object(checker.subprocess, "run") as execute, \
                    patch.object(Path, "write_text",
                                 side_effect=None if writable == "file writes" else PermissionError), \
                    patch.object(Path, "mkdir"):
                with self.assertRaisesRegex(AssertionError, writable):
                    with checker.read_only_install(Path("fixture-package"), "fixture-sid"):
                        self.fail("Unproven ACL must not run the smoke checks")
                self.assertEqual(execute.call_count, 2)
                self.assertIn("/remove:d", execute.call_args.args[0])

    def test_read_only_acl_cleans_up_after_partial_setup_or_smoke_failure(self):
        for setup_failure in (False, True):
            with self.subTest(setup_failure=setup_failure):
                failure = subprocess.CalledProcessError(1, ["fixture"])
                with patch.object(checker.subprocess, "run",
                                  side_effect=[failure if setup_failure else None, None]) as execute, \
                        patch.object(Path, "write_text", side_effect=PermissionError), \
                        patch.object(Path, "mkdir", side_effect=PermissionError):
                    with self.assertRaises(subprocess.CalledProcessError) as error:
                        with checker.read_only_install(Path("fixture-package"), "fixture-sid"):
                            raise failure
                    self.assertIs(error.exception, failure)
                    self.assertEqual(execute.call_count, 2)
                    self.assertIn("/remove:d", execute.call_args.args[0])

    def test_read_only_acl_reports_cleanup_failure(self):
        failure = subprocess.CalledProcessError(1, ["icacls", "/remove:d"])
        with patch.object(checker.subprocess, "run", side_effect=[None, failure]), \
                patch.object(Path, "write_text", side_effect=PermissionError), \
                patch.object(Path, "mkdir", side_effect=PermissionError):
            with self.assertRaises(subprocess.CalledProcessError) as error:
                with checker.read_only_install(Path("fixture-package"), "fixture-sid"):
                    pass
            self.assertIs(error.exception, failure)

    def test_backend_smoke_checks_profiles_and_reports_rpc_failures_without_retry(self):
        cases = (
            (200, '{"result":{"current":"default"}}', None),
            (404, '{"error":"unknown method: get_profiles"}', RuntimeError),
            (200, '{"error":""}', AssertionError),
            (200, '{"result":null}', AssertionError),
            (200, '{"result":{"current":"other"}}', AssertionError),
        )
        for status, body, failure in cases:
            with self.subTest(status=status, body=body):
                child = MagicMock()
                child.poll.return_value = None
                child.returncode = 0

                def respond(request, timeout):
                    if isinstance(request, str):
                        return io.BytesIO(b"<html>built UI</html>")
                    self.assertTrue(request.full_url.endswith("/api/get_profiles"))
                    self.assertEqual(request.data, b'{"args":[]}')
                    if status >= 400:
                        raise checker.urllib.error.HTTPError(
                            request.full_url, status, "fixture", {}, io.BytesIO(body.encode()))
                    response = io.BytesIO(body.encode())
                    response.status = status
                    return response

                with patch.object(checker.subprocess, "Popen", return_value=child), \
                        patch.object(checker.urllib.request, "urlopen", side_effect=respond) as request, \
                        patch.object(checker.time, "sleep") as sleep:
                    if failure is None:
                        checker.smoke_backend(Path("fixture-package"), {})
                    else:
                        with self.assertRaises(failure) as error:
                            checker.smoke_backend(Path("fixture-package"), {})
                        self.assertIn(f"HTTP {status}", str(error.exception))
                        self.assertIn(body, str(error.exception))
                    self.assertEqual(request.call_count, 2)
                    sleep.assert_not_called()
                    child.stdin.close.assert_called_once()
                    child.wait.assert_called_once_with(timeout=15)

    def test_missing_artifacts_report_each_missing_package_and_failed_build_cause(self):
        for present in ((), ("setup.exe",), ("portable.zip",)):
            with self.subTest(present=present), tempfile.TemporaryDirectory() as tmp:
                desktop = Path(tmp)
                release = desktop / "release"
                if present:
                    release.mkdir()
                for suffix in present:
                    with (release / f"Ludo-v1.2.3-win-x64-{suffix}").open("wb") as artifact:
                        artifact.truncate(1_000_001)
                with patch.object(checker, "DESKTOP", desktop):
                    with self.assertRaises(RuntimeError) as error:
                        checker.require_artifacts("1.2.3")
                message = str(error.exception)
                for suffix in ("setup.exe", "portable.zip"):
                    self.assertEqual(f"Ludo-v1.2.3-win-x64-{suffix}" in message, suffix not in present)
                self.assertIn("npm run dist:windows", message)
                self.assertIn("hash-locked Python runtime install", message)

    def test_artifact_preflight_requires_both_complete_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            desktop = Path(tmp)
            release = desktop / "release"
            release.mkdir()
            installer = release / "Ludo-v1.2.3-win-x64-setup.exe"
            archive = release / "Ludo-v1.2.3-win-x64-portable.zip"
            for artifact in (installer, archive):
                with artifact.open("wb") as output:
                    output.truncate(1_000_001)
            with patch.object(checker, "DESKTOP", desktop):
                self.assertEqual(checker.require_artifacts("1.2.3"), (installer, archive))
                for artifact in (installer, archive):
                    with self.subTest(artifact=artifact.name):
                        with artifact.open("wb") as output:
                            output.truncate(1_000_000)
                        with self.assertRaisesRegex(RuntimeError, "Incomplete Windows package artifact"):
                            checker.require_artifacts("1.2.3")
                        with artifact.open("wb") as output:
                            output.truncate(1_000_001)

    def test_artifact_checks_refuse_existing_user_or_machine_installs_before_modification(self):
        for hive, view in ((1, 32), (2, 64)):
            with self.subTest(hive=hive, view=view):
                def open_key(found_hive, key, _reserved, access):
                    if found_hive == hive and access == 1 | view:
                        return MagicMock()
                    raise FileNotFoundError(key)
                registry = SimpleNamespace(HKEY_CURRENT_USER=1, HKEY_LOCAL_MACHINE=2,
                                           KEY_WOW64_32KEY=32, KEY_WOW64_64KEY=64,
                                           KEY_READ=1, OpenKey=open_key)
                with patch.dict(checker.sys.modules, winreg=registry), \
                        patch.object(checker.sys, "platform", "win32"), \
                        patch.object(checker.subprocess, "run") as execute:
                    with self.assertRaisesRegex(RuntimeError, "disposable account"):
                        checker.main()
                    execute.assert_not_called()

    def test_corrupt_cached_python_is_rejected_without_network_or_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            (cache / Path(runtime.PYTHON_URL).name).write_bytes(b"corrupt")
            with patch.object(runtime.urllib.request, "urlopen") as download:
                with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                    runtime.verified_python(cache)
                download.assert_not_called()

    def test_failed_download_does_not_leave_a_success_shaped_cache(self):
        import io
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            with patch.object(runtime.urllib.request, "urlopen", return_value=io.BytesIO(b"corrupt")):
                with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                    runtime.verified_python(cache)
            self.assertEqual(list(cache.iterdir()), [])

    def test_runtime_preparation_keeps_downloads_outside_clean_and_legacy_staging(self):
        for legacy in (False, True):
            with self.subTest(legacy=legacy), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                desktop = root / "desktop"
                (desktop / "dist").mkdir(parents=True)
                (desktop / "dist" / "index.html").write_text("built UI")
                (root / "decky_plugin").mkdir()
                for package in (desktop / "package.json", root / "decky_plugin" / "package.json"):
                    package.write_text(json.dumps({"version": "1.2.3"}))
                target = desktop / "runtime"
                if legacy:
                    (target / "_cache").mkdir(parents=True)
                    (target / "_cache" / "old.zip").write_bytes(b"legacy cache")

                def extract(destination):
                    self.assertEqual(destination, target / "python")
                    self.assertTrue(destination.is_dir())
                    self.assertFalse((target / "_cache").exists())
                    raise RuntimeError("fixture extraction boundary")

                with patch.object(runtime, "ROOT", root), patch.object(runtime, "DESKTOP", desktop), \
                        patch.object(runtime.sys, "platform", "win32"), \
                        patch.object(runtime.sys, "version_info", (3, 13)), \
                        patch.object(runtime.platform, "machine", return_value="AMD64"), \
                        patch.object(runtime.subprocess, "check_output", side_effect=[b"", "commit\n", ""]), \
                        patch.object(runtime, "verified_python", return_value=root / "python.zip") as download, \
                        patch.object(runtime.zipfile, "ZipFile") as archive:
                    archive.return_value.__enter__.return_value.extractall.side_effect = extract
                    with self.assertRaisesRegex(RuntimeError, "fixture extraction boundary"):
                        runtime.main()
                    download.assert_called_once_with(desktop / ".cache" / "windows-runtime")

    def test_staging_keeps_backend_helpers_and_built_assets_after_relocation(self):
        with tempfile.TemporaryDirectory(prefix="ludo-東京-") as tmp:
            base = Path(tmp)
            desktop = base / "source"
            (desktop / "backend").mkdir(parents=True)
            (desktop / "dist" / "assets").mkdir(parents=True)
            for name in ("server.py", "windows_lifetime.py"):
                (desktop / "backend" / name).write_text(name)
            (desktop / "package.json").write_text(json.dumps({"version": "1.2.3"}))
            (desktop / "dist" / "index.html").write_text("built UI")
            (desktop / "dist" / "assets" / "app.js").write_text("bundled JS")
            target = base / "packaged"
            with patch.object(runtime, "DESKTOP", desktop):
                runtime.stage_sources(target)
            moved = base / "relocated"
            target.rename(moved)
            source = moved / "app-src" / "desktop"
            self.assertEqual((source / "backend" / "windows_lifetime.py").read_text(), "windows_lifetime.py")
            self.assertEqual((source / "dist" / "assets" / "app.js").read_text(), "bundled JS")
            self.assertEqual(json.loads((source / "package.json").read_text())["version"], "1.2.3")

    def test_provenance_copies_license_variants_and_hashes_staged_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            (target / "python").mkdir()
            (target / "python" / "LICENSE.txt").write_text("Python license fixture")
            info = target / "python" / "Lib" / "site-packages" / "fixture-1.2.dist-info"
            info.mkdir(parents=True)
            (info / "METADATA").write_text("Name: fixture\nVersion: 1.2\n")
            (info / "LICENSE.rst").write_text("Fixture redistribution notice")
            long_source = Path(
                "extra/romm_sync_engine/bin/windows-x86_64/licenses/"
                "third_party__libchdr__deps__zlib-1.3.1__contrib__dotzlib__LICENSE_1_0.txt")
            long_file = info.parent / long_source
            long_file.parent.mkdir(parents=True)
            long_file.write_text("Long redistribution notice")
            (info / "RECORD").write_text(
                f"fixture-1.2.dist-info/LICENSE.rst,,\n{long_source.as_posix()},,\n")
            (target / "_cache").mkdir()
            (target / "_cache" / Path(runtime.PYTHON_URL).name).write_bytes(b"build-time download")
            (target / "unshipped.txt").write_text("not selected by electron-builder")
            (target / "app-src" / "desktop").mkdir(parents=True)
            (target / "app-src" / "desktop" / "server.py").write_text("backend fixture")
            with patch.object(runtime, "RENDERER_PACKAGES", ()):
                runtime.write_notices(target, "1.2.3", "fixture-commit")
            notices = target / "notices"
            payload = json.loads((notices / "provenance.json").read_text())
            self.assertEqual(payload["packages"][0]["licenses"][0],
                             "python-packages/fixture/fixture-1.2.dist-info/LICENSE.rst")
            self.assertEqual((notices / payload["packages"][0]["licenses"][0]).read_text(),
                             "Fixture redistribution notice")
            renamed = payload["packages"][0]["licenses"][1]
            self.assertNotEqual(renamed, f"python-packages/fixture/{long_source.as_posix()}")
            self.assertEqual(payload["packages"][0]["license_sources"][renamed], long_source.as_posix())
            self.assertEqual((notices / renamed).read_text(), "Long redistribution notice")
            self.assertEqual(payload["files"][f"notices/{renamed}"], runtime.sha256(notices / renamed))
            self.assertLessEqual(runtime.windows_path_length(f"resources/notices/{renamed}"), 160)
            self.assertEqual(payload["files"]["python/LICENSE.txt"],
                             runtime.sha256(target / "python" / "LICENSE.txt"))
            self.assertEqual(payload["version"], "1.2.3")
            self.assertEqual(payload["commit"], "fixture-commit")
            self.assertIsNone(payload["tag"], "an untagged candidate must not claim a release tag")
            resources = json.loads(subprocess.check_output(
                ["node", "-e",
                 "console.log(JSON.stringify(require('./electron-builder.windows.cjs').extraResources))"],
                cwd=TOOL.parents[1], text=True))
            shipped = {}
            for resource in resources:
                source = Path(resource["from"])
                if source.parts[0] != "runtime":
                    continue
                self.assertNotIn("filter", resource, "Regression fixture requires unfiltered runtime resources")
                for file in (target / source.relative_to("runtime")).rglob("*"):
                    if file.is_file():
                        name = (Path(resource["to"]) / file.relative_to(
                            target / source.relative_to("runtime"))).as_posix()
                        if name != "notices/provenance.json":
                            shipped[name] = runtime.sha256(file)
            self.assertEqual(payload["files"], shipped)
            self.assertFalse(any("_cache" in Path(name).parts for name in payload["files"]))

    def test_artifact_verification_rejects_changed_payload_and_wrong_release_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            resources = package / "resources"
            notices = resources / "notices"
            notices.mkdir(parents=True)
            for name in ("Ludo.exe", "LICENSES.chromium.html"):
                (package / name).write_bytes(b"fixture")
            (notices / "Ludo-LICENSE").write_bytes(b"fixture license")
            payload = resources / "backend.py"
            payload.write_bytes(b"original backend")
            provenance = {"version": "1.2.3", "tag": "v1.2.3",
                          "files": {"backend.py": runtime.sha256(payload)}}
            manifest = notices / "provenance.json"
            manifest.write_text(json.dumps(provenance), encoding="utf-8")
            checker.verify_files(package, "1.2.3")
            with self.assertRaisesRegex(AssertionError, "marker"):
                checker.verify_files(package, "1.2.3", "portable")
            marker = resources / "app-src" / "desktop" / "update-distribution.json"
            marker.parent.mkdir(parents=True)
            marker.write_text(json.dumps({"version": "1.2.3", "distribution": "portable"}))
            provenance["files"]["app-src/desktop/update-distribution.json"] = runtime.sha256(marker)
            manifest.write_text(json.dumps(provenance), encoding="utf-8")
            checker.verify_files(package, "1.2.3", "portable")
            with self.assertRaises(AssertionError):
                checker.verify_files(package, "1.2.3", "nsis")
            with self.assertRaises(AssertionError):
                checker.verify_files(package, "1.2.4")
            payload.write_bytes(b"changed backend")
            with self.assertRaisesRegex(AssertionError, "backend.py"):
                checker.verify_files(package, "1.2.3")
            payload.write_bytes(b"original backend")
            provenance["tag"] = "v1.2.4"
            manifest.write_text(json.dumps(provenance), encoding="utf-8")
            with self.assertRaises(AssertionError):
                checker.verify_files(package, "1.2.3")
            provenance["tag"] = "v1.2.3"
            manifest.write_text(json.dumps(provenance), encoding="utf-8")
            cache = resources / "python" / "__pycache__"
            cache.mkdir(parents=True)
            (cache / "fixture.pyc").write_bytes(b"generated runtime file")
            with self.assertRaisesRegex(AssertionError, "generated Python bytecode"):
                checker.verify_files(package, "1.2.3")

    def test_missing_redistribution_notice_fails_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            (target / "python").mkdir()
            (target / "python" / "LICENSE.txt").write_text("Python license fixture")
            info = target / "python" / "Lib" / "site-packages" / "fixture-1.2.dist-info"
            info.mkdir(parents=True)
            (info / "METADATA").write_text("Name: fixture\nVersion: 1.2\n")
            (info / "RECORD").write_text("")
            with self.assertRaisesRegex(RuntimeError, "No redistribution license"):
                with patch.object(runtime, "RENDERER_PACKAGES", ()):
                    runtime.write_notices(target, "1.2.3", "fixture-commit")

    def test_renderer_notices_include_locked_source_integrity_and_license(self):
        with tempfile.TemporaryDirectory() as tmp:
            desktop = Path(tmp)
            package = desktop / "node_modules" / "fixture"
            package.mkdir(parents=True)
            (package / "LICENSE").write_text("Renderer license fixture")
            metadata = {"version": "1.2", "resolved": "https://example.invalid/fixture",
                        "integrity": "sha512-fixture"}
            (desktop / "package-lock.json").write_text(json.dumps({"packages": {"node_modules/fixture": metadata}}))
            with patch.object(runtime, "DESKTOP", desktop), patch.object(runtime, "RENDERER_PACKAGES", ("fixture",)):
                result = runtime.renderer_notices(desktop / "notices")
            self.assertEqual(result[0]["integrity"], "sha512-fixture")
            self.assertEqual(result[0]["source"], "https://example.invalid/fixture")
            self.assertEqual((desktop / "notices" / result[0]["license"]).read_text(),
                             "Renderer license fixture")

    def test_missing_renderer_license_fails_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            desktop = Path(tmp)
            metadata = {"version": "1.2", "resolved": "https://example.invalid/fixture",
                        "integrity": "sha512-fixture"}
            (desktop / "package-lock.json").write_text(json.dumps({"packages": {"node_modules/fixture": metadata}}))
            with patch.object(runtime, "DESKTOP", desktop), patch.object(runtime, "RENDERER_PACKAGES", ("fixture",)):
                with self.assertRaisesRegex(RuntimeError, "renderer package fixture"):
                    runtime.renderer_notices(desktop / "notices")


if __name__ == "__main__":
    unittest.main()
