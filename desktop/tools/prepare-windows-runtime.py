#!/usr/bin/env python3
"""Build the Windows x64 runtime; Python and pip are build-time tools only."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

DESKTOP = Path(__file__).resolve().parents[1]
ROOT = DESKTOP.parent
PYTHON_VERSION = "3.13.7"
PYTHON_URL = f"https://www.python.org/ftp/python/{PYTHON_VERSION}/python-{PYTHON_VERSION}-embed-amd64.zip"
PYTHON_SHA256 = "f6cca216a359be84797cabb54149ce5e062afb16cc7567eb7fc51cacb2d86b65"
RENDERER_PACKAGES = ("@fontsource-variable/inter", "react", "react-dom", "react-icons", "pdfjs-dist", "scheduler")
# Includes resources/: a 90-character install root stays below MAX_PATH (251).
MAX_PACKAGED_RELATIVE_PATH = 160


def windows_path_length(path):
    return len(str(path).encode("utf-16-le")) // 2


def notice_path(distribution, original, limit=MAX_PACKAGED_RELATIVE_PATH):
    relative = Path("python-packages") / distribution / original
    if windows_path_length(Path("resources/notices") / relative) <= limit:
        return relative
    # Flatten only long notices; the full source path remains in provenance.
    digest = hashlib.sha256(relative.as_posix().encode("utf-8")).hexdigest()[:16]
    parent = Path("python-packages") / distribution
    suffix = Path(original).suffix
    available = limit - windows_path_length(Path("resources/notices") / parent) - 1
    stem = Path(original).stem
    while stem and windows_path_length(f"{stem}-{digest}{suffix}") > available:
        stem = stem[:-1]
    if not stem:
        raise RuntimeError(f"Cannot shorten redistribution notice within {limit} chars: {relative}")
    return parent / f"{stem}-{digest}{suffix}"


def assert_packaged_path_limit(runtime, limit=MAX_PACKAGED_RELATIVE_PATH):
    for directory in ("python", "app-src", "notices"):
        for file in (runtime / directory).rglob("*"):
            relative = Path("resources") / file.relative_to(runtime)
            length = windows_path_length(relative)
            if length > limit:
                raise RuntimeError(
                    f"Packaged relative path {length} > {limit} chars: {relative.as_posix()}; "
                    "shorten the staged path to preserve NSIS MAX_PATH install/upgrade headroom")


def sha256(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verified_python(cache):
    cache.mkdir(parents=True, exist_ok=True)
    archive = cache / Path(PYTHON_URL).name
    if not archive.exists():
        partial = archive.with_suffix(".part")
        try:
            with urllib.request.urlopen(PYTHON_URL, timeout=120) as response, partial.open("wb") as output:
                shutil.copyfileobj(response, output)
            if sha256(partial) != PYTHON_SHA256:
                raise RuntimeError("Embedded Python download failed SHA-256 verification")
            partial.replace(archive)
        finally:
            partial.unlink(missing_ok=True)
    if sha256(archive) != PYTHON_SHA256:
        raise RuntimeError(f"Cached Python failed SHA-256 verification: {archive}")
    return archive


def stage_sources(runtime):
    source = runtime / "app-src" / "desktop"
    (source / "backend").mkdir(parents=True)
    for name in ("server.py", "windows_lifetime.py"):
        shutil.copy2(DESKTOP / "backend" / name, source / "backend" / name)
    shutil.copy2(DESKTOP / "package.json", source / "package.json")
    shutil.copytree(DESKTOP / "dist", source / "dist")


def renderer_notices(notices):
    lock = json.loads((DESKTOP / "package-lock.json").read_text())
    packages = []
    for name in RENDERER_PACKAGES:
        dependency = lock["packages"][f"node_modules/{name}"]
        license = DESKTOP / "node_modules" / name / "LICENSE"
        if not license.is_file():
            raise RuntimeError(f"No redistribution license found for renderer package {name}")
        destination = notices / "renderer-packages" / name / "LICENSE"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(license, destination)
        packages.append({"name": name, "version": dependency["version"],
                         "source": dependency["resolved"], "integrity": dependency["integrity"],
                         "license": destination.relative_to(notices).as_posix()})
    return packages


def write_notices(runtime, version, commit, tag=None):
    notices = runtime / "notices"
    notices.mkdir()
    shutil.copy2(ROOT / "LICENSE", notices / "Ludo-LICENSE")
    shutil.copy2(runtime / "python" / "LICENSE.txt", notices / "Python-LICENSE.txt")
    shutil.copy2(DESKTOP / "tools" / "windows-requirements.txt", notices / "windows-requirements.txt")
    renderer = renderer_notices(notices)
    distributions = []
    site = runtime / "python" / "Lib" / "site-packages"
    for dist in sorted(importlib.metadata.distributions(path=[str(site)]), key=lambda d: d.metadata["Name"]):
        copied = []
        license_sources = {}
        for file in dist.files or []:
            if any(part.lower().split(".")[0] in ("licenses", "license", "licence", "copying", "notice")
                   for part in file.parts):
                relative = notice_path(dist.metadata["Name"], file)
                destination = notices / relative
                if destination.exists():
                    raise RuntimeError(f"Redistribution notice destination collision: {relative}")
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dist.locate_file(file), destination)
                copied.append(destination.relative_to(notices).as_posix())
                license_sources[relative.as_posix()] = file.as_posix()
        # Local projects are covered by the repository's GPL license.
        if not copied and dist.metadata["Name"] not in ("ludo-app", "romm-sync-engine"):
            raise RuntimeError(f"No redistribution license found for {dist.metadata['Name']}")
        distributions.append({
            "name": dist.metadata["Name"], "version": dist.version,
            "source": dist.metadata.get_all("Project-URL") or [dist.metadata.get("Home-page")],
            "licenses": copied,
            "license_sources": license_sources,
        })
    files = {p.relative_to(runtime).as_posix(): sha256(p)
             for name in ("python", "app-src", "notices")
             for p in sorted((runtime / name).rglob("*")) if p.is_file()}
    provenance = {
        "version": version, "tag": tag, "commit": commit, "target": "windows-x64",
        "python": {"version": PYTHON_VERSION, "url": PYTHON_URL, "sha256": PYTHON_SHA256},
        "electron": json.loads((DESKTOP / "package-lock.json").read_text())["packages"]["node_modules/electron"]["version"],
        "packages": distributions, "renderer_packages": renderer, "files": files,
        "native_dependency_gate": "F1-04: Windows Sigil/NSZ acceptance remains open; no Linux .so is shipped.",
    }
    (notices / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    assert_packaged_path_limit(runtime)


def verify_runtime(runtime, version):
    with tempfile.TemporaryDirectory(prefix="ludo-runtime-check-") as home:
        env = {k: v for k, v in os.environ.items()
               if not k.upper().startswith("PYTHON") and k.upper() != "__PYVENV_LAUNCHER__"}
        env.update(HOME=home, USERPROFILE=home, LOCALAPPDATA=str(Path(home) / "Local"),
                   APPDATA=str(Path(home) / "Roaming"))
        # This is the actual embedded interpreter, not setup-python's interpreter.
        code = """
import sys
sys.path.insert(0, sys.argv[1])
import server
from romm_sync_engine import sync_core
import cryptography, PIL, psutil, py7zr, qrcode, socketio, watchdog
import brotli, inflate64, bcj, pyppmd
from Cryptodome.Cipher import AES
from backports import zstd
assert AES.new(b'0' * 16, AES.MODE_ECB).decrypt(AES.new(b'0' * 16, AES.MODE_ECB).encrypt(b'1' * 16)) == b'1' * 16
assert zstd.decompress(zstd.compress(b'native zstd fixture')) == b'native zstd fixture'
import tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / 'save.txt').write_bytes(b'fixture')
    with py7zr.SevenZipFile(root / 'test.7z', 'w', password='fixture-only') as archive:
        archive.write(root / 'save.txt', 'save.txt')
    with py7zr.SevenZipFile(root / 'test.7z', 'r', password='fixture-only') as archive:
        archive.extractall(root / 'restored')
    assert (root / 'restored' / 'save.txt').read_bytes() == b'fixture'
assert server.DESKTOP_HOST.version == sys.argv[2]
assert server.DESKTOP_HOST.asset_suffix == ''
assert server.DESKTOP_HOST.update_strategy == 'disabled'
assert sync_core.qr_matrix('https://example.com/pair?user_code=TEST1234')
print('Embedded Windows backend, native wheel imports and pairing QR: OK')
"""
        subprocess.run([str(runtime / "python" / "python.exe"), "-B", "-c", code,
                        str(runtime / "app-src" / "desktop" / "backend"), version], env=env, check=True)


def main():
    if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64"):
        raise SystemExit("Build the Windows runtime on a native Windows x64 runner")
    if sys.version_info[:2] != (3, 13):
        raise SystemExit("Use Python 3.13 to install the locked CPython 3.13 wheels")
    if not (DESKTOP / "dist" / "index.html").is_file():
        raise SystemExit("Build desktop/dist first: npm run build")
    if (ROOT / "app" / "ludo_app" / "_token.py").exists():
        raise SystemExit("Refusing to package a local embedded release credential")
    version = json.loads((DESKTOP / "package.json").read_text())["version"]
    plugin_version = json.loads((ROOT / "decky_plugin" / "package.json").read_text())["version"]
    if version != plugin_version:
        raise SystemExit("Desktop and Decky versions must agree")
    if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=all"], cwd=ROOT):
        raise SystemExit("Use a clean checkout before packaging so provenance identifies the shipped source")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    tags = subprocess.check_output(["git", "tag", "--points-at", "HEAD"], cwd=ROOT, text=True).splitlines()
    tag = f"v{version}" if f"v{version}" in tags else None
    runtime = DESKTOP / "runtime"
    archive = verified_python(DESKTOP / ".cache" / "windows-runtime")
    # Remove the legacy download cache as well as the explicitly owned outputs.
    for name in ("python", "app-src", "notices", "_cache"):
        if (runtime / name).exists():
            shutil.rmtree(runtime / name)
    python = runtime / "python"
    python.mkdir(parents=True)
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(python)
    site = python / "Lib" / "site-packages"
    subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                    "--no-compile", "--only-binary=:all:", "--require-hashes",
                    "--target", str(site), "-r", str(DESKTOP / "tools" / "windows-requirements.txt")], check=True)
    for project in ("engine", "app"):
        build = ROOT / project / "build"
        if build.exists():
            shutil.rmtree(build)
    subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                    "--no-compile", "--no-deps", "--target", str(site),
                    str(ROOT / "engine"), str(ROOT / "app")], check=True)
    if (site / "ludo_app" / "_token.py").exists():
        raise SystemExit("Refusing to ship an embedded release credential in the runtime")
    # Embedded Python's isolated search path is relative to python.exe, never the CWD.
    (python / "python313._pth").write_text("python313.zip\n.\nLib/site-packages\n", encoding="ascii")
    for library in site.rglob("*.so"):
        library.unlink()  # The engine's Linux-only Sigil package data is not a Windows DLL.
    stage_sources(runtime)
    verify_runtime(runtime, version)
    write_notices(runtime, version, commit, tag)
    print(f"Windows runtime ready: v{version} ({commit})")


if __name__ == "__main__":
    main()
