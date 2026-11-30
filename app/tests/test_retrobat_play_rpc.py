"""Play goes through emulatorLauncher when a RetroBat root is discovered."""
from dataclasses import replace
from pathlib import Path
from unittest import mock

import pytest

from ludo_app.backend import LudoBackend
from ludo_app.host import HostProfile
from romm_sync_engine import paths
from romm_sync_engine.sync_core import SettingsManager
from romm_sync_engine import retrobat as R
from romm_sync_engine import retrobat_play as play

SYSTEMS = """<?xml version="1.0"?>
<systemList>
  <system>
    <name>gb</name>
    <path>~\\..\\roms\\gb</path>
    <hardware>portable</hardware>
    <emulators>
      <emulator name="libretro"><cores><core>gambatte</core><core>sameboy</core></cores></emulator>
    </emulators>
  </system>
  <system>
    <name>snes</name>
    <path>~\\..\\roms\\snes</path>
    <hardware>console</hardware>
    <emulators>
      <emulator name="libretro"><cores><core>snes9x</core><core>bsnes</core></cores></emulator>
      <emulator name="snes9x"><cores></cores></emulator>
    </emulators>
  </system>
  <system>
    <name>switch</name>
    <path>~\\..\\roms\\switch</path>
    <hardware>console</hardware>
    <emulators>
      <emulator name="libretro"><cores><core>yuzu</core></cores></emulator>
      <emulator name="eden"><cores></cores></emulator>
    </emulators>
  </system>
  <system>
    <name>gamecube</name>
    <path>~\\..\\roms\\gamecube</path>
    <hardware>console</hardware>
    <emulators>
      <emulator name="dolphin"><cores></cores></emulator>
    </emulators>
  </system>
</systemList>
"""


def _complete_tree(tmp_path):
    root = tmp_path / 'RetroBat'
    home = root / 'emulationstation'
    settings = home / '.emulationstation'
    settings.mkdir(parents=True)
    (home / 'emulatorLauncher.cfg').write_text(
        'home=.\\.emulationstation\nbios=.\\..\\bios\nsaves=.\\..\\saves\n'
        'screenshots=.\\..\\screenshots\n', encoding='utf-8')
    (home / 'emulatorLauncher.exe').write_bytes(b'MZ')
    (settings / 'es_systems.cfg').write_text(SYSTEMS, encoding='utf-8')
    (settings / 'es_settings.cfg').write_text(
        '<?xml version="1.0"?><config>\n'
        '<string name="switch.emulator" value="eden"/>\n'
        '</config>\n', encoding='utf-8')
    for name in ('roms', 'saves', 'bios', 'screenshots', 'emulators', 'system'):
        (root / name).mkdir()
    (root / 'system' / 'version.info').write_text('8.4.0', encoding='utf-8')
    for emu in ('retroarch', 'eden', 'snes9x'):
        folder = root / 'emulators' / emu
        folder.mkdir()
        (folder / f'{emu}.exe').write_bytes(b'MZ')
    for system in ('gb', 'snes', 'switch', 'gamecube'):
        (root / 'roms' / system).mkdir()
        (root / 'saves' / system).mkdir()
    snes = root / 'roms' / 'snes' / 'Game.sfc'
    snes.write_bytes(b'ROM')
    return root, snes


@pytest.fixture
def backend(monkeypatch, tmp_path):
    for key in ('HOME', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA'):
        monkeypatch.setenv(key, str(tmp_path / 'home'))
    monkeypatch.delenv('LUDO_RETROBAT_ROOT', raising=False)
    monkeypatch.setattr(paths, '_profile', 'default')
    monkeypatch.setattr(paths, '_installation', None)
    root, rom = _complete_tree(tmp_path)
    settings = SettingsManager()
    settings.set('Download', 'rom_directory', str(root / 'roms'))
    settings.set('Download', 'save_directory', str(root / 'saves'))
    b = LudoBackend(host=HostProfile('test', '-test', tmp_path / 'runtime'))
    b._settings = settings
    b._bind_retrobat()
    b._available_games = [{
        'rom_id': 16, 'name': 'Game', 'platform_slug': 'snes',
        'is_downloaded': True, 'local_path': str(rom),
    }]
    b._retroarch = mock.Mock()
    b._retroarch.emulator_status.return_value = {'installed': False, 'kind': 'none'}
    b._retroarch.refresh_installation.return_value = {'installed': False, 'kind': 'none'}
    b._pre_launch_sync = mock.AsyncMock()
    yield b, root, rom
    b._rpc_executor.shutdown(wait=True)


@pytest.mark.asyncio
async def test_play_without_env_or_context_uses_emulator_launcher(backend, monkeypatch):
    b, root, rom = backend
    assert b._retrobat_installation is not None
    assert Path(b._retrobat_installation.root) == Path(
        R.inspect_installation(root).root)

    launched = {}
    def fake_launch(context, before_spawn=None):
        if before_spawn:
            before_spawn()
        launched['context'] = context
        return {'success': True, 'launch_id': 'x', 'state': 'running',
                'emulator': context.emulator, 'core': context.core,
                'system': context.system}
    b._retrobat_launcher.launch = fake_launch
    result = await b.launch_game(16)
    assert result['success']
    assert launched['context'].system == 'snes'
    assert launched['context'].emulator == 'libretro'
    assert launched['context'].core == 'snes9x'
    b._retroarch.launch_game.assert_not_called()
    b._pre_launch_sync.assert_not_called()


@pytest.mark.asyncio
async def test_unbound_host_still_rejects_a_stray_retrobat_context(monkeypatch, tmp_path, backend):
    b, root, rom = backend
    b._host = replace(b._host, retrobat_root=None)
    b._retrobat_launcher = None
    b._retrobat_installation = None
    # Point settings off the RetroBat tree so rediscovery cannot re-bind.
    b._settings.set('Download', 'rom_directory', str(tmp_path / 'other-roms'))
    b._settings.set('Download', 'save_directory', str(tmp_path / 'other-saves'))
    from romm_sync_engine.retrobat_launcher import LaunchContext
    ctx = play.build_launch_context(
        R.inspect_installation(root), rom, 'snes',
        gameinfo_dir=tmp_path / 'info')
    result = await b.launch_game(16, retrobat_context=play.context_dict(ctx))
    assert result['success'] is False
    assert 'No RetroBat installation selected' in result['message']
    b._retroarch.launch_game.assert_not_called()


@pytest.mark.asyncio
async def test_emulator_status_includes_retrobat_inventory(backend):
    b, root, rom = backend
    status = await b.get_emulator_status()
    assert status['success']
    assert status['installed']
    rb = status['retrobat']
    assert rb['launcher']
    names = {s['name']: s for s in rb['systems']}
    assert names['snes']['playable']
    assert names['gamecube']['playable'] is False
