"""RomM's newer Switch keys and firmware, offered and put in on request.

Run with `python3 engine/tests/test_switch_bios.py`.
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from romm_sync_engine import emulator_saves as E  # noqa: E402
from romm_sync_engine import switch_bios  # noqa: E402
from romm_sync_engine.bios_manager import BiosManager  # noqa: E402
from romm_sync_engine.sync_core import AutoSyncManager  # noqa: E402

FAILURES = []


def check(label, got, want):
    if got != want:
        FAILURES.append(label)
    print('ok  ' if got == want else 'FAIL', label, '' if got == want else (got, want))


def keys(generation, *more):
    names = ['aes_kek_generation_source', 'aes_key_generation_source', 'header_key',
             *(f'master_key_{n:02x}' for n in range(generation + 1)), *more]
    return ''.join(f'{n} = {"0a" * 16}\n' for n in names).encode()


def titles(*numbers):
    return ''.join(f'{n:032x} = {"0b" * 16}\n' for n in numbers).encode()


def which_is_better():
    better = switch_bios.is_better
    check('a later generation', better(keys(0x15), keys(0x13, 'more')), True)
    check('an earlier one', better(keys(0x11, 'more'), keys(0x13)), False)
    check('the same', better(keys(5), keys(5)), False)
    check('the same and more', better(keys(5, 'missing_here'), keys(5)), True)
    check('the same, but it lacks some', better(keys(5, 'a'), keys(5, 'b')), False)
    check('more title keys', better(titles(1, 2), titles(1)), True)
    check('other title keys', better(titles(2, 3), titles(1)), False)


class Switch:
    """An emulator with files of the user's own, and a RomM."""

    def __init__(self, home, emulator):
        self.emulator = emulator
        base = home / ('.config/Ryujinx' if emulator == 'ryujinx' else '.local/share/eden')
        self.keys = base / ('system' if emulator == 'ryujinx' else 'keys')
        self.firmware = base / ('bis/system/Contents/registered' if emulator == 'ryujinx'
                                else 'nand/system/Contents/registered')
        self.kept = switch_bios.paths.machine_dir() / 'replaced_bios' / f'switch-{emulator}'
        self.keys.mkdir(parents=True)
        self.firmware.mkdir(parents=True)
        self.romm, self.uploads, self.asked = [], home / 'uploads', []
        self.uploads.mkdir()
        self.failing = set()
        bios = self.bios = BiosManager.__new__(BiosManager)
        bios._fetch_platforms = lambda: [{'slug': 'switch', 'firmware': self.romm}]
        bios.download_firmware_entry = self.download
        self.manager = AutoSyncManager.__new__(AutoSyncManager)
        self.manager.retroarch = SimpleNamespace(bios_manager=bios)
        self.manager.log = self.manager.forget_title_ids = lambda *_: None
        self.manager._switch_firmware_ready = lambda: True

    def download(self, entry, *_, **__):
        self.asked.append(entry['file_name'])
        return None if entry['file_name'] in self.failing else self.uploads / entry['file_name']

    def upload(self, name, data):
        """``data``: the file, or {NCA: content} of a firmware."""
        path = self.uploads / name
        if isinstance(data, dict):
            with zipfile.ZipFile(path, 'w') as z:
                for nca, content in data.items():
                    z.writestr(nca, content)
        else:
            path.write_bytes(data)
        self.romm[:] = [e for e in self.romm if e['file_name'] != name] + [{
            'id': len(self.romm) + 1, 'file_name': name,
            # Told from keys by its size.
            'file_size_bytes': 340 << 20 if isinstance(data, dict) else path.stat().st_size,
            'md5_hash': hashlib.md5(path.read_bytes()).hexdigest(), 'updated_at': '2026-01'}]

    def put_firmware(self, ncas):
        for name, content in ncas.items():
            path = self.firmware / name
            if self.emulator == 'ryujinx':
                path.mkdir()
                path = path / '00'
            path.write_bytes(content)

    def ncas(self, folder=None):
        folder = folder or self.firmware
        return {p.name: (p / '00' if p.is_dir() else p).read_bytes() for p in folder.iterdir()}

    def offered(self):
        return [(c['kind'], c['name'], c['old']) for c in self.manager.switch_bios_changes()]


def a_sync(home, emulator):
    s = Switch(home, emulator)
    mine, title = keys(0x13), titles(1, 2, 3)
    (s.keys / 'prod.keys').write_bytes(mine)
    (s.keys / 'title.keys').write_bytes(title)
    old = {'a.nca': b'old', 'both.nca': b'same'}
    new = {'b.nca': b'newer', 'both.nca': b'same'}
    s.put_firmware(old)
    s.upload('prod.keys', keys(0x15))
    s.upload('title.keys', titles(4))
    s.upload('Firmware.22.5.0.zip', new)
    with patch.object(E, 'detected_firmware_version', lambda *_: '20.1.5'):
        check('newer firmware and keys are offered, not title keys that open less', s.offered(),
              [('changed', 'Firmware.22.5.0.zip', '20.1.5'), ('changed', 'prod.keys', '')])

        s.manager.ensure_switch_keys()
        check('nothing is replaced unasked', (s.keys / 'prod.keys').read_bytes(), mine)

        s.failing.add('prod.keys')
        # As if they had been offered before, then RomM stopped answering.
        with patch.object(AutoSyncManager, '_better_switch_keys', lambda *_: True):
            check('without the new keys, the firmware stays',
                  (s.manager.sync_switch_firmware()['status'], s.ncas()), ('failed', old))
        s.failing.clear()

        with patch.object(E, 'switch_is_running', lambda *_: True):
            check('nor with the emulator open',
                  (s.manager.sync_switch_firmware()['status'], s.ncas()), ('failed', old))

        check('asked for', s.manager.sync_switch_firmware()['status'], 'installed')
    check('the keys', (s.keys / 'prod.keys').read_bytes(), keys(0x15))
    check('not the title keys', (s.keys / 'title.keys').read_bytes(), title)
    check('one firmware, not two mixed', s.ncas(), new)
    check('a copy of the keys', (s.kept / 'prod.keys').read_bytes(), mine)
    check('and of the whole firmware', s.ncas(s.kept / 'firmware'), old)
    check('nothing more to offer', s.offered(), [])
    s.manager.sync_switch_firmware()
    check('and the copy stays', s.ncas(s.kept / 'firmware'), old)

    s.upload('prod.keys', keys(0x16))
    check('keys from RomM follow it', s.offered(), [('changed', 'prod.keys', '')])


def nothing_newer(home):
    s = Switch(home, 'eden')
    (s.keys / 'prod.keys').write_bytes(keys(0x15))
    s.put_firmware({'a.nca': b'here'})
    s.upload('prod.keys', keys(0x11))
    s.upload('Firmware.18.0.0.zip', {'b.nca': b'older'})
    with patch.object(E, 'detected_firmware_version', lambda *_: '22.5.0'):
        check('older is not offered', s.offered(), [])
        check('nor proposed before a download',
              s.manager.switch_firmware_update_available()['available'], False)
        s.manager.sync_switch_firmware()
    check('nor put in', (s.ncas(), (s.keys / 'prod.keys').read_bytes()),
          ({'a.nca': b'here'}, keys(0x15)))
    s.romm.clear()
    check('nothing on RomM, nothing to do', s.offered(), [])


def first_time(home):
    s = Switch(home, 'eden')
    s.upload('prod.keys', keys(0x15))
    s.upload('Firmware.22.5.0.zip', {'b.nca': b'n'})
    check('a first install is an addition', s.offered(),
          [('added', 'Firmware.22.5.0.zip', ''), ('added', 'prod.keys', '')])
    check('and works', s.manager.sync_switch_firmware()['status'], 'installed')
    check('with nothing to keep', s.kept.exists(), False)


def after_the_audit(home, emulator):
    """What an install must survive."""
    s = Switch(home, emulator)
    old, new = {'a.nca': b'old', 'both.nca': b'same'}, {'b.nca': b'newer', 'both.nca': b'same'}
    s.put_firmware(old)
    (s.keys / 'prod.keys').write_bytes(keys(0x13))
    s.upload('Firmware.22.5.0.zip', new)
    known = patch.object(E, 'detected_firmware_version', lambda *_: '20.1.5')

    with known, patch.object(switch_bios.shutil, 'copyfileobj', side_effect=OSError('full')):
        check('cut short', s.manager.sync_switch_firmware()['status'], 'failed')
    check('the old set is whole', s.ncas(), old)
    check('no leftovers', [p.name for p in s.firmware.parent.iterdir()], ['registered'])
    with known:
        check('then again', s.manager.sync_switch_firmware()['status'], 'installed')
    check('the copy is of the working set', s.ncas(s.kept / 'firmware'), old)

    # Older keys packed with a firmware.
    s.upload('Firmware.22.6.0.zip', {'c.NCA': b'x', 'prod.keys': keys(0x10)})
    s.romm[:] = s.romm[-1:]
    s.manager.sync_switch_firmware()
    check('upper case names', s.ncas(), {'c.NCA': b'x'})
    check('keys in the archive that open less', (s.keys / 'prod.keys').read_bytes(), keys(0x13))

    # A copy of Ryujinx's own folder.
    s.upload('Firmware.22.7.0.zip', {'registered/d.nca/00': b'y'})
    s.romm[:] = s.romm[-1:]
    check('Ryujinx folders', (s.manager.sync_switch_firmware()['status'], s.ncas()),
          ('installed', {'d.nca': b'y'}))

    # The same version: another file of it on RomM, or one put by hand.
    s.upload('Firmware.22.7.0.zip', {'e.nca': b'z'})
    check('uploaded again, it is different, not newer',
          [(c['kind'], c['newer']) for c in s.manager.switch_bios_changes()],
          [('changed', False)])
    E._firmware_marker_path().unlink()
    with patch.object(E, 'detected_firmware_version', lambda *_: '22.7.0'):
        check('the one put by hand is as good', s.offered(), [])
    E.write_firmware_marker('Firmware.22.7.0.zip', 'aa', 1)

    # Put there by hand since: what the receipt says no longer counts.
    s.put_firmware({'x.nca': b'1', 'y.nca': b'2'})
    with patch.object(E, 'detected_firmware_version', lambda *_: '23.0.0'):
        check('no way back from a newer one put by hand', s.offered(), [])
    with patch.object(E, 'detected_firmware_version', lambda *_: None):
        check('unknown is offered as different',
              [(c['kind'], c['newer']) for c in s.manager.switch_bios_changes()],
              [('changed', False)])

    # A file of it lost since.
    s.upload('Firmware.22.8.0.zip', {'e.nca': b'1', 'f.nca': b'2'})
    s.romm[:] = s.romm[-1:]
    s.manager.sync_switch_firmware()
    lost = s.firmware / 'e.nca'
    shutil.rmtree(lost) if lost.is_dir() else lost.unlink()
    with patch.object(E, 'detected_firmware_version', lambda *_: '22.8.0'):
        check('no longer whole, it can be put back', len(s.offered()), 1)
        s.manager.sync_switch_firmware()
    check('and is', s.ncas(), {'e.nca': b'1', 'f.nca': b'2'})

    # Killed as the new set took the place of the old.
    whole = s.ncas()
    s.firmware.rename(s.firmware.with_name('registered.ludo-old'))
    s.firmware.mkdir()
    s.upload('Firmware.22.9.0.zip', {'g.nca': b'3'})
    s.romm[:] = s.romm[-1:]
    with patch.object(switch_bios.shutil, 'copyfileobj', side_effect=OSError('full')):
        s.manager.sync_switch_firmware()
    check('the set that was in use is back', s.ncas(), whole)

    # Opened while it downloads.
    s.upload('Firmware.23.1.0.zip', {'h.nca': b'4'})
    s.romm[:] = s.romm[-1:]
    here, running = s.ncas(), iter([False, True])
    with patch.object(E, 'detected_firmware_version', lambda *_: '20.0.0'), \
            patch.object(E, 'switch_is_running', lambda *_: next(running)):
        check('opened during the download',
              (s.manager.sync_switch_firmware()['status'], s.ncas()), ('failed', here))


def keys_put_by_hand(home, emulator):
    s = Switch(home, emulator)
    s.upload('prod.keys', keys(0x12))
    s.manager.ensure_switch_keys()
    check('from RomM', (s.keys / 'prod.keys').read_bytes(), keys(0x12))
    mine = keys(0x15)
    (s.keys / 'prod.keys').write_bytes(mine)
    s.upload('prod.keys', keys(0x14))
    s.manager.ensure_switch_keys()
    check('replaced by hand, they are the user\'s', (s.keys / 'prod.keys').read_bytes(), mine)
    check('and RomM\'s older ones are not offered', s.offered(), [])
    s.upload('prod.keys', keys(0x16))
    s.manager.ensure_switch_keys()
    check('nor newer ones put in unasked', (s.keys / 'prod.keys').read_bytes(), mine)
    check('only offered', s.offered(), [('changed', 'prod.keys', '')])

    # title.keys are optional: failing to get them stops nothing.
    s.put_firmware({'a.nca': b'old'})
    s.upload('title.keys', titles(1))
    s.upload('Firmware.22.5.0.zip', {'b.nca': b'n'})
    s.failing.add('title.keys')
    with patch.object(E, 'detected_firmware_version', lambda *_: '20.1.5'):
        s.manager.sync_switch_firmware()
    check('without title.keys', (s.ncas(), (s.keys / 'prod.keys').read_bytes()),
          ({'b.nca': b'n'}, keys(0x16)))


def two_folders(home):
    """Two Eden installs: the first is the one keys go to."""
    s = Switch(home, 'eden')
    other = home / 'other/keys'
    other.mkdir(parents=True)
    for folder in (s.keys, other):
        (folder / 'prod.keys').write_bytes(keys(0x13))
    s.upload('prod.keys', keys(0x15))
    with patch.object(E, 'switch_data_dirs', lambda *_: [s.keys.parent, other.parent]):
        check('offered', s.offered(), [('changed', 'prod.keys', '')])
        s.manager.sync_switch_firmware()
        check('then not again', s.offered(), [])


def another_nand(home):
    """Eden set to the NAND of another emulator, as one that came from Citron."""
    s = Switch(home, 'eden')
    nand = home / 'citron/nand'
    theirs = nand / 'system/Contents/registered'
    theirs.mkdir(parents=True)
    old, new = {'a.nca': b'old'}, {'b.nca': b'new'}
    (theirs / 'a.nca').write_bytes(b'old')
    s.put_firmware({'default.nca': b'unused'})
    config = home / '.config/eden/qt-config.ini'
    config.parent.mkdir(parents=True)

    def setting(folder, default='false'):
        config.write_text('[UI]\nnand_directory=/elsewhere\n[Data%20Storage]\n'
                          f'nand_directory\\default={default}\nnand_directory={folder}\n')
    setting(nand)
    s.upload('Firmware.22.5.0.zip', new)
    # What Ludo put in Eden's own folder before it read this setting.
    E._firmware_marker_path().parent.mkdir(parents=True, exist_ok=True)
    E._firmware_marker_path().write_text(json.dumps({
        'file_name': 'Firmware.22.5.0.zip', 'md5': s.romm[0]['md5_hash'], 'nca_count': 2}))
    (s.keys / 'prod.keys').write_bytes(keys(0x15))
    with patch.object(E, 'detected_firmware_version', lambda *_: '18.0.0'):
        check('its firmware is the one looked at', s.offered(),
              [('changed', 'Firmware.22.5.0.zip', '18.0.0')])
        with patch.object(E, '_pids_named', lambda name: [1] if name == 'citron' else []):
            check('not while Citron, whose it is, is open', s.manager.sync_switch_firmware()['message'],
                  'Close Citron before installing firmware')
        check('installed', s.manager.sync_switch_firmware()['status'], 'installed')
    check('where Eden reads it', s.ncas(theirs), new)
    check('its own folder is left alone', s.ncas(), {'default.nca': b'unused'})
    check('a copy of what was there', s.ncas(s.kept / 'firmware'), old)
    check('nothing more to offer', s.offered(), [])

    setting('/gone')
    check('a folder that is gone: its own', E.switch_firmware_dir(), s.firmware)
    with patch.object(E, 'detected_firmware_version', lambda *_: '18.0.0'):
        check('the receipt is for the other folder', s.offered(),
              [('changed', 'Firmware.22.5.0.zip', '18.0.0')])
    setting(nand, default='true')
    check('set back to the default', E.switch_firmware_dir(), s.firmware)
    config.unlink()
    check('never started', E.switch_firmware_dir(), s.firmware)


def main():
    which_is_better()
    for label, run in (('Eden', lambda h: a_sync(h, 'eden')),
                       ('Ryujinx', lambda h: a_sync(h, 'ryujinx')),
                       ('older', nothing_newer), ('first', first_time),
                       ('Eden, audit', lambda h: after_the_audit(h, 'eden')),
                       ('Ryujinx, audit', lambda h: after_the_audit(h, 'ryujinx')),
                       ('Eden, by hand', lambda h: keys_put_by_hand(h, 'eden')),
                       ('Ryujinx, by hand', lambda h: keys_put_by_hand(h, 'ryujinx')),
                       ('two Edens', two_folders),
                       ('another NAND', another_nand)):
        print('--', label)
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {
                    'HOME': home, 'XDG_CONFIG_HOME': f'{home}/.config'}), \
                patch.object(E, 'ryujinx_active', lambda *_: label.startswith('Ryujinx')), \
                patch.object(E.ryujinx, 'data_dir', lambda *_: Path(home) / '.config/Ryujinx'), \
                patch.object(E, 'switch_is_running', lambda *_: False):
            run(Path(home))
    print('\nall passed' if not FAILURES else f'\n{len(FAILURES)} failed: {FAILURES}')
    return 1 if FAILURES else 0


if __name__ == '__main__':
    sys.exit(main())
