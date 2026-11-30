"""The backend's import-time fixture isolates every user root on each OS."""
import os
from pathlib import Path
import subprocess
import sys


def test_running_suite_imports_this_checkout_inside_isolated_roots():
    from ludo_app import backend
    from romm_sync_engine import paths, settings_file, sync_core

    root = Path(__file__).resolve().parents[2]
    for module, package in ((backend, 'app'), (paths, 'engine'),
                            (settings_file, 'engine'), (sync_core, 'engine')):
        assert Path(module.__file__).resolve().is_relative_to(root / package)
    home = Path(os.environ['HOME'])
    assert home == Path(os.environ['USERPROFILE']) == Path.home()
    assert Path(os.environ['LOCALAPPDATA']).is_relative_to(home)
    assert Path(os.environ['APPDATA']).is_relative_to(home)
    from conftest import _test_home
    assert backend.CONFIG_DIR.resolve().is_relative_to(Path(_test_home.name).resolve())
    assert paths.machine_dir().is_relative_to(home)
    assert paths.config_dir().is_relative_to(home)
    assert paths.library_dir().is_relative_to(home)


def test_fixture_isolates_user_roots_before_importing_this_checkout():
    root = Path(__file__).resolve().parents[2]
    code = r'''
import os
from pathlib import Path
import runpy
import sys

root = Path(sys.argv[1])
runpy.run_path(str(root / 'app' / 'tests' / 'conftest.py'))
home = Path(os.environ['HOME'])
assert home == Path(os.environ['USERPROFILE']) == Path.home()
assert Path(os.environ['LOCALAPPDATA']) == home / 'AppData' / 'Local'
assert Path(os.environ['APPDATA']) == home / 'AppData' / 'Roaming'
assert len({home, Path(os.environ['LOCALAPPDATA']), Path(os.environ['APPDATA'])}) == 3
sys.path[:0] = [str(root / 'engine'), str(root / 'app')]
from romm_sync_engine import paths, sync_core
from ludo_app import backend
assert Path(paths.__file__).resolve().is_relative_to(root / 'engine')
assert Path(sync_core.__file__).resolve().is_relative_to(root / 'engine')
assert Path(backend.__file__).resolve().is_relative_to(root / 'app')
assert paths.config_dir().is_relative_to(home)
assert paths.machine_dir().is_relative_to(home)
assert paths.library_dir().is_relative_to(home)
print(home)
'''
    result = subprocess.run([sys.executable, '-c', code, str(root)],
                            capture_output=True, text=True, encoding='utf-8',
                            env={**os.environ, 'PYTHONIOENCODING': 'utf-8'}, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    assert not Path(result.stdout.strip().splitlines()[-1]).exists()
