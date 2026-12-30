"""The BIOS page offers what RomM changed, and nothing when it is the same."""
import asyncio
import hashlib
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

from ludo_app.backend import LudoBackend
from ludo_app.host import HostProfile
from romm_sync_engine import paths
from romm_sync_engine.bios_manager import BiosManager

DESKTOP = HostProfile("1.0.0", "-x86_64.AppImage", Path("/tmp/desk-rt"), "desktop")


@pytest.fixture
def b(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(paths, "machine_dir", lambda: tmp_path)
    root = tmp_path / "bios"
    root.mkdir()
    romm = {"font.pup": b"fonts!"}

    def platforms():
        return [{"slug": "psvita", "name": "PlayStation Vita", "id": 1, "firmware": [
            {"id": n, "file_name": n, "file_size_bytes": len(d),
             "md5_hash": hashlib.md5(d).hexdigest()} for n, d in romm.items()]}]

    def get(url, **_):
        if b.offline:
            raise OSError("offline")
        if url.endswith("/api/platforms"):
            b.gate.wait(5)
            return SimpleNamespace(status_code=200, json=b.answer or platforms)
        return SimpleNamespace(status_code=200,
                               iter_content=lambda chunk_size: [romm[url.rsplit("/", 1)[1]]])

    b = LudoBackend(host=DESKTOP)
    b.offline, b.romm, b.root, b.answer = False, romm, root, None
    b.gate = threading.Event()
    b.gate.set()
    b._romm_client = SimpleNamespace(authenticated=True, base_url="http://romm",
                                     session=SimpleNamespace(get=get))
    ra = b._retroarch = mock.MagicMock()
    ra.describe_core_resolution.return_value = {"resolved_core": ""}
    with mock.patch.object(BiosManager, "find_system_directory", lambda self: root):
        ra.bios_manager = BiosManager(ra, b._romm_client, lambda _m: None)
    monkeypatch.setattr("ludo_app.backend.time.sleep", lambda _s: None)
    return b


async def answer(call, *args):
    """Asked again while it runs, as the app does: a slow machine takes longer
    than the one call waits."""
    said = await call(*args)
    while said.get("running"):
        said = await call(*args, False)
    return said


async def check(b):
    return await answer(b.check_bios_sync, "psvita")


async def sync(b, changes=None):
    if changes is None:
        changes = (await check(b))["changes"]
    return await answer(b.sync_bios, "psvita", changes)


def row(b):
    return b._get_bios_inventory_blocking()["platforms"]


async def test_a_rename_is_offered_then_done(b):
    (b.root / "vita3k").mkdir()
    (b.root / "vita3k/PSP2UPDAT.PUP").write_bytes(b"fonts!")
    b._server_firmware_cache = {}       # from before the change on RomM
    said = await check(b)
    assert said == {"success": True, "checked": True, "changes": [
        {"kind": "renamed", "name": "font.pup", "old": "PSP2UPDAT.PUP", "size": 6}]}
    with mock.patch("ludo_app.backend._record_activity") as activity:
        assert await sync(b) == {"success": True, "done": 1, "failed": []}
    assert activity.call_args[0][1].key == "engine.activity.biosSynced"
    assert [p.name for p in (b.root / "vita3k").iterdir()] == ["font.pup"]
    assert (await check(b))["changes"] == []
    assert (row(b)[0]["missing_count"], row(b)[0]["changed_count"]) == (0, 0)


async def test_a_platform_romm_emptied_keeps_its_row_until_synced(b):
    assert (await sync(b))["done"] == 1
    b.romm.clear()
    assert [c["kind"] for c in (await check(b))["changes"]] == ["removed"]
    assert [(r["slug"], r["changed_count"]) for r in row(b)] == [("psvita", 1)]
    assert (await sync(b))["success"]
    assert (row(b), list((b.root / "vita3k").iterdir())) == ([], [])


async def test_romm_out_of_reach_offers_and_removes_nothing(b):
    await sync(b)
    b.offline = True
    assert await check(b) == {"success": True, "checked": False, "changes": []}
    assert await sync(b, [{"kind": "removed", "name": "font.pup", "old": ""}]) \
        == {"success": False, "done": 0, "failed": []}
    assert (b.root / "vita3k/font.pup").exists()


async def test_the_switch_has_its_own_installer(b):
    assert (await b.check_bios_sync("switch"))["changes"] == []
    assert not (await b.sync_bios("switch", []))["success"]


@pytest.mark.parametrize("page", [{"detail": "maintenance"}, None])
async def test_a_proxys_page_is_not_a_romm_without_firmware(b, page):
    await sync(b)
    b.answer = lambda: page
    assert await check(b) == {"success": True, "checked": False, "changes": []}


async def test_nothing_is_done_that_was_not_shown(b):
    await sync(b)
    b.romm.clear()
    assert (await sync(b, []))["done"] == 0
    assert (b.root / "vita3k/font.pup").exists()


async def test_a_slow_romm_holds_no_other_call(b):
    """Decky answers one call at a time."""
    b.gate.clear()
    assert (await b.check_bios_sync("psvita")).get("running")
    assert (await b.check_bios_sync("psvita", False)).get("running")
    # Opened with it: its answer is not the server's.
    b._server_firmware_cache = {}
    b._server_firmware()
    b.gate.set()
    for _ in range(50):
        said = await b.check_bios_sync("psvita", False)
        if not said.get("running"):
            break
        await asyncio.sleep(0.05)
    assert [c["kind"] for c in said["changes"]] == ["added"]
