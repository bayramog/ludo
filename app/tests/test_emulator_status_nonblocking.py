"""get_config and get_service_status must not serialize on the event loop."""
import asyncio
import threading
import time

import pytest

from ludo_app.backend import LudoBackend
from ludo_app.host import HostProfile
from romm_sync_engine import paths
from romm_sync_engine.sync_core import SettingsManager


@pytest.fixture
def backend(monkeypatch, tmp_path):
    for key in ('HOME', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA'):
        monkeypatch.setenv(key, str(tmp_path / 'home'))
    monkeypatch.setattr(paths, '_profile', 'default')
    monkeypatch.setattr(paths, '_installation', None)
    b = LudoBackend(host=HostProfile('test', '-test', tmp_path / 'runtime'))
    b._settings = SettingsManager()
    return b


@pytest.mark.asyncio
async def test_get_config_returns_while_service_status_is_blocked(backend, monkeypatch):
    """A lock wait or slow probe inside the status builder used to occupy
    the desktop backend's single asyncio loop, so get_config never
    started and the window stayed black. The builder now runs in a
    worker thread; this test holds that thread so get_config can finish
    first."""
    gate = threading.Event()

    def blocked_status(self):
        gate.wait(timeout=5)
        return {'status': 'ok', 'collections': []}

    monkeypatch.setattr(type(backend), '_service_status', blocked_status)

    status_task = asyncio.create_task(backend.get_service_status())
    # Yield until the worker is actually inside blocked_status.
    deadline = time.perf_counter() + 2
    while not gate and time.perf_counter() < deadline:
        await asyncio.sleep(0.01)
    t0 = time.perf_counter()
    config = await backend.get_config()
    elapsed = time.perf_counter() - t0
    gate.set()
    status = await status_task
    assert elapsed < 1.0
    assert status['status'] == 'ok'
    assert 'configured' in config


@pytest.mark.asyncio
async def test_get_emulator_status_runs_off_the_loop(backend):
    started = threading.Event()
    release = threading.Event()
    calls = {'status': 0, 'refresh': 0}

    class FakeRA:
        def emulator_status(self):
            calls['status'] += 1
            started.set()
            release.wait(timeout=5)
            return {'installed': True, 'kind': 'native'}

        def refresh_installation(self):
            calls['refresh'] += 1
            return {'installed': True, 'kind': 'native', 'refreshed': True}

    backend._retroarch = FakeRA()
    task = asyncio.create_task(backend.get_emulator_status())
    deadline = time.perf_counter() + 2
    while not started.is_set() and time.perf_counter() < deadline:
        await asyncio.sleep(0.01)
    t0 = time.perf_counter()
    config = await backend.get_config()
    elapsed = time.perf_counter() - t0
    release.set()
    result = await task
    assert started.is_set()
    assert elapsed < 1.0
    assert result['success'] is True
    assert result['installed'] is True
    assert 'configured' in config
    refreshed = await backend.get_emulator_status(True)
    assert refreshed.get('refreshed') is True
    assert calls == {'status': 1, 'refresh': 1}


@pytest.mark.asyncio
async def test_missing_interface_does_not_touch_the_filesystem(backend):
    backend._retroarch = None
    result = await backend.get_emulator_status()
    assert result == {
        'success': False,
        'installed': False,
        'message': 'RetroArch interface unavailable',
    }


@pytest.mark.asyncio
async def test_overlapping_status_is_single_flight_and_does_not_starve_config(backend):
    started = threading.Event()
    release = threading.Event()
    calls = {'n': 0}

    class FakeRA:
        def emulator_status(self):
            calls['n'] += 1
            started.set()
            release.wait(timeout=5)
            return {'installed': True, 'kind': 'native'}

        def refresh_installation(self):
            return {'installed': True, 'kind': 'native', 'refreshed': True}

    backend._retroarch = FakeRA()
    tasks = [asyncio.create_task(backend.get_emulator_status()) for _ in range(3)]
    deadline = time.perf_counter() + 2
    while not started.is_set() and time.perf_counter() < deadline:
        await asyncio.sleep(0.01)
    t0 = time.perf_counter()
    config = await backend.get_config()
    elapsed = time.perf_counter() - t0
    release.set()
    results = await asyncio.gather(*tasks)
    assert started.is_set()
    assert elapsed < 1.0
    assert 'configured' in config
    assert all(row['success'] is True for row in results)
    assert calls['n'] == 1


@pytest.mark.asyncio
async def test_cached_status_skips_a_second_bind(backend):
    binds = {'n': 0}
    original = backend._bind_retrobat

    def counted(force=False):
        binds['n'] += 1
        return original(force=force)

    backend._bind_retrobat = counted

    class FakeRA:
        def emulator_status(self):
            return {'installed': True, 'kind': 'native'}

        def refresh_installation(self):
            return {'installed': True, 'kind': 'native', 'refreshed': True}

    backend._retroarch = FakeRA()
    first = await backend.get_emulator_status()
    assert first['success'] is True
    after_first = binds['n']
    assert after_first >= 1
    second = await backend.get_emulator_status()
    assert second['success'] is True
    assert binds['n'] == after_first


@pytest.mark.asyncio
async def test_hung_status_times_out_without_blocking_get_config(backend):
    backend._EMULATOR_STATUS_TIMEOUT = 0.2
    release = threading.Event()

    class FakeRA:
        def emulator_status(self):
            release.wait(timeout=5)
            return {'installed': True, 'kind': 'native'}

        def refresh_installation(self):
            return {'installed': True, 'kind': 'native'}

    backend._retroarch = FakeRA()
    try:
        status_task = asyncio.create_task(backend.get_emulator_status())
        await asyncio.sleep(0.05)
        t0 = time.perf_counter()
        config = await backend.get_config()
        assert time.perf_counter() - t0 < 1.0
        assert 'configured' in config
        status = await status_task
        assert status['success'] is False
        assert 'did not finish' in status['message']
    finally:
        release.set()


@pytest.mark.asyncio
async def test_overlapping_service_status_is_single_flight_and_does_not_starve_config(backend):
    started = threading.Event()
    release = threading.Event()
    calls = {'n': 0}

    def blocked(self=None):
        calls['n'] += 1
        started.set()
        release.wait(timeout=5)
        return {'status': 'ok', 'collections': []}

    backend._service_status = blocked
    tasks = [asyncio.create_task(backend.get_service_status()) for _ in range(3)]
    deadline = time.perf_counter() + 2
    while not started.is_set() and time.perf_counter() < deadline:
        await asyncio.sleep(0.01)
    t0 = time.perf_counter()
    config = await backend.get_config()
    elapsed = time.perf_counter() - t0
    release.set()
    results = await asyncio.gather(*tasks)
    assert started.is_set()
    assert elapsed < 1.0
    assert 'configured' in config
    assert all(row.get('status') == 'ok' for row in results)
    assert calls['n'] == 1

