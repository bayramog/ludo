"""Keep the test run out of the real per-user configuration folders.

The backend resolves its config folder when it is imported and opens debug.log
there. Isolate all home/app-data roots before any test module imports it,
including on Windows. Tests that need their own HOME still set one per test.
"""
import atexit
import logging
import os
import tempfile
import pytest

_test_home = tempfile.TemporaryDirectory(prefix="ludo-tests-home-")
os.environ.update(HOME=_test_home.name, USERPROFILE=_test_home.name,
                  LOCALAPPDATA=os.path.join(_test_home.name, 'AppData', 'Local'),
                  APPDATA=os.path.join(_test_home.name, 'AppData', 'Roaming'))


def _cleanup_test_home():
    # Windows cannot remove debug.log while the backend's handler holds it open.
    logging.shutdown()
    _test_home.cleanup()


atexit.register(_cleanup_test_home)


@pytest.fixture(autouse=True)
def isolated_user_roots(monkeypatch, tmp_path):
    for key, value in {
        'HOME': tmp_path, 'USERPROFILE': tmp_path,
        'LOCALAPPDATA': tmp_path / 'AppData' / 'Local',
        'APPDATA': tmp_path / 'AppData' / 'Roaming',
    }.items():
        monkeypatch.setenv(key, str(value))
