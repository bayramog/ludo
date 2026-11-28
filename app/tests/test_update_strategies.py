"""Offline release fixtures; no GitHub or installed user data is contacted."""
import hashlib
import json
from pathlib import Path
import struct
import asyncio
import threading

import pytest
import requests
from romm_sync_engine.process_lock import ProcessLock

from ludo_app import backend as mod
from ludo_app.host import HostProfile, desktop_host, read_update_distribution
from ludo_app.updates import backup_state, sha256_file, validate_asset


def pe(machine=0x14C, magic=0x10B):
    # NSIS uses an x86 bootstrap even when its packaged payload is x64.
    header = bytearray(64)
    header[:2] = b"MZ"
    struct.pack_into("<I", header, 60, 64)
    return bytes(header) + b"PE\0\0" + struct.pack("<H", machine) + bytes(18) + struct.pack("<H", magic)


def release(version="1.1.0", suffix="-win-x64-setup.exe", body=None,
            repository="bayramog/ludo"):
    name = f"Ludo-v{version}{suffix}"
    return {"tag_name": f"v{version}", "prerelease": "-" in version, "assets": [{
        "name": name,
        "browser_download_url": f"https://github.com/{repository}/releases/download/v{version}/{name}",
        "url": f"https://api.github.com/repos/{repository}/releases/assets/12",
        "digest": "sha256:" + hashlib.sha256(body if body is not None else pe()).hexdigest(),
    }]}


@pytest.fixture
async def hosts(tmp_path):
    instances = []

    def make(strategy="windows-installer", version="1.0.0"):
        suffix = {"windows-installer": "-win-x64-setup.exe",
                  "manual": "-win-x64-portable.zip", "decky": "-decky.zip",
                  "appimage": "-x86_64.AppImage"}[strategy]
        instance = mod.LudoBackend(host=HostProfile(
            version, suffix, tmp_path / "updates", "test", update_strategy=strategy))
        instances.append(instance)
        return instance
    yield make
    for instance in instances:
        await instance._unload()


@pytest.fixture
def github(monkeypatch):
    state = {"releases": [release()], "body": pe(), "requests": []}
    monkeypatch.setattr(mod, "release_token", lambda: None)

    class Response:
        status_code = 200
        def raise_for_status(self):
            if state.get("error"):
                raise state["error"]
        def json(self):
            return state["releases"]
        def __enter__(self):
            self.raise_for_status()
            return self
        def __exit__(self, *args):
            return False
        def iter_content(self, chunk_size):
            yield state["body"]
            if state.get("truncated"):
                raise requests.exceptions.ChunkedEncodingError("fixture truncated")

    def get(url, **kwargs):
        state["requests"].append(url)
        assert url.startswith(("https://api.github.com/repos/bayramog/ludo/",
                               "https://github.com/bayramog/ludo/"))
        return Response()
    monkeypatch.setattr(requests, "get", get)
    return state


@pytest.mark.parametrize("system,machine,distribution,strategy,suffix", [
    ("Windows", "AMD64", "nsis", "windows-installer", "-win-x64-setup.exe"),
    ("Windows", "x86_64", "portable", "manual", "-win-x64-portable.zip"),
    ("Windows", "AMD64", None, "disabled", ""),
    ("Windows", "AMD64", "unknown", "disabled", ""),
    ("Windows", "ARM64", "nsis", "disabled", ""),
    ("Linux", "x86_64", None, "appimage", "-x86_64.AppImage"),
    ("Linux", "aarch64", None, "appimage", "-aarch64.AppImage"),
    ("Darwin", "arm64", None, "disabled", ""),
])
def test_distribution_and_architecture_select_strategy(tmp_path, system, machine,
                                                        distribution, strategy, suffix):
    host = desktop_host("v1.0.0", tmp_path, system, machine, distribution)
    assert (host.update_strategy, host.asset_suffix) == (strategy, suffix)
    assert host.release_repository == "bayramog/ludo"


@pytest.mark.parametrize("distribution", ["nsis", "portable"])
def test_distribution_marker_preserves_packaged_version_identity(tmp_path, distribution):
    marker = tmp_path / "\u00c7a\u011fr\u0131 path" / "update-distribution.json"
    assert read_update_distribution(marker, "1.0.0") is None
    marker.parent.mkdir()
    marker.write_text(json.dumps({"version": "1.0.0", "distribution": distribution}), encoding="utf-8")
    assert read_update_distribution(marker, "1.0.0") == distribution
    with pytest.raises(ValueError, match="metadata"):
        read_update_distribution(marker, "0.9.0")


@pytest.mark.parametrize("value", ['{"version":"1.0.0","distribution":"unknown"}',
                                  '[]', '{broken'])
def test_invalid_distribution_marker_fails_explicitly(tmp_path, value):
    marker = tmp_path / "update-distribution.json"
    marker.write_text(value, encoding="utf-8")
    with pytest.raises(ValueError):
        read_update_distribution(marker, "1.0.0")


async def test_fork_offer_carries_version_strategy_and_provenance(hosts, github):
    result = await hosts().check_for_update("stable")
    assert result["success"] and result["available"]
    assert (result["current"], result["latest"], result["strategy"], result["repository"]) == (
        "1.0.0", "1.1.0", "windows-installer", "bayramog/ludo")
    assert result["digest"].startswith("sha256:")
    assert result["release_page"] == "https://github.com/bayramog/ludo/releases/tag/v1.1.0"


@pytest.mark.parametrize("mutation", ["upstream-public", "upstream-api", "query", "wrong-version", "no-digest"])
async def test_invalid_provenance_never_becomes_downloadable(hosts, github, mutation):
    artifact = github["releases"][0]["assets"][0]
    if mutation == "upstream-public":
        artifact["browser_download_url"] = artifact["browser_download_url"].replace("bayramog", "rommapp")
    elif mutation == "upstream-api":
        artifact["url"] = artifact["url"].replace("bayramog", "rommapp")
    elif mutation == "query":
        artifact["browser_download_url"] += "?redirect=upstream"
    elif mutation == "wrong-version":
        artifact["name"] = "Ludo-v9.0.0-win-x64-setup.exe"
        artifact["browser_download_url"] = "https://github.com/bayramog/ludo/releases/download/v1.1.0/" + artifact["name"]
    else:
        artifact.pop("digest")
    instance = hosts()
    result = await instance.check_for_update("beta")
    assert not result["success"] and not result["available"]
    assert instance._update_offers == {}


async def test_caller_cannot_override_platform_or_download_arbitrary_url(hosts, github):
    instance = hosts()
    result = await instance.check_for_update("stable", "-x86_64.AppImage")
    assert not result["success"] and not github["requests"]
    for url in ("https://github.com/rommapp/ludo/releases/download/v1.1.0/file.exe",
                "https://github.com/bayramog/ludo/releases/download/v1.1.0/file.AppImage"):
        assert not (await instance.download_update(url, "file.exe"))["success"]
    assert not github["requests"]


async def test_other_platform_only_release_is_not_offered(hosts, github):
    github["releases"] = [release(suffix="-x86_64.AppImage"),
                          release(suffix="-windows-arm64-setup.exe")]
    result = await hosts().check_for_update("stable")
    assert result["success"] and not result["available"]


@pytest.mark.parametrize("channel,current,latest,available", [
    ("stable", "1.0.0", "1.1.0", True),
    ("beta", "1.1.0-beta.9", "1.1.0", True),
    ("beta", "1.0.0-beta.9", "1.1.0", True),
    ("stable", "1.1.0", "1.1.0", False),
    ("stable", "1.2.0", "1.1.0", False),
])
async def test_version_transitions_are_monotonic(hosts, github, channel, current, latest, available):
    github["releases"] = [release("1.0.0"), release("1.1.0-beta.9"),
                          release("1.1.0-beta.10"), release("1.1.0")]
    result = await hosts(version=current).check_for_update(channel)
    assert result["success"] and result["latest"] == latest
    assert result["available"] is available


async def test_beta_numeric_order_and_invalid_version(hosts, github):
    github["releases"] = [release("1.1.0-beta.9"), release("1.1.0-beta.10"),
                          release("not-a-version")]
    result = await hosts().check_for_update("beta")
    assert result["latest"] == "1.1.0-beta.10"


async def test_offline_check_invalidates_stale_download_offer(hosts, github):
    instance = hosts()
    offer = await instance.check_for_update("beta")
    github["error"] = requests.ConnectionError("fixture offline")
    result = await instance.check_for_update("beta")
    assert not result["success"] and result["repository"] == "bayramog/ludo"
    assert not instance._update_offers
    count = len(github["requests"])
    assert not (await instance.download_update(offer["url"], offer["asset_name"]))["success"]
    assert len(github["requests"]) == count


async def test_draft_and_missing_platform_do_not_outrank_complete_release(hosts, github):
    draft = {**release("9.0.0"), "draft": True}
    github["releases"] = [draft, release("8.0.0", suffix="-aarch64.AppImage"), release("1.1.0")]
    assert (await hosts().check_for_update("beta"))["latest"] == "1.1.0"


@pytest.mark.parametrize("failure", ["offline", "http", "hash", "html", "arm", "truncated", "sharing"])
async def test_failed_download_preserves_previous_artifact_and_user_data(
        hosts, github, tmp_path, monkeypatch, failure):
    instance = hosts()
    if failure == "html":
        github["body"] = b"<html>not an installer</html>"
    elif failure == "arm":
        github["body"] = pe(0xAA64, 0x20B)
    if failure in {"html", "arm"}:
        github["releases"] = [release(body=github["body"])]
    offer = await instance.check_for_update("stable")
    dest = instance._host.download_dir / offer["asset_name"]
    dest.parent.mkdir()
    dest.write_bytes(b"previous artifact")
    settings = tmp_path / "settings.ini"
    settings.write_bytes(b"user-selected-rom-and-save-paths")
    if failure == "offline":
        github["error"] = requests.ConnectionError("offline")
    elif failure == "http":
        github["error"] = requests.HTTPError("503")
    elif failure == "hash":
        github["body"] += b"changed"
    elif failure == "truncated":
        github["truncated"] = True
    elif failure == "sharing":
        def locked_destination(*args):
            raise PermissionError("fixture sharing violation")
        monkeypatch.setattr(mod.os, "replace", locked_destination)
    result = await instance.download_update(offer["url"], offer["asset_name"])
    assert not result["success"]
    assert dest.read_bytes() == b"previous artifact"
    assert settings.read_bytes() == b"user-selected-rom-and-save-paths"
    assert list(dest.parent.iterdir()) == [dest]
    assert instance._verified_updates == {}


async def test_installer_handoff_backs_up_state_without_claiming_installed_version(
        hosts, github, tmp_path, monkeypatch):
    instance = hosts()
    state = tmp_path / "machine"
    (state / "profiles" / "person").mkdir(parents=True)
    settings = state / "profiles" / "person" / "settings.ini"
    settings.write_text("roms=D:\\Games\nsaves=E:\\Saves", encoding="utf-8")
    monkeypatch.setattr(mod._paths, "machine_dir", lambda: state)
    monkeypatch.setattr("platform.system", lambda: "Windows")
    calls = []
    instance._detach_sync = lambda: (lambda: calls.append("stop"))
    monkeypatch.setattr(mod.subprocess, "Popen", lambda args, **kw: calls.append((args, kw)))
    offer = await instance.check_for_update("stable")
    download = await instance.download_update(offer["url"], offer["asset_name"])
    result = await instance.apply_update(download["path"])
    assert result["success"] and result["installer_started"]
    assert "restart_required" not in result
    assert await instance.get_plugin_version() == "1.0.0"
    snapshot = Path(result["backup_path"])
    assert (snapshot / "state" / "profiles" / "person" / "settings.ini").read_bytes() == settings.read_bytes()
    provenance = json.loads((snapshot / "provenance.json").read_text())
    assert (provenance["current"], provenance["target"], provenance["repository"]) == (
        "1.0.0", "1.1.0", "bayramog/ludo")
    assert provenance["sha256"] == download["sha256"]
    assert calls == ["stop", ([download["path"]], {"shell": False, "creationflags": 0x01000000})]
    assert not (await instance.apply_update(download["path"]))["success"]
    assert calls == ["stop", ([download["path"]], {"shell": False, "creationflags": 0x01000000})]
    pending = await instance.check_for_update("beta")
    assert pending["installer_started"] and not pending["available"]
    assert pending["current"] == "1.0.0" and pending["latest"] == "1.1.0"
    assert not (await instance.download_update(offer["url"], offer["asset_name"]))["success"]
    assert settings.read_text() == "roms=D:\\Games\nsaves=E:\\Saves"


@pytest.mark.parametrize("failure", ["tamper", "backup", "spawn", "backup-tamper"])
async def test_installer_failure_never_changes_data_or_version(hosts, github, tmp_path, monkeypatch, failure):
    instance = hosts()
    state = tmp_path / "machine"
    state.mkdir()
    settings = state / "settings.ini"
    settings.write_bytes(b"original")
    monkeypatch.setattr(mod._paths, "machine_dir", lambda: state)
    monkeypatch.setattr("platform.system", lambda: "Windows")
    instance._detach_sync = lambda: (lambda: None)
    calls = []

    def spawn(*args, **kwargs):
        if failure == "spawn":
            raise OSError("installer failed to start")
        calls.append(args)
    monkeypatch.setattr(mod.subprocess, "Popen", spawn)
    offer = await instance.check_for_update("stable")
    download = await instance.download_update(offer["url"], offer["asset_name"])
    if failure == "tamper":
        Path(download["path"]).write_bytes(pe() + b"tampered")
    elif failure == "backup":
        def failed_backup(*args):
            raise OSError("disk full")
        monkeypatch.setattr(mod, "backup_state", failed_backup)
    elif failure == "backup-tamper":
        def tamper_during_backup(*args):
            snapshot = backup_state(*args)
            Path(download["path"]).write_bytes(pe() + b"tampered")
            return snapshot
        monkeypatch.setattr(mod, "backup_state", tamper_during_backup)
    result = await instance.apply_update(download["path"])
    assert not result["success"] and not calls
    assert settings.read_bytes() == b"original"
    assert await instance.get_plugin_version() == "1.0.0"


async def test_manual_portable_never_downloads_or_applies(hosts, github):
    github["releases"] = [release(suffix="-win-x64-portable.zip")]
    instance = hosts("manual")
    offer = await instance.check_for_update("stable")
    assert offer["success"] and offer["available"] and offer["strategy"] == "manual"
    count = len(github["requests"])
    assert not (await instance.download_update(offer["url"], offer["asset_name"]))["success"]
    assert not (await instance.apply_update("anything.exe"))["success"]
    assert not (await instance.apply_appimage_update("anything.AppImage"))["success"]
    assert len(github["requests"]) == count


def test_backup_failed_write_recovery_and_manual_rollback(tmp_path, monkeypatch):
    state = tmp_path / "machine"
    (state / "updates" / "backups").mkdir(parents=True)
    (state / "settings.ini").write_bytes(b"original paths")
    (state / "updates" / "artifact.exe").write_bytes(b"do not copy")
    (state / "autosync.lock").write_bytes(b"transient lock")
    (state / "user.lock").write_bytes(b"user data")
    (state / "user.sock").write_bytes(b"ordinary file")
    (state / "profiles" / "updates").mkdir(parents=True)
    (state / "profiles" / "updates" / "settings.ini").write_bytes(b"profile named updates")
    backups = state / "updates" / "backups"
    original = mod.shutil.copytree

    def broken_copy(source, dest, **kwargs):
        Path(dest).mkdir()
        (Path(dest) / "partial").write_bytes(b"partial")
        raise OSError("fixture disk full")
    monkeypatch.setattr(mod.shutil, "copytree", broken_copy)
    with pytest.raises(OSError, match="disk full"):
        backup_state(state, backups, {"current": "1.0.0"})
    assert list(backups.iterdir()) == []
    assert (state / "settings.ini").read_bytes() == b"original paths"
    monkeypatch.setattr(mod.shutil, "copytree", original)
    snapshot = backup_state(state, backups, {"current": "1.0.0"})
    assert not (snapshot / "state" / "updates").exists()
    assert not (snapshot / "state" / "autosync.lock").exists()
    assert (snapshot / "state" / "user.lock").read_bytes() == b"user data"
    assert (snapshot / "state" / "user.sock").read_bytes() == b"ordinary file"
    assert (snapshot / "state" / "profiles" / "updates" / "settings.ini").read_bytes() == b"profile named updates"
    (state / "settings.ini").write_bytes(b"newer settings")
    mod.shutil.copy2(snapshot / "state" / "settings.ini", state / "settings.ini")
    assert (state / "settings.ini").read_bytes() == b"original paths"


async def test_appimage_swap_retains_previous_version_and_failure_leaves_target(
        hosts, tmp_path, monkeypatch):
    instance = hosts("appimage")
    elf = b"\x7fELF" + bytes([2, 1, 1]) + bytes(9) + struct.pack("<HH", 2, 0x3E)
    src, target = tmp_path / "new.AppImage", tmp_path / "Ludo.AppImage"
    src.write_bytes(elf + b"new-version")
    target.write_bytes(elf + b"old-version")
    monkeypatch.setenv("APPIMAGE", str(target))
    monkeypatch.setattr("platform.machine", lambda: "x86_64")
    instance._verified_updates[str(src)] = {"sha256": sha256_file(src)}
    backup = target.with_name(target.name + ".previous")
    backup.write_bytes(b"older complete backup")
    original_copy = mod.shutil.copy2
    def fail_backup(source, destination):
        if source == target:
            Path(destination).write_bytes(b"partial backup")
            raise OSError("fixture failed backup")
        return original_copy(source, destination)
    monkeypatch.setattr(mod.shutil, "copy2", fail_backup)
    assert not (await instance.apply_update(str(src)))["success"]
    assert backup.read_bytes() == b"older complete backup"
    assert target.read_bytes().endswith(b"old-version")
    assert not list(tmp_path.glob(".ludo-update-*"))
    monkeypatch.setattr(mod.shutil, "copy2", original_copy)
    original = mod.os.replace
    def fail_replace(*args):
        raise OSError("fixture failed swap")
    monkeypatch.setattr(mod.os, "replace", fail_replace)
    assert not (await instance.apply_update(str(src)))["success"]
    assert target.read_bytes().endswith(b"old-version")
    assert src.exists()
    assert not list(tmp_path.glob(".ludo-update-*"))
    monkeypatch.setattr(mod.os, "replace", original)
    result = await instance.apply_update(str(src))
    assert result["success"] and result["restart_required"]
    assert Path(result["backup_path"]).read_bytes().endswith(b"old-version")
    assert target.read_bytes().endswith(b"new-version")
    assert await instance.get_plugin_version() == "1.0.0"
    pending = await instance.check_for_update("stable")
    assert pending["restart_required"] and not pending["available"]
    assert not (await instance.apply_appimage_update(str(src)))["success"]


async def test_concurrent_installer_requests_stop_sync_and_spawn_only_once(
        hosts, github, tmp_path, monkeypatch):
    instance = hosts()
    state = tmp_path / "machine"
    state.mkdir()
    monkeypatch.setattr(mod._paths, "machine_dir", lambda: state)
    monkeypatch.setattr("platform.system", lambda: "Windows")
    stops, launches = [], []
    instance._detach_sync = lambda: (lambda: stops.append("stopped"))
    monkeypatch.setattr(mod.subprocess, "Popen", lambda *args, **kw: launches.append(args))
    offer = await instance.check_for_update("stable")
    download = await instance.download_update(offer["url"], offer["asset_name"])
    results = await asyncio.gather(*(instance.apply_update(download["path"]) for _ in range(3)))
    assert sum(result["success"] for result in results) == 1
    assert stops == ["stopped"] and len(launches) == 1


async def test_superseded_check_cannot_restore_offer_after_offline_check(hosts, github, monkeypatch):
    instance = hosts()
    entered, resume = threading.Event(), threading.Event()
    def delayed_select(*args):
        entered.set()
        assert resume.wait(5)
        return release()
    monkeypatch.setattr(instance, "_select_release", delayed_select)
    first = asyncio.create_task(instance.check_for_update("stable"))
    try:
        assert await asyncio.to_thread(entered.wait, 5)
        def offline(*args):
            raise requests.ConnectionError("offline")
        monkeypatch.setattr(instance, "_select_release", offline)
        assert not (await instance.check_for_update("stable"))["success"]
    finally:
        resume.set()
    assert not (await first)["success"]
    artifact = release()["assets"][0]
    assert not (await instance.download_update(artifact["browser_download_url"], artifact["name"]))["success"]


async def test_changed_appimage_during_staging_never_replaces_working_install(
        hosts, tmp_path, monkeypatch):
    instance = hosts("appimage")
    elf = b"\x7fELF" + bytes([2, 1, 1]) + bytes(9) + struct.pack("<HH", 2, 0x3E)
    source, target = tmp_path / "new.AppImage", tmp_path / "Ludo.AppImage"
    source.write_bytes(elf + b"verified")
    target.write_bytes(elf + b"working")
    monkeypatch.setenv("APPIMAGE", str(target))
    monkeypatch.setattr("platform.machine", lambda: "x86_64")
    instance._verified_updates[str(source)] = {"sha256": sha256_file(source)}
    copy = mod.shutil.copy2
    def replace_source(src, dst):
        if src == source:
            source.write_bytes(elf + b"unverified replacement")
        return copy(src, dst)
    monkeypatch.setattr(mod.shutil, "copy2", replace_source)
    result = await instance.apply_update(str(source))
    assert not result["success"] and "changed" in result["message"]
    assert target.read_bytes() == elf + b"working"
    assert not target.with_name(target.name + ".previous").exists()
    assert not list(tmp_path.glob(".ludo-update-*"))


def test_backup_rejects_recursive_destination_without_partial_state(tmp_path):
    state = tmp_path / "machine"
    state.mkdir()
    with pytest.raises(ValueError, match="destination"):
        backup_state(state, state / "backups", {})
    assert list(state.iterdir()) == []


@pytest.mark.parametrize("name", ["CON.exe", "nul.zip", "COM1.zip", "lpt9.backup",
                                  "AUX.foo-windows-x64-setup.exe", "file. ", "file:stream"])
def test_reserved_windows_asset_names_are_rejected(name):
    artifact = release()["assets"][0]
    artifact["name"] = name
    with pytest.raises(ValueError, match="asset name"):
        validate_asset(release(), artifact, "bayramog/ludo", mod.GITHUB_API)


@pytest.mark.parametrize("tag", ["v01.1.0", "v1.1.0-beta..1", "v1.1.0-01",
                               "v1.1.0+", "v1.1.0-beta.1", "v1\u0662.1.0"])
async def test_stable_channel_rejects_invalid_or_mislabelled_prereleases(hosts, github, tag):
    invalid = release(tag.removeprefix("v"))
    invalid["prerelease"] = False
    github["releases"] = [invalid, release("1.0.1")]
    result = await hosts().check_for_update("stable")
    assert result["success"] and result["latest"] == "1.0.1"
    assert result["history"] == [{"version": "1.0.1", "notes": ""}]


@pytest.mark.parametrize("profile", ["default", "other"])
@pytest.mark.parametrize("name", ["autosync.lock", "installs.lock"])
async def test_active_state_writer_blocks_installer_and_releases_other_locks(
        hosts, github, tmp_path, monkeypatch, profile, name):
    instance = hosts()
    state = tmp_path / "machine"
    root = state if profile == "default" else state / "profiles" / profile
    root.mkdir(parents=True)
    settings = root / "settings.ini"
    settings.write_bytes(b"roms=\\\\server\\share\\Games\r\nsaves=D:\\Saves\r\n")
    monkeypatch.setattr(mod._paths, "machine_dir", lambda: state)
    monkeypatch.setattr("platform.system", lambda: "Windows")
    instance._detach_sync = lambda: (lambda: None)
    launches = []
    monkeypatch.setattr(mod.subprocess, "Popen", lambda *args, **kw: launches.append(args))
    offer = await instance.check_for_update("stable")
    download = await instance.download_update(offer["url"], offer["asset_name"])
    writer = ProcessLock(root / name)
    assert writer.acquire()
    try:
        result = await instance.apply_update(download["path"])
        assert not result["success"] and "still active" in result["message"]
        assert not launches and not (instance._host.download_dir / "backups").exists()
        released = ProcessLock(state / "autosync.lock")
        if profile != "default" or name != "autosync.lock":
            assert released.acquire()
            released.release()
    finally:
        writer.release()
    result = await instance.apply_update(download["path"])
    assert result["success"] and len(launches) == 1
    saved = Path(result["backup_path"]) / "state" / settings.relative_to(state)
    assert saved.read_bytes() == settings.read_bytes()
