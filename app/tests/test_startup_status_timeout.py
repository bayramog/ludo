"""A slow first get_service_status must not take the desktop engine down."""
import asyncio
import time

import pytest

from ludo_app.backend import LudoBackend
from ludo_app.host import HostProfile
from romm_sync_engine import paths


def _backend(monkeypatch, tmp_path, name):
    for key in ('HOME', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA'):
        monkeypatch.setenv(key, str(tmp_path / 'home'))
    monkeypatch.setattr(paths, '_profile', 'default')
    monkeypatch.setattr(paths, '_installation', None)
    return LudoBackend(host=HostProfile(
        '1.0.0', '-test', tmp_path / 'runtime', name=name))


@pytest.mark.asyncio
async def test_desktop_main_returns_when_first_status_hangs(monkeypatch, tmp_path):
    backend = _backend(monkeypatch, tmp_path, 'desktop')
    monkeypatch.setattr(LudoBackend, '_start_sync', lambda self: None)
    monkeypatch.setattr(LudoBackend, '_apply_notification_prefs', lambda self: None)

    async def hang(self, *args, **kwargs):
        await asyncio.Event().wait()

    monkeypatch.setattr(LudoBackend, 'get_service_status', hang)
    backend._STARTUP_STATUS_TIMEOUT = 0.2
    t0 = time.perf_counter()
    status = await asyncio.wait_for(backend._main(), timeout=2)
    elapsed = time.perf_counter() - t0
    assert 0.15 <= elapsed < 1.0
    assert status['status'] == 'running'
    assert status['connection'] == 'connecting'


@pytest.mark.asyncio
async def test_non_desktop_main_still_waits_for_status(monkeypatch, tmp_path):
    backend = _backend(monkeypatch, tmp_path, 'decky')
    monkeypatch.setattr(LudoBackend, '_start_sync', lambda self: None)
    monkeypatch.setattr(LudoBackend, '_apply_notification_prefs', lambda self: None)

    async def hang(self, *args, **kwargs):
        await asyncio.Event().wait()

    monkeypatch.setattr(LudoBackend, 'get_service_status', hang)
    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(backend._main(), timeout=0.2)
