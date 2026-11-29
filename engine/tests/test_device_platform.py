#!/usr/bin/env python3
"""device_platform first-run and Windows migration; execute directly, not via pytest.

Simulated platform cases patch sys.platform only after isolating HOME and
LOCALAPPDATA, and only around SettingsManager load, so path resolution still
uses the sandbox roots rather than a real Windows layout.
"""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ENGINE = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ENGINE))

_sandbox = tempfile.TemporaryDirectory(prefix='ludo-device-platform-tests-')
os.environ.update(HOME=_sandbox.name, USERPROFILE=_sandbox.name,
                  LOCALAPPDATA=str(Path(_sandbox.name) / 'AppData' / 'Local'),
                  APPDATA=str(Path(_sandbox.name) / 'AppData' / 'Roaming'))

from romm_sync_engine import paths, sync_core
from romm_sync_engine.sync_core import SettingsManager, default_device_platform


class DevicePlatformTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='ludo-device-platform-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.local = self.home / 'AppData' / 'Local'
        env = patch.dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                         LOCALAPPDATA=str(self.local),
                         APPDATA=str(self.home / 'AppData' / 'Roaming'))
        env.start(); self.addCleanup(env.stop)
        state = patch.multiple(paths, _app_id='ludo', _library_dir_name='Ludo',
                               _locked=False, _profile=paths.DEFAULT_PROFILE,
                               _profile_locked=False, _installation=None)
        state.start(); self.addCleanup(state.stop)
        SettingsManager._shared.clear()
        SettingsManager._mtimes.clear()

    def _manager(self):
        # Resolve the config path on the real host platform (sandbox already
        # covers both LOCALAPPDATA and ~/.config), then load under the patched
        # sys.platform so only the platform helper / migration see it.
        return SettingsManager()

    def test_helper_windows_linux_and_darwin(self):
        with patch.object(sys, 'platform', 'win32'):
            self.assertEqual(default_device_platform(), 'Windows')
        with patch.object(sys, 'platform', 'linux'):
            self.assertEqual(default_device_platform(), 'Linux')
        with patch.object(sys, 'platform', 'darwin'):
            self.assertEqual(default_device_platform(), 'Linux')

    def test_first_run_on_win32_writes_windows(self):
        # Construct only under the patch so machine_dir() does not first
        # create ~/.config/ludo (which would win as a Windows legacy root).
        with patch.object(sys, 'platform', 'win32'):
            settings = SettingsManager()
        self.assertEqual(settings.get('Device', 'device_platform'), 'Windows')
        text = settings.config_file.read_text(encoding='utf-8')
        self.assertIn('device_platform = Windows', text)
        self.assertNotIn('device_platform = Linux', text)
        # client_version keeps the existing first-run literal
        self.assertEqual(settings.get('Device', 'client_version'), '1.6')

    def test_first_run_on_linux_writes_linux(self):
        with patch.object(sys, 'platform', 'linux'):
            settings = SettingsManager()
        self.assertEqual(settings.get('Device', 'device_platform'), 'Linux')
        self.assertIn('device_platform = Linux',
                      settings.config_file.read_text(encoding='utf-8'))

    def _seed(self, platform, extra_device=None):
        settings = self._manager()
        # Build a complete first-run file on the host, then overwrite the
        # platform key so load_settings takes the migrate path, not first-run.
        settings.set('Device', 'device_platform', platform)
        if extra_device:
            for key, value in extra_device.items():
                settings.set('Device', key, value)
        SettingsManager._shared.clear()
        SettingsManager._mtimes.clear()
        return settings.config_file

    def test_existing_linux_migrates_to_windows_on_win32(self):
        path = self._seed('Linux', {'device_name': 'XboxAllyX20',
                                    'client_version': '1.6'})
        with patch.object(sys, 'platform', 'win32'):
            settings = SettingsManager()
            settings.load_settings()
        self.assertEqual(settings.get('Device', 'device_platform'), 'Windows')
        self.assertEqual(settings.get('Device', 'device_name'), 'XboxAllyX20')
        self.assertEqual(settings.get('Device', 'client_version'), '1.6')
        self.assertIn('device_platform = Windows', path.read_text(encoding='utf-8'))

    def test_custom_steamos_value_is_left_alone_on_win32(self):
        self._seed('SteamOS', {'client_version': '1.6'})
        with patch.object(sys, 'platform', 'win32'):
            settings = SettingsManager()
            settings.load_settings()
        self.assertEqual(settings.get('Device', 'device_platform'), 'SteamOS')
        self.assertEqual(settings.get('Device', 'client_version'), '1.6')

    def test_windows_migration_is_idempotent(self):
        self._seed('Linux')
        with patch.object(sys, 'platform', 'win32'):
            first = SettingsManager()
            first.load_settings()
            self.assertEqual(first.get('Device', 'device_platform'), 'Windows')
            SettingsManager._shared.clear()
            SettingsManager._mtimes.clear()
            second = SettingsManager()
            second.load_settings()
        self.assertEqual(second.get('Device', 'device_platform'), 'Windows')
        text = second.config_file.read_text(encoding='utf-8')
        self.assertEqual(text.count('device_platform = Windows'), 1)
        self.assertNotIn('device_platform = Linux', text)

    def test_linux_host_leaves_stored_linux_alone(self):
        self._seed('Linux')
        with patch.object(sys, 'platform', 'linux'):
            settings = SettingsManager()
            settings.load_settings()
        self.assertEqual(settings.get('Device', 'device_platform'), 'Linux')

    def test_win32_getlogin_failure_falls_back_to_username(self):
        env = patch.dict(os.environ, USERNAME='ci-user', USER='ci-user')
        env.start(); self.addCleanup(env.stop)
        denied = OSError(25, 'Inappropriate ioctl for device')
        with patch.object(sys, 'platform', 'win32'),                 patch('os.getlogin', side_effect=denied):
            settings = SettingsManager()
        self.assertEqual(settings.get('Device', 'device_platform'), 'Windows')
        self.assertIn('device_platform = Windows',
                      settings.config_file.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
