"""Keep the test run out of the real per-user configuration folders.

The backend resolves its config folder when it is imported and opens debug.log
there. Isolate all home/app-data roots before any test module imports it,
including on Windows. Tests that need their own HOME still set one per test.
"""
import atexit
import logging
import os
import tempfile

_test_home = tempfile.TemporaryDirectory(prefix="ludo-tests-home-")
os.environ.update(HOME=_test_home.name, USERPROFILE=_test_home.name,
                  LOCALAPPDATA=os.path.join(_test_home.name, 'AppData', 'Local'),
                  APPDATA=os.path.join(_test_home.name, 'AppData', 'Roaming'))


def _cleanup_test_home():
    # Windows cannot remove debug.log while the backend's handler holds it open.
    logging.shutdown()
    _test_home.cleanup()


atexit.register(_cleanup_test_home)
