import base64
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock
import xml.etree.ElementTree as ET

from PIL import Image
import pytest

from romm_sync_engine import retrobat_export


@pytest.fixture
def backend(tmp_path, monkeypatch):
    from ludo_app.backend import LudoBackend
    from ludo_app.host import HostProfile
    backend = LudoBackend(host=HostProfile("test", "-x86_64.AppImage", tmp_path, "desktop"))
    root = tmp_path / "RetroBat custom ROMs"
    root.mkdir()
    folder = root / "Multi-disc"
    folder.mkdir()
    (folder / "Game.m3u").write_text("Disc 1.cue\nDisc 2.cue\n", encoding="utf-8")
    (folder / "Disc 1.cue").write_text("disc 1", encoding="utf-8")
    (folder / "Disc 2.cue").write_text("disc 2", encoding="utf-8")
    backend._available_games = [
        {"rom_id": 18, "is_downloaded": True, "local_path": str(folder)}]
    response = Mock()
    response.json.return_value = {
        "id": 18, "name": "RomM title", "summary": "RomM description"}
    session = SimpleNamespace(get=Mock(return_value=response))
    backend._romm_client = SimpleNamespace(
        authenticated=True, base_url="https://romm.test", session=session)
    image = BytesIO()
    Image.new("RGB", (2, 2)).save(image, "PNG")
    monkeypatch.setattr(backend, "_get_game_cover_blocking", lambda *a, **kw: {
        "success": True,
        "data_uri": "data:image/png;base64," + base64.b64encode(image.getvalue()).decode()})
    monkeypatch.setattr(retrobat_export, "frontend_running", lambda: False)
    return backend, root, [{"rom_id": 18, "entrypoint": "Game.m3u"}]


async def test_shared_rpc_fetches_romm_metadata_and_exports_one_playlist(backend):
    backend, root, selections = backend
    preview = await backend.preview_retrobat_export(str(root), selections)
    assert preview["success"] and preview["changes"]
    assert not (root / "gamelist.xml").exists()
    result = await backend.export_retrobat_games(str(root), selections, preview["token"])
    assert result["success"] and result["changed"]
    [game] = ET.fromstring((root / "gamelist.xml").read_bytes()).findall("game")
    assert game.findtext("name") == "RomM title"
    assert game.findtext("path") == "./Multi-disc/Game.m3u"
    assert (root / game.findtext("image")).is_file()
    backend._romm_client.authenticated = False
    assert (await backend.recover_retrobat_export(str(root), result["backup"]))["success"]
    assert not (root / "gamelist.xml").exists()
    backend._romm_client.session.get.assert_called_with(
        "https://romm.test/api/roms/18", timeout=15)


@pytest.mark.parametrize("selection", [
    {"rom_id": 18}, {"rom_id": 18, "entrypoint": "../escape.cue"},
    {"rom_id": 18, "entrypoint": "/absolute.cue"}, {"rom_id": 999},
    None, 18, "not a selection",
])
async def test_invalid_or_uninstalled_entrypoints_are_reported(backend, selection):
    backend, root, _ = backend
    result = await backend.preview_retrobat_export(str(root), [selection])
    assert not result["success"] and result["message"]
    assert not (root / "gamelist.xml").exists()


@pytest.mark.parametrize("selections", [None, 18, "not a list", {"rom_id": 18}])
async def test_malformed_selection_lists_are_reported(backend, selections):
    backend, root, _ = backend
    result = await backend.preview_retrobat_export(str(root), selections)
    assert not result["success"] and result["message"]
    assert not (root / ".ludo-retrobat").exists()


async def test_out_of_range_release_date_is_reported(backend):
    backend, root, selections = backend
    metadata = backend._romm_client.session.get.return_value.json.return_value
    metadata["first_release_date"] = 10 ** 100
    result = await backend.preview_retrobat_export(str(root), selections)
    assert not result["success"] and result["message"]
    assert not (root / ".ludo-retrobat").exists()


async def test_connection_change_during_metadata_fetch_cannot_mix_sources(backend):
    backend, root, selections = backend
    client = backend._romm_client
    response = client.session.get.return_value
    def switch(*args, **kwargs):
        backend._romm_client = SimpleNamespace(
            authenticated=True, base_url="https://other-romm.test", session=client.session)
        return response
    client.session.get.side_effect = switch
    result = await backend.preview_retrobat_export(str(root), selections)
    assert not result["success"] and "connection changed" in result["message"]
    assert not (root / ".ludo-retrobat").exists()


async def test_oversized_cover_is_reported_without_writing(backend, monkeypatch):
    backend, root, selections = backend
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1)
    result = await backend.preview_retrobat_export(str(root), selections)
    assert not result["success"] and "safe image size" in result["message"]
    assert not (root / ".ludo-retrobat").exists()


async def test_partial_cover_download_never_writes(backend, monkeypatch):
    backend, root, selections = backend
    monkeypatch.setattr(backend, "_get_game_cover_blocking",
                        lambda *a, **kw: {"success": False})
    result = await backend.preview_retrobat_export(str(root), selections)
    assert not result["success"] and "Cover download failed" in result["message"]
    assert not (root / ".ludo-retrobat").exists()


async def test_changed_preview_and_frontend_open_return_explicit_errors(backend, monkeypatch):
    backend, root, selections = backend
    preview = await backend.preview_retrobat_export(str(root), selections)
    monkeypatch.setattr(retrobat_export, "frontend_running", lambda: True)
    result = await backend.export_retrobat_games(str(root), selections, preview["token"])
    assert not result["success"] and "Close RetroBat" in result["message"]
    monkeypatch.setattr(retrobat_export, "frontend_running", lambda: False)
    backend._romm_client.session.get.return_value.json.return_value["name"] = "Changed title"
    result = await backend.export_retrobat_games(str(root), selections, preview["token"])
    assert not result["success"] and "preview again" in result["message"]


async def test_no_connection_and_missing_preview_are_not_success(backend):
    backend, root, selections = backend
    assert not (await backend.export_retrobat_games(str(root), selections, ""))["success"]
    backend._romm_client.authenticated = False
    assert not (await backend.preview_retrobat_export(str(root), selections))["success"]
