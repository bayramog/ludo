"""Non-publishing release rehearsal: synthetic assets, no GitHub calls."""
import importlib.util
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


@pytest.fixture
def assets(tmp_path):
    for suffix in contract.SUFFIXES:
        path = tmp_path / f"Ludo-v{VERSION}{suffix}"
        if suffix.endswith(".zip"):
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("Ludo/package.json", json.dumps({"version": VERSION}))
                archive.writestr("Ludo/payload", b"x" * 1_000_001)
        else:
            header = bytearray(64)
            if suffix.endswith(".AppImage"):
                header[:6] = b"\x7fELF\x02\x01"
                header[8:11] = b"AI\x02"
                struct.pack_into("<H", header, 18, 62 if "x86_64" in suffix else 183)
            else:
                header[:2] = b"MZ"
                struct.pack_into("<I", header, 60, 64)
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


@pytest.mark.parametrize("mutation", ["small", "wrong-arch", "wrong-version", "extra", "bad-pe"])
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
        (assets / "Ludo-v0.0.0-windows-x64.zip").write_bytes(b"old")
    else:
        (assets / f"Ludo-v{VERSION}-windows-x64-setup.exe").write_bytes(b"x" * 1_000_001)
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
    for package in ("desktop", "decky_plugin"):
        (assets / package).mkdir()
        (assets / package / "package.json").write_text(json.dumps({"version": VERSION}))
    before = contract.verify_assets(assets, VERSION, COMMIT)
    monkeypatch.setattr("sys.argv", [
        "release_contract.py", "--root", str(assets), "--tag", f"v{VERSION}",
        "--assets", str(assets), "--commit", COMMIT])
    contract.main()
    manifest = json.loads((assets / "release-manifest.json").read_text())
    assert manifest == before
    sums = (assets / "SHA256SUMS").read_text().splitlines()
    assert {line.split("  ")[1] for line in sums} == {
        asset["name"] for asset in manifest["assets"]}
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
    monkeypatch.setattr(backend, "_iter_releases", lambda: iter(catalog))
    for suffix in contract.SUFFIXES:
        assert backend.select_release("beta", suffix) is current
    catalog.remove(current)
    for suffix in contract.SUFFIXES:
        assert backend.select_release("beta", suffix) is previous
    assert current["tag_name"] == f"v{VERSION}"
