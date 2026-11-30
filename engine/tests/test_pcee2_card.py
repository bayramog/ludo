#!/usr/bin/env python3
"""PCEE2 gets a card per game, shared with LRPS2's per-content card.

PCEE2 has no per-content card option; its slot 1 option picks a card from
<system>/pcsx2/memcards. Ludo keeps the card where LRPS2 keeps its own and
links it into memcards. Checked here: the link and the per-game options, the
user's own card left alone, a stale link repointed, other cores untouched,
and the RetroDECK 0.11 layout (memcards inside the saves tree) not reporting
the same card twice.
"""
import contextlib
from datetime import datetime
import sys
import tempfile
import types
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import paths  # noqa: E402
paths.set_app_id('ludo')
from romm_sync_engine import ps2_memcard  # noqa: E402
from romm_sync_engine import sync_core  # noqa: E402
from romm_sync_engine.sync_core import RetroArchInterface as RA  # noqa: E402
from emudeck_fixture import directory_link, remove_directory_link  # noqa: E402

FAILURES = []


class CardClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 9, 15, 12, tzinfo=tz)


def check(label, got, want):
    ok = got == want
    print(f"{'ok  ' if ok else 'FAIL'} {label}: got={got!r} want={want!r}")
    if not ok:
        FAILURES.append(label)


def fake_ra(root, system, mode='content'):
    ra = types.SimpleNamespace(
        save_dirs={'saves': root / 'saves', 'states': root / 'states'},
        get_save_subdir_mode=lambda t='saves': mode,
        bios_manager=types.SimpleNamespace(system_dir=str(system)),
        find_retroarch_config_dir=lambda: root, _unconfigured_tree=lambda: None,
        _write_core_option=RA._write_core_option,
        _save_scan_dirs=RA._save_scan_dirs,
        SAVE_SCAN_MAX_DEPTH=RA.SAVE_SCAN_MAX_DEPTH,
        PCEE2_SLOT1_KEY=RA.PCEE2_SLOT1_KEY,
        PCEE2_SLOT2_ENABLE_KEY=RA.PCEE2_SLOT2_ENABLE_KEY)
    for name in ('_pcee2_card_home', '_ps2_option_files', '_ensure_pcee2_card',
                 'get_save_files'):
        setattr(ra, name, types.MethodType(getattr(RA, name), ra))
    return ra


def opts(root, stem):
    f = root / 'config' / 'PCEE2' / f"{stem}.opt"
    return f.read_text() if f.exists() else ''


def main():
    # format_card stores wall-clock timestamps. Keep both real formatter calls
    # in the same fixture instant so the byte equality is stable across a tick.
    with tempfile.TemporaryDirectory() as tmp, patch.object(
            ps2_memcard, 'datetime', types.SimpleNamespace(datetime=CardClock)):
        root = Path(tmp)
        rom = root / 'roms' / 'ps2' / 'Game (USA).iso'
        rom.parent.mkdir(parents=True)
        rom.write_bytes(b'')
        (root / 'saves').mkdir()
        (root / 'states').mkdir()
        system = root / 'bios'
        ra = fake_ra(root, system)
        core = '/cores/pcee2_libretro.so'

        ra._ensure_pcee2_card(str(rom), core)
        card = root / 'saves' / 'ps2' / 'Game (USA).ps2'
        link = system / 'pcsx2' / 'memcards' / 'Game (USA).ps2'
        check('a blank card is made where LRPS2 keeps its own', card.is_file(), True)
        check('the blank card is formatted', card.read_bytes() == ps2_memcard.format_card(), True)
        check('memcards shares the card', link.samefile(card), True)
        o = opts(root, 'Game (USA)')
        check('slot 1 names the card', 'pcsx2_memcard_slot1_file = "Game (USA).ps2"' in o, True)
        check('slot 2 is off', 'pcsx2_memcard_slot2_enable = "disabled"' in o, True)

        # A second launch keeps the existing card and link.
        card.write_bytes(b'saved game')
        ra._ensure_pcee2_card(str(rom), core)
        check('a later launch keeps the card', card.read_bytes(), b'saved game')
        check('and the link', link.samefile(card), True)

        # A link left pointing somewhere else is repointed.
        link.unlink()
        stale = contextlib.nullcontext()
        try:
            link.symlink_to(root / 'elsewhere.ps2')
        except OSError as error:
            if getattr(error, 'winerror', None) != 1314:
                raise
            link.write_bytes(b'stale link fixture')
            real_is_symlink = Path.is_symlink
            # Model a stale symlink without requiring Windows symlink privilege.
            stale = patch.object(Path, 'is_symlink',
                                 lambda p: p == link or real_is_symlink(p))
        with stale:
            ra._ensure_pcee2_card(str(rom), core)
        check('a stale link is repointed', link.samefile(card), True)

        # The user's own card under that name is left alone.
        rom2 = rom.with_name('Other (USA).iso')
        rom2.write_bytes(b'')
        own = system / 'pcsx2' / 'memcards' / 'Other (USA).ps2'
        own.write_bytes(b'mine')
        ra._ensure_pcee2_card(str(rom2), core)
        check("the user's own card is untouched", own.read_bytes(), b'mine')
        check('and no card is made for it', (root / 'saves' / 'ps2' / 'Other (USA).ps2').exists(), False)
        check('and slot 1 is not pointed at it', opts(root, 'Other (USA)'), '')

        # LRPS2 and other cores get none of this.
        rom3 = rom.with_name('Third (USA).iso')
        ra._ensure_pcee2_card(str(rom3), '/cores/pcsx2_libretro.so')
        check('LRPS2 launches make no link', (system / 'pcsx2' / 'memcards' / 'Third (USA).ps2').exists(), False)

    # RetroDECK 0.11: pcsx2/memcards lives inside the saves tree.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        rom = root / 'roms' / 'ps2' / 'Game (USA).iso'
        rom.parent.mkdir(parents=True)
        rom.write_bytes(b'')
        (root / 'states').mkdir()
        memcards = root / 'saves' / 'ps2' / 'pcsx2' / 'memcards'
        memcards.mkdir(parents=True)
        system = root / 'bios'
        (system / 'pcsx2').mkdir(parents=True)
        directory_alias = system / 'pcsx2' / 'memcards'
        directory_link(directory_alias, memcards)
        ra = fake_ra(root, system)
        ra._ensure_pcee2_card(str(rom), '/cores/pcee2_libretro.so')
        found = [e['relative_path'] for e in ra.get_save_files()['saves']]
        check('the card is reported once, under its real path', found, [str(Path('ps2') / 'Game (USA).ps2')])
        remove_directory_link(directory_alias)

    test_unprivileged_hardlinks()

    if FAILURES:
        print(f"\nFAILED: {', '.join(FAILURES)}")
        sys.exit(1)
    print("\nall passed")


def test_unprivileged_hardlinks():
    denied = OSError('Gereken ayricalik istemci tarafindan saglanmiyor')
    denied.winerror = 1314
    with tempfile.TemporaryDirectory() as tmp, \
            patch.object(Path, 'symlink_to', side_effect=denied):
        root = Path(tmp)
        system = root / 'saves' / 'ps2'
        ra = fake_ra(root, system)
        (root / 'states').mkdir()
        rom = root / 'roms' / 'ps2' / 'Game.iso'
        core = '/cores/pcee2_libretro.dll'
        ra._ensure_pcee2_card(str(rom), core)
        card = ra._pcee2_card_home(str(rom))
        link = system / 'pcsx2' / 'memcards' / card.name
        check('unprivileged link is a hard link', not link.is_symlink() and link.samefile(card), True)
        with link.open('r+b') as stream:
            stream.write(b'core progress')
        check('core writes reach the canonical card', card.read_bytes()[:13], b'core progress')
        with sync_core.staged_file(card) as staged:
            staged.write_bytes(b'restored')
        found = [e['relative_path'] for e in ra.get_save_files()['saves']]
        check('a retired hard-link inode is not a second save', found,
              [str(Path('ps2') / 'Game.ps2')])
        ra._ensure_pcee2_card(str(rom), core)
        check('launch rebinds after atomic restore', link.samefile(card), True)
        check('PCEE2 reads the restored card', link.read_bytes(), b'restored')
        card.unlink()
        ra._ensure_pcee2_card(str(rom), core)
        check('missing canonical card recovers existing progress', card.read_bytes(), b'restored')
        check('recovered card shares the link', card.samefile(link), True)
        link.unlink()
        link.write_bytes(b'user replacement')
        ra._ensure_pcee2_card(str(rom), core)
        check('a replaced user card is not claimed by an old receipt',
              link.read_bytes(), b'user replacement')
        check('canonical progress is preserved', card.read_bytes(), b'restored')

        other = card.with_name('Other.ps2')
        bad_link = link.with_name('Other.ps2')
        with patch.object(sync_core.os, 'link', side_effect=OSError('different volume')):
            try:
                sync_core._pcee2_card_link(other, bad_link)
            except OSError as error:
                check('hard-link failure is explicit', str(error), 'different volume')
            else:
                check('hard-link failure is explicit', False, True)
        check('no detached copy is published', bad_link.exists(), False)
        other.unlink()
        access_denied = PermissionError('access denied')
        with patch.object(Path, 'symlink_to', side_effect=access_denied), \
                patch.object(sync_core.os, 'link') as hardlink:
            try:
                sync_core._pcee2_card_link(other, bad_link)
            except PermissionError as error:
                check('non-privilege symlink errors propagate', error is access_denied, True)
            else:
                check('non-privilege symlink errors propagate', False, True)
            check('access denial does not trigger hard-link fallback', hardlink.called, False)


if __name__ == '__main__':
    main()
