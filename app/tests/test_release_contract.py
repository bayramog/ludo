"""Non-publishing release rehearsal: synthetic assets, no GitHub calls."""
import importlib.util
import hashlib
import json
import struct
import zipfile
from pathlib import Path

import pytest


spec = importlib.util.spec_from_file_location(
    "release_contract", Path(__file__).resolve().parents[2] / "scripts/release_contract.py")
contract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contract)
VERSION = "1.2.3-beta.4"
COMMIT = "a" * 40


def pe(machine=0x8664):
    header = bytearray(64)
    header[:2] = b"MZ"
    struct.pack_into("<I", header, 60, 64)
    return header + b"PE\0\0" + struct.pack("<H", machine) + b"x" * 1_000_001


@pytest.fixture
def assets(tmp_path):
    tmp_path = tmp_path / "dist"
    tmp_path.mkdir()
    for suffix in contract.SUFFIXES:
        path = tmp_path / f"Ludo-v{VERSION}{suffix}"
        if suffix.endswith(".zip"):
            with zipfile.ZipFile(path, "w") as archive:
                if suffix == "-decky.zip":
                    archive.writestr("Ludo/package.json", json.dumps({"version": VERSION}))
                    archive.writestr("Ludo/payload", b"x" * 1_000_001)
                else:
                    archive.writestr("Ludo/Ludo.exe", pe())
                    archive.writestr("Ludo/resources/app.asar", b"fixture")
        else:
            header = bytearray(64)
            if suffix.endswith(".AppImage"):
                header[:6] = b"\x7fELF\x02\x01"
                header[8:11] = b"AI\x02"
                struct.pack_into("<H", header, 18, 62 if "x86_64" in suffix else 183)
            else:
                path.write_bytes(pe(0x14c))
                continue
            path.write_bytes(header + b"PE\0\0" + b"x" * 1_000_001)
    return tmp_path


def test_complete_rehearsal_and_publication_rollback(assets):
    manifest = contract.verify_assets(assets, VERSION, COMMIT)
    assert len(manifest["assets"]) == 5
    release = {"tag_name": f"v{VERSION}", "draft": False, "prerelease": True,
               "assets": manifest["assets"] + [
                   {"name": "SHA256SUMS", "size": 500},
                   {"name": "release-manifest.json", "size": 1000}]}
    contract.verify_published(release, manifest)
    # Withdrawal is a catalog change, never a retag or replacement of bits.
    release["draft"] = True
    with pytest.raises(ValueError, match="not published"):
        contract.verify_published(release, manifest)


@pytest.mark.parametrize("suffix", contract.SUFFIXES)
def test_missing_platform_blocks_every_release(assets, suffix):
    (assets / f"Ludo-v{VERSION}{suffix}").unlink()
    with pytest.raises(ValueError, match="asset set mismatch"):
        contract.verify_assets(assets, VERSION, COMMIT)


@pytest.mark.parametrize("mutation", [
    "small", "wrong-arch", "wrong-version", "extra", "unprefixed-extra", "bad-pe", "bad-pe-offset",
])
def test_invalid_artifacts_block_publication(assets, mutation):
    path = assets / f"Ludo-v{VERSION}-x86_64.AppImage"
    if mutation == "small":
        path.write_bytes(b"bad")
    elif mutation == "wrong-arch":
        data = bytearray(path.read_bytes())
        struct.pack_into("<H", data, 18, 183)
        path.write_bytes(data)
    elif mutation == "wrong-version":
        with zipfile.ZipFile(assets / f"Ludo-v{VERSION}-decky.zip", "w") as archive:
            archive.writestr("Ludo/package.json", '{"version":"0.0.0"}')
            archive.writestr("Ludo/payload", b"x" * 1_000_001)
    elif mutation == "extra":
        (assets / "Ludo-v0.0.0-win-x64-portable.zip").write_bytes(b"old")
    elif mutation == "unprefixed-extra":
        (assets / "unexpected.zip").write_bytes(b"old")
    elif mutation == "bad-pe-offset":
        installer = assets / f"Ludo-v{VERSION}-win-x64-setup.exe"
        data = bytearray(installer.read_bytes())
        struct.pack_into("<I", data, 60, 0)
        installer.write_bytes(data)
    else:
        (assets / f"Ludo-v{VERSION}-win-x64-setup.exe").write_bytes(b"x" * 1_000_001)
    with pytest.raises(ValueError):
        contract.verify_assets(assets, VERSION, COMMIT)


def test_dispatch_tag_not_branch_and_both_versions(tmp_path):
    for package in ("desktop", "decky_plugin"):
        (tmp_path / package).mkdir()
        (tmp_path / package / "package.json").write_text(json.dumps({"version": VERSION}))
    assert contract.version_from_tag(tmp_path, f"v{VERSION}") == VERSION
    with pytest.raises(ValueError, match="invalid release tag"):
        contract.version_from_tag(tmp_path, "dev")
    (tmp_path / "desktop/package.json").write_text('{"version":"0.0.0"}')
    with pytest.raises(ValueError, match="disagrees"):
        contract.version_from_tag(tmp_path, f"v{VERSION}")


def test_partial_staged_release_never_becomes_publishable(assets):
    manifest = contract.verify_assets(assets, VERSION, COMMIT)
    release = {"tag_name": f"v{VERSION}", "draft": True, "prerelease": True,
               "assets": manifest["assets"][:-1]}
    with pytest.raises(ValueError, match="assets disagree"):
        contract.verify_published(release, manifest, draft=True)


def test_cli_writes_reusable_provenance_without_changing_artifacts(assets, monkeypatch):
    root = assets.parent / "source"
    root.mkdir()
    for package in ("desktop", "decky_plugin"):
        (root / package).mkdir()
        (root / package / "package.json").write_text(json.dumps({"version": VERSION}))
    before = contract.verify_assets(assets, VERSION, COMMIT)
    monkeypatch.setattr("sys.argv", [
        "release_contract.py", "--root", str(root), "--tag", f"v{VERSION}",
        "--assets", str(assets), "--commit", COMMIT])
    contract.main()
    manifest = json.loads((assets / "release-manifest.json").read_text())
    assert manifest == before
    sums = (assets / "SHA256SUMS").read_bytes().decode("utf-8").split("\n")
    assert sums.pop() == ""
    checksums = dict(line.split("  ", 1)[::-1] for line in sums)
    assert checksums == {
        asset["name"]: hashlib.sha256((assets / asset["name"]).read_bytes()).hexdigest()
        for asset in manifest["assets"]}
    assert contract.verify_assets(assets, VERSION, COMMIT) == before
    # A retry must not let its own provenance files count as extra product assets.
    contract.main()
    assert json.loads((assets / "release-manifest.json").read_text()) == before


def test_withdrawing_release_restores_previous_updater_candidate(monkeypatch):
    from ludo_app import backend

    def release(version):
        return {"tag_name": f"v{version}", "prerelease": True,
                "assets": [{"name": f"Ludo-v{version}{s}"} for s in contract.SUFFIXES]}

    previous = release("1.2.3-beta.3")
    current = release(VERSION)
    catalog = [previous, current]
    monkeypatch.setattr(backend, "_iter_releases", lambda repository=None: iter(catalog))
    for suffix in contract.SUFFIXES:
        assert backend.select_release("beta", suffix) is current
    catalog.remove(current)
    for suffix in contract.SUFFIXES:
        assert backend.select_release("beta", suffix) is previous


@pytest.mark.parametrize("separator", ["/", "\\"], ids=["posix", "windows"])
@pytest.mark.parametrize("path", [
    "../escape", "/absolute", "C:/drive", "//server/share/file",
    "Ludo\\backslash", "Ludo/CON.txt", "Ludo/trailing.", "Ludo/trailing ",
    "Ludo/file:stream", "Ludo/./file", "Ludo//file",
    "ludo/LUDO.EXE", "Ludo/resources", "Ludo/control\x01",
])
def test_windows_archive_rejects_unsafe_or_colliding_paths(assets, path, separator, monkeypatch):
    archive_path = assets / f"Ludo-v{VERSION}-win-x64-portable.zip"
    with monkeypatch.context() as patch:
        patch.setattr(zipfile.os, "sep", separator)
        entry = zipfile.ZipInfo(path)
        # Preserve malformed member names that the Windows ZIP writer normalizes.
        entry.filename = entry.orig_filename
        with zipfile.ZipFile(archive_path, "a") as archive:
            archive.writestr(entry, b"invalid")
        with zipfile.ZipFile(archive_path) as archive:
            assert archive.infolist()[-1].orig_filename == path
        with pytest.raises(ValueError, match="Windows ZIP"):
            contract.verify_assets(assets, VERSION, COMMIT)


@pytest.mark.parametrize("problem", ["missing-exe", "x86", "bad-pe", "missing-asar", "symlink"])
def test_windows_archive_requires_usable_x64_layout(assets, problem):
    archive_path = assets / f"Ludo-v{VERSION}-win-x64-portable.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        if problem != "missing-exe":
            if problem == "symlink":
                entry = zipfile.ZipInfo("Ludo/Ludo.exe")
                entry.create_system = 3
                entry.external_attr = 0o120777 << 16
                archive.writestr(entry, b"target")
            else:
                archive.writestr("Ludo/Ludo.exe", b"invalid" if problem == "bad-pe"
                                 else pe(0x14c if problem == "x86" else 0x8664))
        if problem != "missing-asar":
            archive.writestr("Ludo/resources/app.asar", b"fixture")
        archive.writestr("padding", b"x" * 1_000_001)
    with pytest.raises(ValueError):
        contract.verify_assets(assets, VERSION, COMMIT)


def test_portable_unicode_root_and_case_insensitive_layout(assets):
    archive_path = assets / f"Ludo-v{VERSION}-win-x64-portable.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("Lud\u00f6/LUDO.EXE", pe())
        archive.writestr("Lud\u00f6/Resources/App.Asar", b"fixture")
    assert contract.verify_assets(assets, VERSION, COMMIT)["version"] == VERSION


@pytest.mark.parametrize("problem", ["duplicate-release", "duplicate-manifest", "checksum", "commit"])
def test_publication_rejects_ambiguous_or_invalid_provenance(assets, problem):
    manifest = contract.verify_assets(assets, VERSION, COMMIT)
    release = {"tag_name": f"v{VERSION}", "draft": False, "prerelease": True,
               "assets": [a.copy() for a in manifest["assets"]] + [
                   {"name": "SHA256SUMS", "size": 500},
                   {"name": "release-manifest.json", "size": 1000}]}
    if problem == "duplicate-release":
        release["assets"].append(release["assets"][0].copy())
    elif problem == "duplicate-manifest":
        manifest["assets"].append(manifest["assets"][0].copy())
    elif problem == "checksum":
        manifest["assets"][0]["sha256"] = "invalid"
    else:
        manifest["commit"] = "invalid"
    with pytest.raises(ValueError):
        contract.verify_published(release, manifest)


@pytest.mark.parametrize("problem", [None, "corrupt", "unreachable"])
def test_anonymous_verification_downloads_every_platform(assets, monkeypatch, problem):
    import requests

    manifest = contract.verify_assets(assets, VERSION, COMMIT)
    release = {"tag_name": f"v{VERSION}", "draft": False, "prerelease": True,
               "assets": [dict(a, browser_download_url=f"https://example.test/{a['name']}")
                          for a in manifest["assets"]] + [
                   {"name": "SHA256SUMS", "size": 500},
                   {"name": "release-manifest.json", "size": 1000}]}
    downloaded = []

    class Response:
        def __init__(self, name):
            self.name = name

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def raise_for_status(self):
            if problem == "unreachable":
                raise requests.HTTPError("anonymous download forbidden")

        def iter_content(self, chunk_size):
            data = (assets / self.name).read_bytes()
            if problem == "corrupt":
                data = b"z" + data[1:]
            for offset in range(0, len(data), chunk_size):
                yield data[offset:offset + chunk_size]

    def get(url, *, stream, timeout):
        name = url.rsplit("/", 1)[1]
        downloaded.append(name)
        return Response(name)

    monkeypatch.setattr(requests, "get", get)
    if problem:
        with pytest.raises(ValueError if problem == "corrupt" else requests.HTTPError):
            contract.verify_downloads(release, manifest)
    else:
        contract.verify_downloads(release, manifest)
        assert set(downloaded) == {a["name"] for a in manifest["assets"]}


@pytest.mark.parametrize("tag", ["v01.2.3", "v1.2.3-beta..4", "v1.2.3-."])
def test_malformed_tag_fails_before_reading_packages(tmp_path, tag):
    with pytest.raises(ValueError, match="invalid release tag"):
        contract.version_from_tag(tmp_path, tag)


def test_cli_rejects_publication_check_without_assets(monkeypatch):
    monkeypatch.setattr("sys.argv", [
        "release_contract.py", "--tag", f"v{VERSION}", "--published", "release.json"])
    with pytest.raises(SystemExit) as error:
        contract.main()
    assert error.value.code == 2


@pytest.mark.parametrize("repository", [None, "bayramog/ludo"])
def test_anonymous_script_preserves_shipping_source_unless_overridden(assets, monkeypatch, repository):
    import sys
    import requests
    from ludo_app import backend

    manifest = contract.verify_assets(assets, VERSION, COMMIT)
    release = {"tag_name": f"v{VERSION}", "draft": False, "prerelease": True,
               "assets": [dict(a, browser_download_url=f"https://example.test/{a['name']}")
                          for a in manifest["assets"]] + [
                   {"name": "SHA256SUMS", "size": 500},
                   {"name": "release-manifest.json", "size": 1000,
                    "browser_download_url": "https://example.test/manifest"}]}
    root = Path(__file__).resolve().parents[2]
    monkeypatch.setattr(backend, "GITHUB_API", "https://api.github.com/repos/bayramog/ludo")
    monkeypatch.chdir(root)
    monkeypatch.setattr(sys, "path", [str(root), *sys.path])
    monkeypatch.setattr(backend, "release_token", lambda: "must-not-be-used")
    monkeypatch.setenv("VERSION", VERSION)
    monkeypatch.delenv("RELEASE_REPOSITORY", raising=False)
    if repository:
        monkeypatch.setenv("RELEASE_REPOSITORY", repository)
    requested = []
    selected = []

    class Response:
        def __init__(self, url):
            self.url = url

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def raise_for_status(self):
            pass

        def json(self):
            return manifest if self.url.endswith("/manifest") else release

        def iter_content(self, chunk_size):
            yield (assets / self.url.rsplit("/", 1)[1]).read_bytes()

    def get(url, **kwargs):
        requested.append(url)
        return Response(url)

    def select(channel, suffix, selected_repository=None):
        assert backend.release_token() == ""
        assert selected_repository == (repository or "bayramog/ludo")
        selected.append(suffix)
        return release

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(backend, "select_release", select)
    monkeypatch.setattr("ludo_app.updates.validate_asset", lambda *args: None)
    source = (root / "scripts/verify-release.sh").read_text()
    code = source.split("<<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]
    exec(compile(code, "scripts/verify-release.sh", "exec"), {})
    expected = repository or "bayramog/ludo"
    assert requested[0] == f"https://api.github.com/repos/{expected}/releases/tags/v{VERSION}"
    assert set(selected) == set(contract.SUFFIXES)
    assert len(requested) == 7
