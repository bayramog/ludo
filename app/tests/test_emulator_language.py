"""The RPCs behind the emulators' settings, and when they are applied."""
import asyncio
import threading
from pathlib import Path

import pytest

from ludo_app import backend
from ludo_app.backend import LudoBackend
from ludo_app.host import HostProfile
from romm_sync_engine.emulator_config import languages
from romm_sync_engine.sync_core import SettingsManager

CONFIG = 'System:\n  License Area: SCEA\n  Language: English (US)\n'


class RetroArch:
    retroarch_executable = None

    def __init__(self, settings):
        self.settings = settings

    def standalone_emulators_status(self):
        return [{'key': 'rpcs3', 'installed': True, 'executable': 'flatpak:net.rpcs3.RPCS3'}]

    def standalone_emulator_status(self, _name, slug=None):
        return ({'key': 'rpcs3', 'name': 'RPCS3', 'installed': True, 'optional': True,
                 'executable': 'flatpak:net.rpcs3.RPCS3'} if slug == 'ps3' else {})

    def describe_core_resolution(self, _name, system_slug=None):
        return {'resolved_core': {'ps3': 'RPCS3', 'snes': 'snes9x'}.get(system_slug)}

    def set_core_override(self, slug, core):
        pass


def game(slug, downloaded=True):
    return {'platform': slug.upper(), 'platform_slug': slug, 'is_downloaded': downloaded}


def settled():
    for thread in threading.enumerate():
        if thread.name == 'settle-emulators':
            thread.join(10)


@pytest.fixture
def b(monkeypatch, tmp_path):
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setenv('LANG', 'fr_FR.UTF-8')
    for name in ('LANGUAGE', 'LC_ALL', 'LC_MESSAGES'):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(backend, 'snapshot_file', tmp_path / 'snapshot.json')
    b = LudoBackend(host=HostProfile('1.0.0', '-x86_64.AppImage', tmp_path / 'rt', 'desktop'))
    b._settings = SettingsManager()
    b._retroarch = RetroArch(b._settings)
    b.config = tmp_path / '.var/app/net.rpcs3.RPCS3/config/rpcs3/config.yml'
    b.config.parent.mkdir(parents=True)
    b.config.write_text(CONFIG)
    b._available_games = [game('ps3'), game('snes'), game('ps2', downloaded=False)]
    yield b
    languages.follow_steam(False)


def test_set_then_put_back(b):
    r = asyncio.run(b.set_emulator_language('default', 'system'))
    assert r['success'] and r['results'] == [{'key': 'rpcs3', 'name': 'RPCS3', 'status': 'changed'}]
    assert (r['choice'], r['system'], r['emulators'][0]['language']) == ('system', 'fr', 'fr')
    assert b.config.read_text() == CONFIG.replace('SCEA', 'SCEE').replace('English (US)', 'French')
    r = asyncio.run(b.set_emulator_language('default', 'off'))
    assert r['results'][0]['status'] == 'restored'
    assert b.config.read_text() == CONFIG


def test_a_region_of_its_own(b):
    r = asyncio.run(b.set_emulator_region('rpcs3', 'jp'))
    assert r['success'] and r['results'][0]['status'] == 'changed'
    assert b.config.read_text() == CONFIG.replace('SCEA', 'SCEJ')
    assert asyncio.run(b.set_emulator_region('rpcs3', ''))['results'][0]['status'] == 'restored'
    assert b.config.read_text() == CONFIG
    assert asyncio.run(b.set_emulator_region('rpcs3', 'nowhere'))['success'] is False


def test_only_the_emulators_in_use(b, monkeypatch):
    monkeypatch.setattr(b, 'core_label', {'snes9x': 'Snes9x'}.get)
    said = asyncio.run(b.get_emulator_languages())
    assert [(e['key'], e['used']) for e in said['emulators']] == [('rpcs3', True)]
    assert said['others'] == [{'key': 'core_snes9x', 'name': 'Snes9x'}]
    b._available_games = [game('snes')]
    said = asyncio.run(b.get_emulator_languages())
    assert [(e['key'], e['used']) for e in said['emulators']] == [('rpcs3', False)]


def test_a_platform_with_its_first_game(b):
    b._available_games = [game('snes')]
    assert asyncio.run(b.set_emulator_language('default', 'fr'))['results'] == []
    b._platforms_may_have_changed()
    settled()
    assert b.config.read_text() == CONFIG
    b._available_games.append(game('ps3'))
    b._persist_snapshot()       # what every download ends with
    settled()
    assert 'Language: French' in b.config.read_text()


def test_another_emulator_picked(b):
    b._available_games = []
    asyncio.run(b.set_emulator_language('default', 'fr'))
    assert b.config.read_text() == CONFIG
    b._available_games = [game('ps3')]
    assert asyncio.run(b.set_core_override('ps3', ''))['success']
    settled()
    assert 'Language: French' in b.config.read_text()


def test_only_what_it_knows(b):
    for args in (('default', 'klingon'), ('../rpcs3', 'fr'), ('default', '')):
        assert asyncio.run(b.set_emulator_language(*args))['success'] is False
    assert b.config.read_text() == CONFIG


def test_before_the_engine_is_up(b):
    b._retroarch = None
    assert asyncio.run(b.get_emulator_languages())['success'] is False
    assert asyncio.run(b.set_emulator_language('default', 'fr'))['success'] is False


def test_the_plugin_follows_steam(b, tmp_path):
    (tmp_path / '.steam').mkdir()
    (tmp_path / '.steam/registry.vdf').write_text('"language"\t\t"german"')
    assert asyncio.run(b.get_emulator_languages())['system'] == 'fr'
    LudoBackend(host=HostProfile('1.0.0', '-decky.zip', Path(tmp_path), 'decky', in_steam=True))
    assert asyncio.run(b.get_emulator_languages())['system'] == 'de'
