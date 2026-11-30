"""Both shells share the exporter and its owned, off-loop RPC worker."""
import asyncio
import threading
import xml.etree.ElementTree as ET

import pytest

from ludo_app import backend as mod
from ludo_app.host import HostProfile
from romm_sync_engine.frontend_metadata import ExportConflict


@pytest.fixture(params=['desktop', 'decky'])
async def backend(request, tmp_path):
    instance = mod.LudoBackend(host=HostProfile(
        '1.0.0', '-decky.zip' if request.param == 'decky' else '-x86_64.AppImage',
        tmp_path / 'updates', request.param))
    instance._detach_sync = lambda: (lambda: None)
    yield instance
    await instance._unload()


async def test_preview_apply_and_user_edit_through_shared_rpc(backend, tmp_path):
    target = str(tmp_path / 'gamelist.xml')
    games = [{'rom_id': 42, 'path': r'.\game.zip', 'fields': {'name': 'RomM'}}]
    preview = await backend.preview_frontend_metadata(target, 'instance', games, False)
    with pytest.raises(ExportConflict, match='Close the frontend'):
        await backend.apply_frontend_metadata(target, 'instance', games, preview['token'], False, False)
    first = await backend.apply_frontend_metadata(target, 'instance', games, preview['token'], True, False)
    assert first['changed'] and first['backup']
    tree = ET.parse(target)
    tree.find('game/name').text = 'User edit'
    tree.write(target, encoding='utf-8')
    with pytest.raises(ExportConflict, match='preview again'):
        await backend.apply_frontend_metadata(target, 'instance', games, preview['token'], True, False)
    updated = await backend.preview_frontend_metadata(target, 'instance', games, False)
    result = await backend.apply_frontend_metadata(target, 'instance', games, updated['token'], True, False)
    assert result['conflicts'][0]['reason'] == 'user-edited-field'
    assert ET.parse(target).findtext('game/name') == 'User edit'
    assert not result['changed']
    assert await backend.recover_frontend_metadata(target, True) == {'recovered': False}


async def test_metadata_io_does_not_block_shell_rpc_loop(backend, tmp_path, monkeypatch):
    entered, release = threading.Event(), threading.Event()
    worker_thread = []
    original = mod.MetadataExporter.preview
    def gated(exporter, *args):
        worker_thread.append(threading.get_ident())
        entered.set()
        assert release.wait(5), 'event loop did not release metadata worker'
        return original(exporter, *args)
    monkeypatch.setattr(mod.MetadataExporter, 'preview', gated)
    task = asyncio.create_task(backend.preview_frontend_metadata(
        str(tmp_path / 'gamelist.xml'), 'instance', []))
    try:
        assert await asyncio.to_thread(entered.wait, 3)
        assert await backend.get_plugin_version() == '1.0.0'
        assert worker_thread != [threading.get_ident()]
    finally:
        release.set()
        await task


async def test_export_errors_propagate_and_no_romm_transport_is_used(backend, tmp_path):
    class NoRomM:
        def __getattr__(self, name):
            raise AssertionError(f'Metadata export must not use RomM transport: {name}')
    backend._romm_client = NoRomM()
    with pytest.raises(ValueError, match='relative'):
        await backend.preview_frontend_metadata(
            str(tmp_path / 'gamelist.xml'), 'instance',
            [{'rom_id': 1, 'path': r'C:\outside.zip', 'fields': {'name': 'RomM'}}])
    with pytest.raises(ValueError, match='opaque'):
        await backend.preview_frontend_metadata(str(tmp_path / 'gamelist.xml'), 'not/a/source', [])
    result = await backend.preview_frontend_metadata(str(tmp_path / 'gamelist.xml'), 'instance', [])
    assert not result['changed']
    assert not (tmp_path / 'gamelist.xml').exists()
