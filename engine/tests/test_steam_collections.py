"""A Steam collection per platform for the game shortcuts (#170).

Run with `python3 engine/tests/test_steam_collections.py`.

Against a scratch Steam config dir and library dir:

  * the first game of a platform makes its collection, the next joins it;
  * a collection the user already has under that name is used, whatever the
    case, keeping its games, and is never deleted;
  * a collection Steam fills by a filter is left alone;
  * removing takes the game out, and drops a collection of ours once empty;
    a later add brings the same one back;
  * a collection the user renamed keeps getting the platform's games;
  * no collections file, or a broken one, leaves the shortcut working and the
    file as it was;
  * changes made under a running Steam are repeated until a new Steam has them,
    and then the user's own changes stand.
"""
import json
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from romm_sync_engine import steam_collections as sc  # noqa: E402
from romm_sync_engine import steam_game_shortcuts as sgs  # noqa: E402

FAILURES = []
EXE = '"/opt/Ludo.AppImage"'


def check(label, got, want):
    ok = got == want
    print(f"{'ok  ' if ok else 'FAIL'} {label}: got={got!r} want={want!r}")
    if not ok:
        FAILURES.append(label)


def row(cid, name, added=(), **extra):
    key = f'user-collections.{cid}'
    value = {'id': cid, 'name': name, 'added': list(added), 'removed': [], **extra}
    return [key, {'key': key, 'timestamp': 5, 'version': '9', 'value': json.dumps(value)}]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        config = tmp / 'config'
        cloud = config / 'cloudstorage'
        cloud.mkdir(parents=True)
        sgs.find_steam_config_dir = lambda: config
        sgs.library_dir = lambda: tmp / 'lib'
        sgs.is_steam_running = lambda: False
        f = cloud / 'cloud-storage-namespace-1.json'
        other = cloud / 'cloud-storage-namespace-3.json'

        def write(rows):
            f.write_text(json.dumps(rows))

        def live():
            """{name: added} of the collections Steam would show."""
            out = {}
            for r in json.loads(f.read_text()):
                if r[0].startswith('user-collections.') and not r[1].get('is_deleted'):
                    v = json.loads(r[1]['value'])
                    out[v['name']] = v.get('added')
            return out

        def add(rom, name, platform):
            r = sgs.add_game_shortcut(rom, name, EXE, launch_options=f'--launch={rom}',
                                      platform_name=platform)
            check(f'{name} added', r['success'], True)
            return r['appid'] & 0xFFFFFFFF

        # ── No file: the shortcut works and nothing is made up.
        add(1, 'No Cloud', 'SNES')
        check('no file made', f.exists(), False)
        check('nothing recorded', sgs._load_registry()['collections'], {})
        sgs.remove_game_shortcuts([1])

        # ── A broken file stays as it is.
        f.write_text('{"user-collections." oops')
        add(1, 'Broken', 'SNES')
        check('broken file untouched', f.read_text(), '{"user-collections." oops')
        sgs.remove_game_shortcuts([1])

        # ── Create, join, reuse the user's own.
        (cloud / 'cloud-storage-namespaces.json').write_text('[[3,"0"],[1,"798"]]')
        other.write_text('[["showcases.x",{"key":"showcases.x"}]]')
        base = [['showcase', {'key': 'showcase', 'value': 'é'}],
                row('favorite', 'PlayStation 4', [1]),
                row('uc-mine', 'nintendo ds', [111]),
                row('uc-dyn', 'Wii', [], filterSpec={'nFormatVersion': 2}),
                ['user-collections.uc-none', {'key': 'user-collections.uc-none', 'value':
                    '{"id":"uc-none","name":"GBA"}'}]]
        write(base)
        a = add(1, 'Mario', 'SNES')
        b = add(2, 'Zelda', 'SNES')
        check('one collection for the platform', live()['SNES'], [a, b])
        rec = next(r for r in json.loads(f.read_text()) if r[0].endswith(sc.own_id('SNES')))
        check('record shape', (rec[1]['key'], rec[1]['conflictResolutionMethod'],
              rec[1]['strMethodId'], rec[1]['version'] == str(rec[1]['timestamp'])),
              (rec[0], 'custom', 'union-collections', True))
        d = add(3, 'Kart', 'Nintendo DS')
        check("the user's own is used", live()['nintendo ds'], [111, d])
        g = add(4, 'Advance', 'GBA')
        check('one without lists is used', live()['GBA'], [g])
        w = add(5, 'Tennis', 'Wii')
        check('a filtered one is not', [json.loads(r[1]['value']).get('added') for r in
              json.loads(f.read_text()) if r[0].startswith('user-collections.')
              and json.loads(r[1]['value'])['name'] == 'Wii'], [[], [w]])
        p = add(6, 'Knack', 'PlayStation 4')
        rows = json.loads(f.read_text())
        check("Steam's favourites are not", rows[1], base[1])
        check('other rows and files kept', (rows[0], other.read_text()),
              (base[0], '[["showcases.x",{"key":"showcases.x"}]]'))
        before = f.read_text()
        add(1, 'Mario', 'SNES')
        check('adding again writes nothing', f.read_text(), before)
        check('no temp file left', sorted(x.name for x in cloud.glob('*tmp')), [])

        # ── A new name means a new appid: the old one leaves.
        a2 = add(1, 'Mario World', 'SNES')
        check('new appid replaces the old', sorted(live()['SNES']), sorted([a2, b]))

        # ── Remove.
        sgs.remove_game_shortcuts([1])
        check('taken out', live()['SNES'], [b])
        sgs.forget_games([2, 3, 4, 6])
        check('ours goes when empty', 'SNES' in live(), False)
        check("the user's stays", (live()['nintendo ds'], live()['GBA']), ([111], []))
        check('records gone', set(sgs._load_registry()['collections']), {'5'})
        b = add(2, 'Zelda', 'SNES')
        check('brought back', live()['SNES'], [b])
        check('not twice', sum(r[0].endswith(sc.own_id('SNES')) for r in json.loads(f.read_text())), 1)

        # ── Renamed by the user: still the platform's.
        rows = json.loads(f.read_text())
        for r in rows:
            if r[0].endswith(sc.own_id('SNES')):
                r[1]['value'] = r[1]['value'].replace('"SNES"', '"Super stuff"')
        write(rows)
        a = add(1, 'Mario', 'SNES')
        check('renamed one is used', live()['Super stuff'], [b, a])

        # ── Steam running: it saves its old copy back.
        sgs.is_steam_running = lambda: True
        sgs.steam_started_at = lambda: 1000.0
        stale = f.read_text()
        n = add(7, 'Metroid', 'NES')
        f.write_text(stale)
        check('put back', (sgs.reconcile_desktop_shortcuts(), live()['NES']), (1, [n]))
        check('then idle', sgs.reconcile_desktop_shortcuts(), 0)
        sgs.steam_started_at = lambda: 4e12
        sgs.reconcile_desktop_shortcuts()
        check('settled', sgs.desktop_pending(), {})
        f.write_text(stale)            # the user drops the collection in Steam
        check('their change stands', (sgs.reconcile_desktop_shortcuts(), 'NES' in live()), (0, False))
        n = add(7, 'Metroid', 'NES')
        sgs.steam_started_at = lambda: 1000.0
        stale = f.read_text()
        sgs.remove_game_shortcuts([7])
        check('gone at once', 'NES' in live(), False)
        f.write_text(stale)
        check('gone again', (sgs.reconcile_desktop_shortcuts(), 'NES' in live()), (1, False))

        # ── Two at once, one of them a pending add Steam already wiped.
        x = add(8, 'Contra', 'NES')
        vdf = config / 'shortcuts.vdf'
        kept = [s for s in sgs.SteamVDFHandler.read_shortcuts(vdf) if sgs.shortcut_rom_id(s) != 8]
        sgs.SteamVDFHandler.write_shortcuts(vdf, kept)
        check('there before', live()['NES'], [x])
        sgs.remove_game_shortcuts([1, 8])
        check('both leave', ('NES' in live(), live()['Super stuff']), (False, [b]))
        check('both pending', sorted(sgs.desktop_pending()), [1, 7, 8])

        # ── The old Steam wrote its copy back as it closed: put back once. Then
        #    the user takes the collection away, and that stands.
        x = add(8, 'Contra', 'NES')
        f.write_text(stale.replace('NES', 'Gone'))
        sgs.steam_started_at = lambda: 4e12
        sgs.reconcile_desktop_shortcuts()
        check('put back for the new Steam', live().get('NES'), [x])
        check('still watched', 8 in sgs.desktop_pending(), True)
        f.write_text('[]')
        sgs.reconcile_desktop_shortcuts()
        check('but only once', ('NES' in live(), 8 in sgs.desktop_pending()), (False, False))

        # ── The user deleted the shortcut in Steam, then the game in Ludo.
        sgs.is_steam_running = lambda: False
        add(9, 'Kirby', 'GB')
        sgs.SteamVDFHandler.write_shortcuts(vdf, [
            s for s in sgs.SteamVDFHandler.read_shortcuts(vdf) if sgs.shortcut_rom_id(s) != 9])
        check('collection still there', 'GB' in live(), True)
        sgs.remove_game_shortcuts([9])
        check('no dead collection', ('GB' in live(), '9' in sgs._load_registry()['collections']),
              (False, False))

        # ── Removed under a running Steam, then removed again (game deleted).
        sgs.is_steam_running = lambda: True
        sgs.steam_started_at = lambda: 1000.0
        add(9, 'Kirby', 'GB')
        old_vdf, old_cloud = vdf.read_bytes(), f.read_text()
        sgs.remove_game_shortcuts([9])
        sgs.remove_game_shortcuts([9])
        vdf.write_bytes(old_vdf)       # Steam saves its old lists back
        f.write_text(old_cloud)
        sgs.reconcile_desktop_shortcuts()
        check('stays removed', ('GB' in live(), sgs.find_game_shortcut(
            sgs.SteamVDFHandler.read_shortcuts(vdf), 9)[0]), (False, None))

        # ── Many at once: none overwrites another.
        sgs.is_steam_running = lambda: False
        threads = [threading.Thread(target=sgs.add_game_shortcut, args=(i, f'G{i}', EXE),
                                    kwargs={'platform_name': 'Many'}) for i in range(100, 112)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        ids = {sgs.shortcut_rom_id(s) for s in sgs.SteamVDFHandler.read_shortcuts(vdf)}
        check('every shortcut kept', set(range(100, 112)) <= ids, True)
        check('every one collected', len(live()['Many']), 12)

    if FAILURES:
        print(f"\n{len(FAILURES)} FAILED: {FAILURES}")
        return 1
    print("\nall ok")
    return 0


if __name__ == '__main__':
    sys.exit(main())
