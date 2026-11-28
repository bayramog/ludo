#!/usr/bin/env python3
"""Native CI evidence for actual NSIS/ZIP artifacts, not Windows 11 acceptance."""
import csv
from contextlib import contextmanager
import hashlib
import json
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
        install = root / "installed İzmir"
        for attempt in range(2):
            # NSIS requires /D last and unquoted, even when the path contains spaces.
            subprocess.run(f'"{installer}" /S /D={install}', env=env, check=True, timeout=180)
            installed = verify_files(install, version, "nsis")
            marker = "app-src/desktop/update-distribution.json"
            assert installed == {**provenance, "files": {
                **provenance["files"], marker: installed["files"][marker]}}
            settings_roundtrip(install, env, roms)
            if attempt == 0:
                smoke_application(install, env)
            print(f"NSIS {'install' if attempt == 0 else 'reinstall'}: OK")
        uninstaller = install / "Uninstall Ludo.exe"
        subprocess.run(f'"{uninstaller}" /S _?={install}', env=env, check=True, timeout=180)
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
