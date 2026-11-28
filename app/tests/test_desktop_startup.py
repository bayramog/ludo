"""Exercise desktop startup in a subprocess with isolated per-user state."""
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.fixture
def run_desktop(tmp_path):
    backend = Path(__file__).resolve().parents[2] / "desktop" / "backend"
    env = dict(os.environ, HOME=str(tmp_path), USERPROFILE=str(tmp_path),
               LOCALAPPDATA=str(tmp_path / "Local"), APPDATA=str(tmp_path / "Roaming"))
    env.pop("LUDO_PROFILE", None)

    def run(code):
        result = subprocess.run(
            [sys.executable, "-c", f"import sys\nsys.path.insert(0, {str(backend)!r})\nimport server\n" + code],
            env=env, capture_output=True, text=True, timeout=20,
        )
        assert result.returncode == 0, result.stdout + result.stderr

    return run


def test_failed_startup_unloads_partial_backend_and_releases_listener(run_desktop):
    run_desktop("""
import socket
from unittest.mock import patch
from romm_sync_engine import events
unloaded = []
class Plugin:
    async def _main(self):
        raise ValueError('fixture startup failure')
    async def _unload(self):
        unloaded.append(True)
with socket.socket() as reservation:
    reservation.bind(('127.0.0.1', 0))
    port = reservation.getsockname()[1]
with patch.object(server, 'LudoBackend', return_value=Plugin()), patch.object(events, 'add_sink') as add:
    try:
        server.serve(port=port)
    except RuntimeError as error:
        assert isinstance(error.__cause__, ValueError), error
    else:
        raise AssertionError('failed startup announced readiness')
    assert unloaded == [True], 'partial backend was not unloaded'
    add.return_value.assert_called_once_with()
with socket.socket() as probe:
    probe.bind(('127.0.0.1', port))
""")


@pytest.mark.parametrize("startup", [
    "await asyncio.Event().wait()",
    "__import__('time').sleep(.2)",
])
def test_startup_timeout_cancels_and_unloads_without_an_orphan_thread(run_desktop, startup):
    run_desktop("""
import asyncio
import threading
from unittest.mock import patch
unloaded = []
class Plugin:
    async def _main(self):
        """ + startup + """
    async def _unload(self):
        unloaded.append(True)
before = set(threading.enumerate())
with patch.object(server, 'LudoBackend', return_value=Plugin()):
    engine = server.Engine()
    try:
        engine.start(timeout=.05)
    except RuntimeError as error:
        assert 'did not complete in time' in str(error), error
    else:
        raise AssertionError('hung startup announced readiness')
assert unloaded == [True], 'timed-out startup did not unload'
assert set(threading.enumerate()) == before, 'startup left a running thread'
""")


def test_occupied_listener_does_not_construct_a_backend(run_desktop):
    run_desktop("""
from unittest.mock import patch
with server.DesktopHTTPServer(('127.0.0.1', 0), server.Handler) as occupied:
    with patch.object(server, 'LudoBackend') as backend:
        try:
            server.serve(port=occupied.server_address[1])
        except OSError:
            pass
        else:
            raise AssertionError('occupied listener was stolen')
        backend.assert_not_called()
""")
