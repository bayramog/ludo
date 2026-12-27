"""Windows volume selection and portable searches. Uses only disposable files."""
import os
from pathlib import Path, PureWindowsPath
import stat
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import windows_emulators as emulators, windows_portable as portable  # noqa: E402


def touch(path):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.touch()
    return path


def check_drives():
    kernel = Mock()
    kernel.GetLogicalDrives.return_value = sum(1 << (ord(d) - 65) for d in 'CDEYZ')
    kernel.GetDriveTypeW.side_effect = [3, 2, 5, 0, 4]
    assert portable._drives(kernel) == (Path('C:\\'), Path('D:\\'))
    for path in (r'\\server\games', r'\\?\D:\games', r'Z:\Emulators', 'D:relative'):
        assert not portable.directory(PureWindowsPath(path), (PureWindowsPath('D:\\'),))
    # A Windows junction can look like a plain directory on Python 3.11.
    assert portable._linked(SimpleNamespace(
        st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT))


def check(root):
    disk, usb = root / 'D', root / 'E'
    from romm_sync_engine import windows_retroarch
    portable_ra = touch(disk / 'RetroArch-Win64/retroarch.exe')
    hidden_ra = touch(usb / 'Arşiv/Arka oda/retroarch.exe')
    installed = touch(root / 'Programs/Eden/eden.exe')
    stable = touch(disk / 'Emulators/Eden/eden.exe')
    nightly = touch(usb / 'Games/Emulators/Eden Nightly/eden.exe')
    sibling = touch(usb / 'RetroBat/emulators/ryubing/ryubing.exe')
    unusual = touch(usb / 'Arşiv/Çocuk Oyunları/Yeni/Sürüm 1/Ryujinx.EXE')
    other = touch(usb / 'Arşiv/東京/kenji-nx.exe')
    touch(usb / 'Arşiv/ryujinx.exe.bak')
    touch(usb / '$RECYCLE.BIN/ryujinx.exe')
    (usb / 'Arşiv/Kapalı').mkdir()
    env = dict.fromkeys(('HOME', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA',
                         'ProgramFiles', 'ProgramFiles(x86)'), str(root))
    env['PATH'] = str(stable.parent)
    specs = emulators.specs()
    with patch.dict(os.environ, env), patch.object(emulators, '_documents', return_value=root), \
            patch.object(portable, 'local_drives', return_value=(disk, usb)), \
            patch('subprocess.Popen', side_effect=AssertionError('discovery started an exe')):
        assert windows_retroarch.executable() == str(portable_ra)
        assert windows_retroarch.executable(str(hidden_ra)) == str(hidden_ra)
        assert windows_retroarch.executable(str(usb / 'gone.exe')) is None
        assert [b['path'] for b in emulators.scan_portable('retroarch', usb)['builds']] == [str(hidden_ra)]
        eden = emulators.builds('eden', specs['eden'])
        assert [b['path'] for b in eden] == list(map(str, (installed, stable, nightly)))
        assert [b['current'] for b in eden] == [True, False, False]
        assert len({b['label'] for b in eden}) == 3
        assert list(emulators.candidates('ryujinx', specs['ryujinx'])) == [str(sibling)]
        for key, alternative in (('eden', installed), ('ryujinx', sibling)):
            pin = root / 'Offline' / (key + '.exe')
            settings = Mock()
            settings.get.return_value = str(pin)
            assert not emulators.executable(key, specs[key], settings)
            assert str(alternative) in [b['path'] for b in emulators.builds(key, specs[key])]
            touch(pin)
            assert emulators.executable(key, specs[key], settings) == str(pin)
            settings.get.return_value = ''
            assert emulators.executable(key, specs[key], settings) == str(alternative)
        scan = emulators.scan_portable
        results = scan('ryujinx', str(usb))
        assert {b['path'] for b in results['builds']} == set(map(str, (sibling, unusual, other)))
        assert all(not b['current'] for b in results['builds'])
        assert not results['truncated']
        assert not scan('eden', usb / 'Arşiv')['builds']

        for bad in ('relative', None, usb / '..', installed, usb / 'missing'):
            try:
                scan('eden', bad)
            except ValueError:
                continue
            raise AssertionError(f'accepted invalid search root {bad!r}')
        with patch.object(portable, '_MAX_ENTRIES', 1):
            assert scan('eden', usb)['truncated']
        with patch.object(portable, '_MAX_SECONDS', 0):
            assert scan('eden', usb)['truncated']
        with patch.object(portable, '_MAX_MATCHES', 1):
            partial = scan('ryujinx', usb)
            assert partial['truncated'] and len(partial['builds']) == 1

        scandir = os.scandir

        def denied(path):
            if Path(path).name == 'Kapalı':
                raise PermissionError(path)
            return scandir(path)

        with patch.object(os, 'scandir', denied):
            partial = scan('ryujinx', usb)
            assert partial['skipped'] == 1 and partial['builds'] == results['builds']

        if os.name != 'nt':  # Windows CI may not allow symlink creation.
            link = usb / 'Eden'
            link.symlink_to(installed.parent, target_is_directory=True)
            (usb / 'eden.exe').symlink_to(installed)
            assert not scan('eden', usb / 'Arşiv')['builds']
            assert [b['path'] for b in scan('eden', usb)['builds']] == [str(nightly)]
            assert str(link / 'eden.exe') not in emulators.candidates('eden', specs['eden'])


if __name__ == '__main__':
    check_drives()
    with tempfile.TemporaryDirectory() as directory:
        check(Path(directory).resolve())
    print('ok   Windows local and removable drives, bounded portable search')
