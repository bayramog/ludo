#!/usr/bin/env python3
"""Mod helpers import without fcntl; native transactions run on every host."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class ModImportTests(unittest.TestCase):
    def test_import_without_fcntl_then_native_transactions(self):
        # Windows keeps fcntl unavailable throughout the real transaction.
        # POSIX restores its native locking module after the import probe.
        program = '''
import importlib.abc
import os
from pathlib import Path
import sys
import zipfile

class NoFcntl(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'fcntl':
            raise ModuleNotFoundError('fcntl is unavailable', name='fcntl')

sys.modules.pop('fcntl', None)
finder = NoFcntl()
sys.meta_path.insert(0, finder)
sys.path.insert(0, sys.argv[1])
from romm_sync_engine import switch_mods
assert 'fcntl' not in sys.modules
if os.name != 'nt':
    sys.meta_path.remove(finder)

root = Path.cwd()
installer = switch_mods.Installer(root / 'state', root / 'load', root / 'sdmc', lambda: False)
title = '0100F2C0115B6000'
target = root / 'load' / title / 'Mod' / 'exefs' / 'code'
archive = root / 'mod.zip'
with zipfile.ZipFile(archive, 'w') as z:
    z.writestr(f'load/{title}/Mod/exefs/code', b'code')
installer.recover()
assert installer.install(archive, title, 'mod', 'Mod')['status'] == 'ok'
assert target.read_bytes() == b'code'
installer.remove('mod', title)
assert not target.exists()
assert (root / 'state' / 'lock').exists()
if os.name == 'nt':
    assert 'fcntl' not in sys.modules
'''
        with tempfile.TemporaryDirectory(prefix='ludo-mod-import-') as home:
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
            for key in ('HOME', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA'):
                env[key] = home
            result = subprocess.run(
                [sys.executable, '-c', program, str(Path(__file__).resolve().parents[1])],
                cwd=home, env=env, capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
