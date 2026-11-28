#!/usr/bin/env python3
"""Native CI evidence for actual NSIS/ZIP artifacts, not Windows 11 acceptance."""
import csv
from contextlib import contextmanager
import hashlib
import json
import ntpath
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
import zipfile

DESKTOP = Path(__file__).resolve().parents[1]
# Generic W also denies SYNCHRONIZE/READ_CONTROL, blocking CreateProcess.
READ_ONLY_DENY_RIGHTS = "WD,AD,WEA,WA,DC"


def longest_relative_path(paths):
    """Select a relative path by Windows UTF-16 length, including directories."""
    return max(paths, key=lambda path: (len(str(path).encode("utf-16-le")) // 2, str(path)),
               default="")


def assert_path_budget(root, longest_rel, limit=259):
    root_len = len(str(root).rstrip("\\/").encode("utf-16-le")) // 2
    relative_len = len(str(longest_rel).encode("utf-16-le")) // 2
    total = root_len + 1 + relative_len
    if total > limit:
        raise RuntimeError(
            f"install dir {root_len} chars + separator 1 + longest packaged path "
            f"{relative_len} chars = {total} > {limit}; NSIS uninstall/upgrade cannot "
            f"rename files beyond MAX_PATH. Use a shorter install root or shorten packaged "
            f"paths. Longest path: {longest_rel}")
    return total


def tree_longest_relative_path(package):
    return longest_relative_path(p.relative_to(package).as_posix() for p in package.rglob("*"))


@contextmanager
def short_install_directory(longest_rel):
    # Avoid the nested runner/artifact roots, but retain Unicode and spaces.
    anchor = Path(tempfile.gettempdir())
    while True:
        try:
            assert_path_budget(anchor / ("Ludo İ zmir-" + "x" * 8), longest_rel, limit=240)
            break
        except RuntimeError:
            if anchor == anchor.parent:
                raise
            anchor = anchor.parent
    with tempfile.TemporaryDirectory(prefix="Ludo İ zmir-", dir=anchor) as tmp:
        install = Path(tmp)
        assert_path_budget(install, longest_rel, limit=240)
        yield install


def process_cwd(pid):
    """Read same-account process cwd (CIM does not expose it), without injection."""
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    ntdll = ctypes.WinDLL("ntdll")
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.ReadProcessMemory.argtypes = [
        wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_size_t)]
    kernel.IsWow64Process.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
    ntdll.NtQueryInformationProcess.argtypes = [
        wintypes.HANDLE, wintypes.ULONG, ctypes.c_void_p, wintypes.ULONG,
        ctypes.c_void_p]
    handle = kernel.OpenProcess(0x410, False, pid)
    if not handle:
        error = ctypes.get_last_error()
        if error in (5, 87):  # Other accounts/protected processes, or already exited.
            return None
        raise ctypes.WinError(error)
    try:
        wow64 = wintypes.BOOL()
        if not kernel.IsWow64Process(handle, ctypes.byref(wow64)):
            raise ctypes.WinError(ctypes.get_last_error())
        width = 4 if wow64.value else ctypes.sizeof(ctypes.c_void_p)
        info = (ctypes.c_void_p * 6)()
        if ntdll.NtQueryInformationProcess(handle, 0, info, ctypes.sizeof(info), None) < 0:
            return None  # Process can exit between the CIM snapshot and this read.
        peb = info[1]
        if wow64.value:
            address = ctypes.c_void_p()
            if ntdll.NtQueryInformationProcess(
                    handle, 26, ctypes.byref(address), ctypes.sizeof(address), None) < 0:
                return None
            peb = address.value
        if not peb:
            return None  # Kernel processes have no user-mode process parameters.

        def read(address, size):
            data = ctypes.create_string_buffer(size)
            if not kernel.ReadProcessMemory(handle, address, data, size, None):
                error = ctypes.get_last_error()
                if error in (5, 299, 998):  # Inaccessible/vanishing process memory.
                    return None
                raise ctypes.WinError(error)
            return data.raw

        pointer = read(peb + (0x20 if width == 8 else 0x10), width)
        if pointer is None:
            return None
        params = int.from_bytes(pointer, "little")
        if not params:
            return None
        directory = read(params + (0x38 if width == 8 else 0x24), 16 if width == 8 else 8)
        if directory is None:
            return None
        length = int.from_bytes(directory[:2], "little")
        address = int.from_bytes(directory[8:] if width == 8 else directory[4:], "little")
        data = read(address, length)
        return data.decode("utf-16-le") if data is not None else None
    finally:
        kernel.CloseHandle(handle)


def list_windows_processes(timeout=15):
    import struct
    if struct.calcsize("P") != 8:
        raise RuntimeError("Windows x64 package checks require 64-bit Python for process-cwd diagnostics")
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    script = (
        "$ErrorActionPreference='Stop'; [Console]::OutputEncoding="
        "[System.Text.UTF8Encoding]::new(); "
        "@(Get-CimInstance Win32_Process | Select-Object "
        "ProcessId,ParentProcessId,Name,ExecutablePath,CommandLine) | ConvertTo-Json -Compress")
    result = subprocess.run([str(powershell), "-NoProfile", "-NonInteractive", "-Command", script],
                            check=True, capture_output=True, encoding="utf-8", timeout=timeout)
    processes = json.loads(result.stdout)
    for process in processes:
        if process["ProcessId"] != os.getpid():
            process["cwd"] = process_cwd(process["ProcessId"])
    return processes


def package_processes(processes, package):
    root = ntpath.normcase(ntpath.normpath(str(package)))

    def under(value):
        value = ntpath.normcase(ntpath.normpath(value or ""))
        return value == root or value.startswith(root + "\\")

    def command_under(command):
        command = ntpath.normcase(command or "")
        start = 0
        while (index := command.find(root, start)) != -1:
            end = index + len(root)
            if (index == 0 or command[index - 1] in ' \t"\'=') and (
                    end == len(command) or command[end] in '\\/ \t"\''):
                return True
            start = end
        return False

    return [process for process in processes if process["ProcessId"] != os.getpid() and (
        process.get("Name", "").casefold() == "ludo.exe" or
        under(process.get("ExecutablePath")) or under(process.get("cwd")) or
        command_under(process.get("CommandLine")))]


def wait_for_package_exit(package, timeout=60, quiet_period=3, *,
                          listing=list_windows_processes, clock=time.monotonic, sleep=time.sleep):
    deadline = clock() + timeout
    quiet_since = None
    survivors = []
    while True:
        remaining = deadline - clock()
        if remaining <= 0:
            raise RuntimeError(f"Timed out waiting for package shutdown: {package}\n"
                               f"Survivors: {json.dumps(survivors, ensure_ascii=False)}")
        try:
            survivors = package_processes(listing(timeout=min(15, remaining)), package)
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            raise RuntimeError(
                f"Cannot verify package shutdown: {package}; process enumeration failed: {error}; "
                f"stderr: {getattr(error, 'stderr', None)}; previous survivors: "
                f"{json.dumps(survivors, ensure_ascii=False)}") from error
        now = clock()
        if survivors:
            quiet_since = None
        elif quiet_since is None:
            quiet_since = now
        if now < deadline and quiet_since is not None and now - quiet_since >= quiet_period:
            return
        sleep(min(.5, max(0, deadline - now)))


def process_tree(processes, pid):
    pids = {pid}
    while True:
        children = {p["ProcessId"] for p in processes if p["ParentProcessId"] in pids}
        if children <= pids:
            return pids
        pids.update(children)


def window_texts(pids):
    import ctypes
    from ctypes import wintypes
    user = ctypes.WinDLL("user32", use_last_error=True)
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = [callback, wintypes.LPARAM]
    user.EnumChildWindows.argtypes = [wintypes.HWND, callback, wintypes.LPARAM]
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.SendMessageTimeoutW.argtypes = [
        wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
        wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t)]
    texts = []

    @callback
    def collect(hwnd, _):
        # WM_GETTEXT also retrieves child controls; bound sends to hung windows.
        buffer = ctypes.create_unicode_buffer(4096)
        result = ctypes.c_size_t()
        if user.SendMessageTimeoutW(hwnd, 0xD, len(buffer), ctypes.addressof(buffer),
                                    2, 200, ctypes.byref(result)) and buffer.value:
            texts.append(buffer.value)
        return True

    @callback
    def top(hwnd, _):
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids:
            collect(hwnd, 0)
            user.EnumChildWindows(hwnd, collect, 0)
        return True

    if not user.EnumWindows(top, 0):
        raise ctypes.WinError(ctypes.get_last_error())
    return texts


def diagnose_timeout(child, command, *, listing=list_windows_processes,
                     windows=window_texts, execute=subprocess.run):
    details = [f"Package command timed out (PID {child.pid}): {command}"]
    pids = {child.pid}
    try:
        try:
            processes = listing(timeout=15)
            pids = process_tree(processes, child.pid)
            details.append("Processes: " + json.dumps(processes, ensure_ascii=False))
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            details.append(f"Diagnostic collection failed (processes): {error}")
        try:
            details.append("Dialog text: " + json.dumps(windows(pids), ensure_ascii=False))
        except OSError as error:
            details.append(f"Diagnostic collection failed (windows): {error}")
    finally:
        try:
            execute(["taskkill", "/PID", str(child.pid), "/T", "/F"],
                    check=True, capture_output=True, timeout=15)
        except (OSError, subprocess.SubprocessError) as error:
            details.append(f"Process-tree termination failed: {error}")
            try:
                child.kill()
            except OSError as error:
                details.append(f"Direct process termination failed: {error}")
        try:
            child.wait(timeout=15)
        except subprocess.TimeoutExpired as error:
            details.append(f"Process did not exit after termination: {error}")
    return "\n".join(details)


def run_package_command(command, package, env, timeout=180):
    wait_for_package_exit(package)
    # Never inherit a cwd in the directory the uninstaller needs to remove.
    child = subprocess.Popen(command, env=env, cwd=package.parent)
    try:
        code = child.wait(timeout=timeout)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(diagnose_timeout(child, command)) from error
    if code:
        if code == 2:
            raise RuntimeError(
                f"Package command exited with code 2: {command}. First suspect for NSIS "
                "reinstall: MAX_PATH budget; check the real install dir plus longest "
                "packaged path against 259 (NSIS Rename does not use the extended-path "
                "prefix). This is not a transient failure; do not retry.") from \
                subprocess.CalledProcessError(code, command)
        raise subprocess.CalledProcessError(code, command)


@contextmanager
def read_only_install(package, sid):
    try:
        subprocess.run(["icacls", str(package), "/deny",
                        f"*{sid}:(OI)(CI)({READ_ONLY_DENY_RIGHTS})"],
                       check=True, stdout=subprocess.DEVNULL)
        for probe, operation in (
                ("file writes", lambda: (package / "must-not-write").write_text("probe")),
                ("directory creation", lambda: (package / "must-not-create").mkdir())):
            try:
                operation()
            except PermissionError:
                pass
            else:
                raise AssertionError(f"Read-only ACL did not deny {probe}")
        yield
    finally:
        # Continue through all descendants after an error, but still report failure.
        subprocess.run(["icacls", str(package), "/remove:d", f"*{sid}", "/T", "/C"],
                       check=True)


def require_artifacts(version):
    artifacts = tuple(DESKTOP / "release" / f"Ludo-v{version}-win-x64-{suffix}"
                      for suffix in ("setup.exe", "portable.zip"))
    missing = [str(artifact) for artifact in artifacts if not artifact.is_file()]
    if missing:
        raise RuntimeError(
            "Missing Windows package artifacts:\n" + "\n".join(missing) +
            "\nRun npm run dist:windows from desktop and resolve any build errors "
            "(including the hash-locked Python runtime install) before running artifact checks.")
    for artifact in artifacts:
        size = artifact.stat().st_size
        if size <= 1_000_000:
            raise RuntimeError(
                f"Incomplete Windows package artifact: {artifact} ({size} bytes; must exceed 1 MB). "
                "Re-run npm run dist:windows successfully before running artifact checks.")
    return artifacts


def clean_env(home):
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("PYTHON", "LUDO_", "ROMM_"))
           and k.upper() not in ("HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA",
                                "__PYVENV_LAUNCHER__", "ELECTRON_RUN_AS_NODE", "NODE_OPTIONS")}
    env.update(HOME=str(home), USERPROFILE=str(home), LOCALAPPDATA=str(home / "Local"),
               APPDATA=str(home / "Roaming"), PATH=str(Path(os.environ["SystemRoot"]) / "System32"))
    return env


def verify_files(package, version, distribution=None):
    resources = package / "resources"
    provenance = json.loads((resources / "notices" / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["version"] == version and provenance["tag"] in (None, f"v{version}")
    assert (package / "Ludo.exe").is_file()
    assert (package / "LICENSES.chromium.html").is_file()
    assert (resources / "notices" / "Ludo-LICENSE").is_file()
    for name, expected in provenance["files"].items():
        with (resources / name).open("rb") as file:
            assert hashlib.file_digest(file, "sha256").hexdigest() == expected, name
    for directory in ("python", "app-src"):
        assert not any((resources / directory).rglob("*.pyc")), "Runtime contains generated Python bytecode"
    if distribution is not None:
        marker = "app-src/desktop/update-distribution.json"
        assert marker in provenance["files"], "Update distribution marker must be in the hashed manifest"
        assert json.loads((resources / marker).read_text(encoding="utf-8")) == {
            "version": version, "distribution": distribution}
    return provenance


def settings_roundtrip(package, env, expected):
    code = """
import sys
from romm_sync_engine import paths
paths.set_app_id('ludo')
paths.set_library_dir_name('Ludo')
from romm_sync_engine.sync_core import SettingsManager
s = SettingsManager()
if sys.argv[1] == 'write':
    s.set('Download', 'rom_directory', sys.argv[2])
    s.set('Download', 'save_directory', sys.argv[2] + '/saves')
assert s.get('Download', 'rom_directory') == sys.argv[2]
assert s.get('Download', 'save_directory') == sys.argv[2] + '/saves'
assert paths.machine_dir().is_relative_to(__import__('pathlib').Path(__import__('os').environ['LOCALAPPDATA']))
"""
    python = package / "resources" / "python" / "python.exe"
    state = Path(env["LOCALAPPDATA"]) / "ludo" / "settings.ini"
    mode = "read" if state.exists() else "write"
    subprocess.run([str(python), "-B", "-c", code, mode, str(expected)], env=env, cwd=package, check=True)


def smoke_backend(package, env):
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    env = dict(env, ROMM_HOST="127.0.0.1", ROMM_PORT=str(port), LUDO_OWNER_PIPE="1")
    resources = package / "resources"
    with tempfile.TemporaryFile() as log:
        child = subprocess.Popen([str(resources / "python" / "python.exe"), "-B",
                                  str(resources / "app-src" / "desktop" / "backend" / "server.py")],
                                 env=env, cwd=package, stdin=subprocess.PIPE, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 60
            while True:
                if child.poll() is not None:
                    log.seek(0)
                    raise RuntimeError(log.read().decode("utf-8", errors="replace"))
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1) as response:
                        assert b"<html" in response.read().lower()
                    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/get_profiles",
                                                     data=b'{"args":[]}', headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(request, timeout=5) as response:
                        body = response.read().decode("utf-8")
                        diagnostic = f"get_profiles returned HTTP {response.status}: {body}"
                        assert 200 <= response.status < 300, diagnostic
                        reply = json.loads(body)
                        assert "error" not in reply, diagnostic
                        assert isinstance(reply.get("result"), dict), diagnostic
                        assert reply["result"].get("current") == "default", diagnostic
                    break
                except urllib.error.HTTPError as error:
                    body = error.read().decode("utf-8", errors="replace")
                    raise RuntimeError(
                        f"Backend smoke request {error.url} returned HTTP {error.code}: {body}") from error
                except (urllib.error.URLError, TimeoutError):
                    if time.monotonic() >= deadline:
                        log.seek(0)
                        raise RuntimeError(log.read().decode("utf-8", errors="replace"))
                    time.sleep(.2)
        finally:
            child.stdin.close()  # Production owner-pipe EOF, not TerminateProcess.
            try:
                child.wait(timeout=15)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                raise
        assert child.returncode == 0, f"Backend did not shut down cleanly: {child.returncode}"


def smoke_application(package, env, storage_mode="read"):
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Install Node on the builder to run the packaged-executable test harness")
    subprocess.run([node, str(DESKTOP / "tests" / "windows-app.native.mjs"), str(package / "Ludo.exe"), storage_mode],
                   env=env, check=True, timeout=120)
    wait_for_package_exit(package)


def main():
    if sys.platform != "win32":
        raise SystemExit("Run artifact checks on Windows x64")
    import winreg
    config = json.loads((DESKTOP / "package.json").read_text(encoding="utf-8"))
    version = config["version"]
    # HOME/APPDATA fixtures do not isolate NSIS's real account registry.
    guid = str(uuid.uuid5(uuid.UUID("50e065bc-3134-11e6-9bab-38c9862bdaf3"), config["build"]["appId"]))
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
            for key in (f"Software\\{guid}",
                        f"Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{guid}"):
                try:
                    existing = winreg.OpenKey(hive, key, 0, winreg.KEY_READ | view)
                except FileNotFoundError:
                    continue
                with existing:
                    raise RuntimeError("Artifact checks require a disposable account with no existing Ludo installation")
    installer, archive = require_artifacts(version)
    with tempfile.TemporaryDirectory(prefix="ludo-artifacts-") as tmp:
        root = Path(tmp)
        home = root / "fresh-user-東京"
        home.mkdir()
        env = clean_env(home)
        ui_state = home / "Roaming" / "ludo-desktop" / "Local Storage" / "fixture"
        ui_state.parent.mkdir(parents=True)
        ui_state.write_bytes(b"retained UI state fixture")
        package = root / "portable İzmir"
        with zipfile.ZipFile(archive) as bundle:
            paths = [entry.filename.rstrip("/") for entry in bundle.infolist()]
            print("Top 10 longest portable ZIP relative paths (Windows UTF-16 chars):")
            for path in sorted(paths, key=lambda p: (len(p.encode("utf-16-le")) // 2, p),
                               reverse=True)[:10]:
                print(f"{len(path.encode('utf-16-le')) // 2}: {path}")
            bundle.extractall(package)
        provenance = verify_files(package, version, "portable")
        roms = home / "ROMs-東京"
        roms.mkdir()
        (roms / "keep.rom").write_bytes(b"user selected data fixture")
        (roms / "saves").mkdir()
        (roms / "saves" / "keep.sav").write_bytes(b"retained save fixture")
        settings_roundtrip(package, env, roms)
        smoke_application(package, env, "seed")
        verify_files(package, version)
        state = home / "Local" / "ludo" / "settings.ini"
        backup = state.with_suffix(".ini.backup")
        moved = root / "relocated 東京"
        package.rename(moved)
        settings_roundtrip(moved, env, roms)
        # Deny writes with a real Windows ACL, and prove the denial took effect.
        identity = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"], text=True)
        sid = next(csv.reader([identity.strip()]))[1]
        with read_only_install(moved, sid):
            smoke_backend(moved, env)
            smoke_application(moved, env)
            verify_files(moved, version)
        shutil.copy2(state, backup)
        longest_rel = tree_longest_relative_path(moved)
        with short_install_directory(longest_rel) as install:
            print(f"NSIS path budget: {assert_path_budget(install, longest_rel)} <= 240 "
                  f"(MAX_PATH ceiling 259); install root: {install}")
            for attempt in range(2):
                assert_path_budget(install, longest_rel)
                # NSIS requires /D last and unquoted, even when the path contains spaces.
                run_package_command(f'"{installer}" /S /D={install}', install, env)
                assert_path_budget(install, tree_longest_relative_path(install))
                installed = verify_files(install, version, "nsis")
                marker = "app-src/desktop/update-distribution.json"
                assert installed == {**provenance, "files": {
                    **provenance["files"], marker: installed["files"][marker]}}
                settings_roundtrip(install, env, roms)
                if attempt == 0:
                    smoke_application(install, env)
                print(f"NSIS {'install' if attempt == 0 else 'reinstall'}: OK")
            uninstaller = install / "Uninstall Ludo.exe"
            assert_path_budget(install, tree_longest_relative_path(install))
            run_package_command(f'"{uninstaller}" /S _?={install}', install, env)
            assert not (install / "Ludo.exe").exists(), "Uninstall left the application executable"
        assert state.read_bytes() == backup.read_bytes(), "Uninstall altered settings"
        assert (roms / "keep.rom").read_bytes() == b"user selected data fixture"
        assert (roms / "saves" / "keep.sav").read_bytes() == b"retained save fixture"
        assert ui_state.read_bytes() == b"retained UI state fixture"
        # Return to the retained ZIP after uninstall; no schema or credential migration.
        settings_roundtrip(moved, env, roms)
        smoke_application(moved, env)
        print("ZIP isolated user-state fixture, Unicode, relocation, read-only runtime and HTTP/owner shutdown: OK")
        print("NSIS uninstall and return to retained ZIP preserve settings/ROM fixtures: OK")
        print("Different-version upgrade/rollback and real pairing/sync remain Windows 11 live gates")


if __name__ == "__main__":
    main()
