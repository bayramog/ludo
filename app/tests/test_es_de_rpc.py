"""Shared ES-DE RPC seam; no frontend or Windows device is implied."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from ludo_app.backend import LudoBackend


@pytest.fixture
def backend(tmp_path):
    binary = tmp_path / 'binary'
    binary.mkdir()
    executable = binary / 'ES-DE.exe'
    executable.write_bytes(b'not a real executable')
    for platform in ('linux', 'windows'):
        systems = binary / 'resources' / 'systems' / platform / 'es_systems.xml'
        systems.parent.mkdir(parents=True)
        fixture = Path(__file__).resolve().parents[2] / 'engine/tests/fixtures/es-de/es_systems.xml'
        systems.write_bytes(fixture.read_bytes())
    game = tmp_path / 'ROMs' / 'snes' / 'Game.sfc'
    game.parent.mkdir(parents=True)
    game.write_bytes(b'completed ROM')
    backend = LudoBackend.__new__(LudoBackend)
    backend._settings = SimpleNamespace(get=lambda section, key, default='': {
        ('ES-DE', 'executable'): str(executable),
        ('ES-DE', 'home'): str(tmp_path),
    }.get((section, key), default))
    with patch('psutil.process_iter', return_value=[]), patch.dict(
            'os.environ', {'ESDE_APPDATA_DIR': ''}):
        yield backend, [{'id': 42, 'path': str(game), 'metadata': {'name': 'Game'}}]


async def test_shared_preview_commit_and_explicit_rollback(backend):
    backend, games = backend
    status = await backend.inspect_es_de()
    assert status['success'] and status['systems'] == ['snes']
    assert status['evidence'] == 'automated-only'
    preview = await backend.export_es_de('snes', 'fixture-server', games)
    assert preview['success'] and preview['preview'] and preview['changed']
    assert not Path(preview['gamelist']).exists()
    refused = await backend.export_es_de('snes', 'fixture-server', games, preview['token'])
    assert not refused['success'] and 'Close ES-DE' in refused['message']
    result = await backend.export_es_de('snes', 'fixture-server', games, preview['token'], True)
    assert result['success'] and result['written'] and not result['preview']
    again = await backend.export_es_de('snes', 'fixture-server', games)
    assert not again['changed']
    result = await backend.rollback_es_de('snes', True)
    assert result['success'] and not Path(preview['gamelist']).exists()


async def test_errors_are_reported_without_writing(backend):
    backend, games = backend
    result = await backend.export_es_de('../escape', 'fixture-server', games)
    assert not result['success']
    preview = await backend.export_es_de('snes', 'fixture-server', games)
    games[0]['metadata']['name'] = 'changed after preview'
    result = await backend.export_es_de('snes', 'fixture-server', games, preview['token'], True)
    assert not result['success'] and 'preview changed' in result['message']
    assert not Path(preview['gamelist']).exists()


async def test_unconfigured_and_disconnected_are_distinct(backend):
    backend, games = backend
    backend._settings = SimpleNamespace(get=lambda *args: '')
    assert await backend.inspect_es_de() == {'success': True, 'configured': False}
    assert not (await backend.export_es_de('snes', 'fixture-server', games))['success']
    backend._settings = SimpleNamespace(get=lambda *args: '/missing/es-de.exe')
    assert not (await backend.inspect_es_de())['success']


async def test_malformed_ownership_and_recovery_data_return_explicit_errors(backend):
    backend, games = backend
    preview = await backend.export_es_de('snes', 'fixture-server', games)
    written = await backend.export_es_de('snes', 'fixture-server', games, preview['token'], True)
    assert written['success']
    target = Path(written['gamelist'])
    original = target.read_bytes()
    target.with_name('.ludo-esde.json').write_text(json.dumps([]))
    result = await backend.export_es_de('snes', 'fixture-server', games)
    assert not result['success'] and 'ledger' in result['message']
    target.with_name('.ludo-esde-pending.json').write_text(
        json.dumps({'version': 1, 'before': [], 'after': []}))
    result = await backend.rollback_es_de('snes', True)
    assert not result['success'] and 'snapshot' in result['message']
    assert target.read_bytes() == original
