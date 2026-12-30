"""PS3 packages: what a .pkg says, which belong to a game, and installing them.

RPCS3 itself is played by a stand-in that follows its rules: a folder in the
order of its names, an update only over the version it asks for, never a file
of a DLC over an update's PARAM.SFO, and an exit code that says nothing.

Run with `python3 engine/tests/test_ps3_packages.py`.
"""
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from romm_sync_engine import ps3_games, ps3_install as pi, ps3_packages as pp  # noqa: E402
from romm_sync_engine.process_lock import ProcessLock  # noqa: E402
import test_ps3_link as links  # noqa: E402
from test_ps3_saves import param_sfo  # noqa: E402

check, write, tree, FAILURES = links.check, links.write, links.tree, links.FAILURES
T = 'BCES00569'
RAP = b'0123456789abcdef'


def pkg(name, files, version='', needs='', content=4, drm=3, title=T, platform=1, folder=''):
    """A package as the real ones start, with its files in clear."""
    bcd = lambda v: bytes.fromhex(v.replace('.', ''))   # noqa: E731
    meta = [(1, struct.pack('>I', drm)), (2, struct.pack('>I', content)),
            (3, struct.pack('>I', 0x85a if version else 0x8)),
            (8, b'\x85\0\0\0\0\0' + (bcd(version) if version else b'\0\0'))]
    if needs:
        meta.append((11, bcd(needs) + b'\0' * 6))
    if folder:
        meta.append((10, b'\0' * 8 + folder.encode() + b'\0'))
    table = b''.join(struct.pack('>II', k, len(v)) + v for k, v in meta)
    if version:
        files = {**files, 'PARAM.SFO': param_sfo(APP_VER=version, TITLE_ID=title).decode('latin1')}
    body = json.dumps(files).encode()
    head = bytearray(0x100)
    struct.pack_into('>4sHHII', head, 0, b'\x7fPKG', 0x8000, platform, 0x100, len(meta))
    struct.pack_into('>Q', head, 0x18, len(head) + len(table) + len(body))
    head[0x30:0x54] = f'EP9001-{title}_00-{name:0<16}'.encode()
    return bytes(head) + table + body


def rpcs3(fails=()):
    """(run, commands): a stand-in for RPCS3 --headless --installpkg <folder>."""
    commands = []

    def run(cmd, **kw):
        commands.append(cmd)
        env = dict(a.split('=', 1) for a in cmd if re.match(r'XDG_\w+=', a))
        drive = Path(env['XDG_CONFIG_HOME']) / 'rpcs3/dev_hdd0'
        said = ''
        for f in sorted(Path(cmd[-1]).iterdir()):
            if f.suffix != '.pkg':
                write(drive / 'home/00000001/exdata' / f.name, f.read_bytes())
                continue
            p = pp.parse_header(f.read_bytes(), f.stat().st_size, f)
            folder = (drive / 'home/00000001/exdata' if p.kind == 'licence'
                      else drive / 'game' / p.folder)
            here = ps3_games.read_sfo(folder / 'PARAM.SFO').get('APP_VER', '')
            if p.needs and p.needs != here or p.content_id[20:].strip('0') in fails:
                break
            raw = f.read_bytes()
            for name, data in json.loads(raw[raw.index(b'{'):]).items():
                if not (name == 'PARAM.SFO' and p.kind != 'update' and here):
                    write(folder / name, data.encode('latin1'))
            said += f'GUI: Successfully installed {f} (title_id={p.title_id}).\n'
        write(Path(env['XDG_CACHE_HOME']) / 'rpcs3/RPCS3.log', said.encode())
        return subprocess.CompletedProcess(cmd, 134)
    return run, commands


def why(call):
    try:
        call()
    except pp.PackageError as e:
        return e.why
    return ''


def game(root):
    """A disc dump with three updates and three DLC, one of them zipped."""
    write(root / 'PS3_GAME/PARAM.SFO', b'x')
    write(root / 'PS3_GAME/INSDIR/DATA000.PKG', pkg('INSIDE', {'a': '1'}, '02.07'))
    # Names say nothing of the order.
    write(root / 'update/z first.pkg', pkg('UP', {'eboot': '105', 'old': 'x'}, '01.05'))
    write(root / 'update/b.pkg', pkg('UP', {'eboot': '106'}, '01.06', '01.05'))
    write(root / 'update/a [02.00].pkg', pkg('UP', {'eboot': '200'}, '02.00', '01.06'))
    write(root / 'dlc/Car/Car.pkg', pkg('CAR', {'USRDIR/car': 'c'}, drm=2))
    write(root / 'dlc/Car/Car.rap', RAP)
    write(root / 'dlc/Free/free.pkg', pkg('FREE', {'USRDIR/free': 'f'}))
    (root / 'dlc/Pack').mkdir(parents=True)
    with zipfile.ZipFile(root / 'dlc/Pack/pack.zip', 'w') as z:
        z.writestr('deep/er/Track.pkg', pkg('TRACK', {'USRDIR/track': 't'}, drm=2))
        z.writestr('deep/er/whatever.rap', RAP)
        z.writestr('../escape.rap', RAP)
        z.writestr('readme.txt', 'hello')


def reading(tmp):
    root = tmp / 'reading'
    game(root)
    found = pp.scan(root, T, tmp)
    check('updates by version, not by name', [(u.version, u.needs) for u in found['updates']],
          [('01.05', ''), ('01.06', '01.05'), ('02.00', '01.06')])
    check("DLC, with their licences; the disc's own package is none",
          [(d.file_name, d.licensed, Path(d.licence).name) for d in found['dlc']],
          [('Car.pkg', True, 'Car.rap'), ('free.pkg', False, ''), ('Track.pkg', True, 'whatever.rap')])
    check('nothing wrong', found['problems'], [])
    check('the chain to a version', [u.version for u in pp.chain(found['updates'], '01.06')],
          ['01.05', '01.06'])
    check('as released', pp.chain(found['updates'], ''), [])
    check('the newest that can be had', [pp.newest(u) for u in (
        found['updates'], [found['updates'][0], found['updates'][2]], [])], ['02.00', '01.05', ''])
    try:
        pp.chain([found['updates'][0], found['updates'][2]], '02.00')
        check('a missing link', 'installed', 'refused')
    except pp.PackageError as e:
        check('a missing link is named', (e.why, e.details), ('missing', {'version': '01.06'}))

    whole = pkg('UP', {'a': 'b' * 99}, '01.07')
    for name, data in {'empty': b'', 'text': b'hello' * 99, 'cut': whole[:-20],
                       'psp': pkg('PSP', {}, platform=2),
                       'other': pkg('X', {}, '01.00', title='BCUS00001')}.items():
        write(root / f'update/{name}.pkg', data)
    write(root / 'dlc/broken.zip', b'not a zip')
    found = pp.scan(root, T, tmp)
    check('what is wrong is said', {p['file_name']: p['why'] for p in found['problems']},
          {'empty.pkg': 'empty', 'text.pkg': 'invalid', 'cut.pkg': 'truncated',
           'psp.pkg': 'platform', 'other.pkg': 'other-game', 'broken.zip': 'archive'})
    check('...and the rest still read', len(found['updates']), 3)
    check('the version in a name as Sony gives it', [pp.version_in_name(n) for n in (
        'update/UP4433-BLUS31426_00-MINECRAFTPS30363-A0184-V0100-PE.pkg',
        'EP0001-BLES00001_00-GAME-A01-V0100.pkg')], ['01.84', ''])
    check('a version in a file name', [pp.version_in_name(n) for n in (
        'GT5 (PAL)_[BCES00569]_02.17.pkg', 'G [v01.05].pkg', 'G 1.05.pkg', 'x.pkg')],
        ['02.17', '01.05', '', ''])

    psn = tmp / 'psn'
    write(psn / 'Game.pkg', pkg('GAME', {'USRDIR/EBOOT.BIN': 'e'}, content=5, drm=2, title='NPEB00001'))
    write(psn / 'x.rap', RAP)
    write(psn / 'update/u.pkg', pkg('GAME', {}, '01.01', title='NPEB00001'))
    found = pp.scan(psn, '', tmp)
    check('a game that is a package', (found['title_id'], found['game'].file_name,
                                       bool(found['game'].licence), len(found['updates'])),
          ('NPEB00001', 'Game.pkg', True, 1))


def installing(tmp):
    root, drive, rec = tmp / 'G', tmp / 'sd/real', tmp / 'rec'
    game(root)
    linked = tmp / 'dev_hdd0'
    drive.mkdir(parents=True)
    linked.symlink_to(drive)
    found = pp.scan(root, T, tmp)
    car, free, track = found['dlc']
    run, commands = rpcs3()
    folder = drive / 'game' / T

    def put(version, dlc=(), run=run, **kw):
        kw.setdefault('running', lambda: False)
        pi.install('/a/rpcs3.AppImage', linked, T,
                   [*pp.chain(found['updates'], version), *dlc], rec, run=run, **kw)

    def files():
        return {n: d.decode() for n, d in tree(folder).items() if n != 'PARAM.SFO'}
    seen = []
    put('02.00', [car, track], progress=seen.append)
    check('all in one go', len(commands), 1)
    check('installed, through a linked drive',
          (pi.installed(rec, linked, T), files()),
          ({'version': '02.00', 'update': '02.00', 'dlc': [car.content_id, track.content_id],
            'managed': True},
           {'eboot': '200', 'old': 'x', 'USRDIR/car': 'c', 'USRDIR/track': 't'}))
    ex = drive / 'home/00000001/exdata'
    check('licences under the name RPCS3 looks for', sorted(p.name for p in ex.iterdir()),
          [f'{car.content_id}.rap', f'{track.content_id}.rap'])
    check('nothing left beside the drive', sorted(p.name for p in drive.parent.iterdir()), ['real'])
    check('progress', (seen[0], seen[-1]), (0, 100))

    write(folder / 'USRDIR/written by the game', b'mine')
    write(ex / 'theirs.rap', RAP)
    put('01.05', [free])
    check('an older version, another DLC, and what the game wrote stays', files(),
          {'eboot': '105', 'old': 'x', 'USRDIR/free': 'f', 'USRDIR/written by the game': 'mine'})
    check('licences of DLC taken out go, others stay', [p.name for p in ex.iterdir()], ['theirs.rap'])

    before = tree(drive)
    check('RPCS3 fails: as it was',
          (why(lambda: put('02.00', [car], run=rpcs3(['CAR'])[0])), tree(drive)), ('failed', before))

    def dies(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 1)
    check('RPCS3 never ends: as it was', (why(lambda: put('02.00', run=dies)), tree(drive)),
          ('failed', before))
    check('not while a game runs', why(lambda: put('02.00', running=lambda: True)), 'running')
    lost = pp.replace(track, licence='')
    check('a DLC without its licence', why(lambda: put('02.00', [lost])), 'licence')
    write(ex / f'{track.content_id}.rap', RAP)
    check('...unless RPCS3 has it already', why(lambda: put('02.00', [lost])), '')
    real, pi.shutil.disk_usage = pi.shutil.disk_usage, lambda p: type('U', (), {'free': 10})
    check('no room', why(lambda: put('01.05')), 'space')
    pi.shutil.disk_usage = real

    # The power goes between the two renames.
    rename, moves = os.rename, []

    def cut(a, b):
        if Path(b) == folder and '.ludo-ps3-install/old' not in str(a):
            raise KeyboardInterrupt
        moves.append(b)
        rename(a, b)
    recover, pi.ps3_link.put_back = pi.ps3_link.put_back, lambda d: None
    pi.os.rename = cut
    try:
        put('01.05')
    except KeyboardInterrupt:
        pass
    pi.os.rename, pi.ps3_link.put_back = rename, recover
    check('cut short: the game folder is away', folder.exists(), False)
    pi.recover(linked, rec)
    check('...and put back', files().get('eboot'), '200')

    put('')
    check('as released: only what the game wrote is left',
          (files(), pi.manifest(rec, linked, T)['files']), ({'USRDIR/written by the game': 'mine'}, []))
    check('...which is a choice, to be kept', pi.untouched(rec, linked, T), False)
    sfo = Path(linked) / 'game' / T / 'PARAM.SFO'
    write(sfo, param_sfo(APP_VER='01.06', TITLE_ID=T))
    check('...and a version the user installs after it is theirs',
          pi.installed(rec, linked, T)['managed'], False)
    sfo.unlink()
    check('a folder of the game\'s own is no version put there by hand',
          pi.installed(rec, linked, T), {'version': '', 'update': '', 'dlc': [], 'managed': True})
    put('01.06')
    check('...and is added to', files().get('USRDIR/written by the game'), 'mine')
    pi.remove_own(linked, T, rec, running=lambda: False)
    check('the game deleted: Ludo\'s files go with it, and the choice',
          ('eboot' in files(), pi.untouched(rec, linked, T)), (False, True))


def by_hand(tmp):
    """A version the user had installed without Ludo."""
    root, drive, rec = tmp / 'G2', tmp / 'hand/dev_hdd0', tmp / 'rec2'
    game(root)
    found = pp.scan(root, T, tmp)
    folder = drive / 'game' / T
    write(folder / 'PARAM.SFO', param_sfo(APP_VER='01.06', TITLE_ID=T))
    write(folder / 'eboot', b'106 by hand')
    write(folder / 'saved', b'by the game')
    before = tree(drive)

    def put(version, **kw):
        pi.install('/a/r', drive, T, pp.chain(found['updates'], version), rec,
                   run=rpcs3()[0], running=lambda: False, **kw)
    check('shown as it is', pi.installed(rec, drive, T),
          {'version': '01.06', 'update': '01.06', 'dlc': [], 'managed': False})
    check('not replaced unasked', (why(lambda: put('02.00')), tree(drive)), ('foreign', before))
    pi.remove_own(drive, T, rec, running=lambda: False)
    check('nor taken out with the game', tree(drive), before)
    put('02.00', replace_foreign=True)
    kept = drive.parent / pi.ps3_link.KEPT / T
    check('replaced when asked, and kept', {f'game/{T}/{n}': d for n, d in tree(kept).items()}, before)
    check('what the game wrote is there too', (folder / 'saved').read_bytes(), b'by the game')
    write(folder / 'saved', b'played on')
    check('...as a file of its own', (kept / 'saved').read_bytes(), b'by the game')
    # A second time, stopped at each point of the swap: theirs is never lost.
    write(folder / 'PARAM.SFO', param_sfo(APP_VER='02.10', TITLE_ID=T))
    write(folder / 'eboot', b'210 by hand')
    pi._manifest_path(rec, drive, T).unlink()
    before, rename = tree(folder), os.rename

    def all_kept():
        return [d for d in (tree(p) for p in kept.parent.iterdir()) if d == before]

    def fails(a, b):
        if Path(b) == folder and 'config/rpcs3' in str(a):
            raise OSError('disk')
        rename(a, b)
    pi.os.rename = fails
    check('the swap fails: said', why(lambda: put('02.00', replace_foreign=True)), 'failed')
    pi.os.rename = rename
    check('...and theirs is back', (tree(folder), all_kept()), (before, []))

    recover, pi.ps3_link.put_back = pi.ps3_link.put_back, lambda d: None
    pi.os.rename = fails
    why(lambda: put('02.00', replace_foreign=True))
    pi.os.rename, pi.ps3_link.put_back = rename, recover
    check('cut between the two renames: it is away', folder.exists(), False)
    pi.os.rename = lambda a, b: (_ for _ in ()).throw(OSError('disk'))
    pi.recover(drive, rec)
    pi.os.rename = rename
    check('a disk error then: it waits', folder.exists(), False)
    pi.recover(drive, rec)
    check('...and put back', tree(folder), before)

    write_manifest, pi._write_manifest = pi._write_manifest, lambda *a: (_ for _ in ()).throw(OSError('cut'))
    why(lambda: put('02.00', replace_foreign=True))
    pi._write_manifest = write_manifest
    pi.recover(drive, rec)
    check('cut right after: theirs is kept, the new one is not taken for Ludo\'s',
          (len(all_kept()), pi.installed(rec, drive, T)['managed']), (1, False))
    # Another drive is not the one the manifest is about.
    check('a manifest is for one drive', pi.manifest(rec, tmp / 'else', T), {})


def commands(tmp):
    """The command, for a flatpak and for an AppImage with a portable folder."""
    root = tmp / 'G3'
    game(root)
    found = pp.scan(root, T, tmp)
    run, ran = rpcs3()
    kw = {'run': run, 'running': lambda: False}
    drive = tmp / 'cmd/dev_hdd0'
    pi.install('flatpak:net.rpcs3.RPCS3', drive, T, found['updates'][:1], tmp / 'r3', **kw)
    work = next(a[len('XDG_CONFIG_HOME='):-len('/config')] for a in ran[-1] if a.startswith('XDG_CONFIG'))
    check('a folder of its own beside the drive', Path(work).parent, drive.parent / '.ludo-ps3-install')
    check('a flatpak sees the files, gets its folders from inside and leaves no core dump', ran[-1], [
        'sh', '-c', 'ulimit -c 0; exec "$@"', 'sh',
        'flatpak', 'run', '--command=env', f'--filesystem={work}', f'--filesystem={root}/update:ro',
        'net.rpcs3.RPCS3', f'XDG_CONFIG_HOME={work}/config', f'XDG_CACHE_HOME={work}/cache',
        'rpcs3', '--headless', '--installpkg', f'{work}/in'])
    app = tmp / 'apps/rpcs3.AppImage'
    write(app, b'\x7fELF\0\0\0\0AI\x02')
    (app.parent / 'portable').mkdir()
    pi.install(app, drive, T, found['updates'][:1], tmp / 'r3', **kw)
    check('a portable AppImage runs from where there is no portable folder',
          [Path(a).parent.parent for a in ran[-1] if a.endswith('.AppImage')], [Path(work).parent])
    write(app, b'\x7fELF')
    check('a portable build that is none', why(lambda: pi.install(
        app, drive, T, found['updates'][:1], tmp / 'r3', **kw)), 'portable')


def while_it_runs(tmp):
    """What can change during the time RPCS3 takes."""
    root, drive, rec = tmp / 'G4', tmp / 'long/dev_hdd0', tmp / 'rec4'
    game(root)
    found, folder = pp.scan(root, T, tmp), drive / 'game' / T
    real = rpcs3()[0]

    def put(during, **kw):
        def run(cmd, **k):
            during()
            return real(cmd, **k)
        kw.setdefault('running', lambda: False)
        return why(lambda: pi.install('/a/r', drive, T, found['updates'][:1], rec, run=run, **kw))
    free = []

    def others():
        t = threading.Thread(target=lambda: free.append(pi.ps3_link.LOCK.acquire(timeout=5)
                                                        and not pi.ps3_link.LOCK.release()))
        t.start()
        t.join()
        free.append(why(lambda: pi.install('/a/r', drive, T, [], rec, running=lambda: False)))
        pi.recover(drive, rec)
        # Another Ludo on this machine has the file lock only.
        free.append(ProcessLock(pi.lock_file(rec)).acquire())
    check('it installs', put(others), '')
    check('save sync goes on, a second install and a tidy-up wait', free, [True, 'busy', False])
    on = []
    check('a game started meanwhile is left alone',
          (put(lambda: on.append(1), running=lambda: bool(on)), folder.exists()), ('running', True))
    pi.install('/a/r', drive, T, [], rec, running=lambda: False)

    def by_user():
        write(folder / 'PARAM.SFO', param_sfo(APP_VER='01.05', TITLE_ID=T))
    check('so is what the user installs meanwhile', (put(by_user), len(tree(folder))), ('foreign', 1))

    def relinked():
        drive.rename(tmp / 'long/elsewhere')
        drive.symlink_to(tmp / 'long/elsewhere')
    check('a drive linked meanwhile', put(relinked, replace_foreign=True), 'failed')


def damaged(tmp):
    """A package whose first bytes are fine, in an archive that isn't."""
    path = tmp / 'bad/dlc/x.zip'
    path.parent.mkdir(parents=True)
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('x.pkg', pkg('CAR', {'car': 'c' * 200000}))
    raw = bytearray(path.read_bytes())
    raw[150000] ^= 1
    path.write_bytes(raw)
    found = pp.scan(tmp / 'bad', T, tmp)
    check('it reads', len(found['dlc']), 1)
    check('...and is refused', why(lambda: pi.install(
        '/a/r', tmp / 'bad_drive', T, found['dlc'], tmp / 'r5', run=rpcs3()[0],
        running=lambda: False)), 'archive')


def licences(tmp):
    """Whose licence it is, and a better one."""
    alone = tmp / 'ps3'
    write(alone / 'A.pkg', pkg('A', {'USRDIR/EBOOT.BIN': 'e'}, content=5, drm=2, title='NPEB00001'))
    write(alone / 'Other game.rap', RAP)
    check("a lone file doesn't take another game's", pp.scan(alone / 'A.pkg', '', tmp)['game'].licence, '')
    root, drive, rec = tmp / 'lic', tmp / 'lic_drive/dev_hdd0', tmp / 'r6'
    write(root / 'dlc/Car.pkg', pkg('CAR', {'car': 'c'}, drm=2))

    def put(raw):
        write(root / 'dlc/Car.rap', raw)
        found = pp.scan(root, T, tmp)['dlc']
        pi.install('/a/r', drive, T, found, rec, run=rpcs3()[0], running=lambda: False)
        return (drive / f'home/00000001/exdata/{found[0].content_id}.rap').read_bytes()
    check('a wrong one is replaced by the right one', (put(b'x' * 16), put(RAP)), (b'x' * 16, RAP))
    check('only DLC: no update is chosen', pi.installed(rec, drive, T)['update'], '')
    new = tmp / 'lic_new/dev_hdd0'
    new.parent.mkdir()
    drive.rename(new)
    pi.moved(rec, T, drive, new)
    check('the drives were joined: still Ludo\'s', pi.manifest(rec, new, T)['files'], ['car'])


def licence_packages(tmp):
    """A full game unlock: a package that holds licences, and needs none."""
    root, drive, rec = tmp / 'unl', tmp / 'unl_drive/dev_hdd0', tmp / 'r7'
    ex, theirs = drive / 'home/00000001/exdata', f'EP9001-{T}_00-UNLOCKKEY0000000.edat'
    write(root / 'dlc/Full.pkg', pkg('FULL', {theirs: 'key', 'README': 'x'}, content=11, drm=2))
    write(root / 'dlc/Car.pkg', pkg('CAR', {'car': 'c'}, drm=2))
    found = pp.scan(root, T, tmp)['dlc']
    check('a licence package needs no licence, a DLC still does',
          [(p.file_name, p.kind, p.licensed) for p in found],
          [('Car.pkg', 'dlc', True), ('Full.pkg', 'licence', False)])
    write(root / 'dlc/any name.rap', RAP)
    car, full = pp.scan(root, T, tmp)['dlc']
    check("a lone .rap is the DLC's, not the licence package's",
          (Path(car.licence).name, full.licence), ('any name.rap', ''))
    run, commands = rpcs3()

    def put(*packages, title=T, to=drive, run=run):
        pi.install('/a/r', to, title, packages, rec, run=run, running=lambda: False)

    def names():
        return sorted(p.name for p in ex.iterdir()) if ex.is_dir() else []
    check('one that brings no licence is said to have failed', why(lambda: put(
        full, run=lambda cmd, **kw: (run(cmd, **kw), shutil.rmtree(
            next(Path(cmd[-1]).parent.rglob('exdata'))))[0])), 'failed')
    check('...and leaves nothing', (names(), pi.installed(rec, drive, T)), ([], None))
    put(full)
    check('its licence is with the others, and only that', names(), [theirs])
    check('it is known as installed, with no game folder', (
        pi.installed(rec, drive, T)['dlc'], (drive / 'game' / T).exists(),
        pi.untouched(rec, drive, T)), ([full.content_id], False, False))
    write(ex / 'mine.edat', b'by hand')
    put(full, car)
    rap = f'{car.content_id}.rap'
    check('with a DLC', (names(), (drive / 'game' / T / 'car').read_bytes()),
          (sorted([theirs, rap, 'mine.edat']), b'c'))
    (ex / theirs).unlink()
    put(full, car)
    check('one deleted since is put back', (ex / theirs).is_file(), True)
    put(full, title='BCUS00001')
    put(car)
    check('one another title has too stays', names(), sorted([theirs, rap, 'mine.edat']))
    put(car, title='BCUS00001')
    check('...and goes with the last', names(), sorted([rap, 'mine.edat']))

    put(title='BCUS00001')
    put(full, car)
    n = len(commands)
    new = tmp / 'unl_new/dev_hdd0'
    new.parent.mkdir()
    drive.rename(new)
    pi.moved(rec, T, drive, new)
    pi.moved(rec, '', drive, new, True)
    check('the drives were joined: still known', sorted(pi.installed(rec, new, T)['dlc']),
          sorted([car.content_id, full.content_id]))
    ex = new / 'home/00000001/exdata'
    pi.remove_own(new, T, rec, running=lambda: False)
    check('the game deleted: only the user\'s own stays', (names(), len(commands) - n),
          (['mine.edat'], 0))
    write(ex / theirs, b'by hand')
    put(full, to=new)
    pi.remove_own(new, T, rec, running=lambda: False)
    check('one the user had is neither replaced nor taken', (ex / theirs).read_bytes(), b'by hand')


def one_of_two(tmp):
    """What is known of a title two drives had, once its folders are one."""
    ours = {'core': pi._manifest(['a', 'core'], ['C.rap'], ['CORE'], '02.17'),
            'own': pi._manifest(['a', 'own'], ['O.rap'], ['OWN'], '01.05')}

    def after(won, *known):
        rec = Path(tempfile.mkdtemp(dir=tmp))
        for side in known:
            pi._write_manifest(rec, tmp / side, T, ours[side])
        for _again in range(2):     # cut short, it is told twice
            pi.moved(rec, T, tmp / 'core', tmp / 'own', won)
        return pi.manifest(rec, tmp / 'own', T)
    both = {'files': ['a', 'core', 'own']}
    got = after(True, 'core', 'own')
    check('the newer version, with the DLC of both',
          (got['files'], got['update'], sorted(got['dlc']), sorted(got['licences'])),
          (both['files'], '02.17', ['CORE', 'OWN'], ['C.rap', 'O.rap']))
    got = after(False, 'core', 'own')
    check('...also when it was here', (got['files'], got['update'], sorted(got['dlc'])),
          (both['files'], '01.05', ['CORE', 'OWN']))
    check("one not Ludo's took the place of one deleted here", after(None, 'own'), {})
    check("one not Ludo's won: nothing is claimed of it", after(True, 'own'), {})
    check('...nor when it was here', after(False, 'core'), {})
    check("Ludo's won over one that isn't", (after(True, 'core'), after(False, 'own')),
          (ours['core'], ours['own']))


def kept_and_not(tmp):
    """What an install keeps of the one before."""
    root, drive, rec = tmp / 'keep', tmp / 'keep_drive/dev_hdd0', tmp / 'r7'
    game(root)

    def put(version, wanted=(), run=None):
        found = pp.scan(root, T, tmp)
        pi.install('/a/r', drive, T, [*pp.chain(found['updates'], version),
                                      *(d for d in found['dlc'] if d.file_name in wanted)],
                   rec, run=run or rpcs3()[0], running=lambda: False, replace_foreign=True)
    folder, ex = drive / 'game' / T, drive / 'home/00000001/exdata'
    put('01.05', ['Car.pkg'])
    (root / 'dlc/Car/Car.rap').unlink()
    put('01.06', ['Car.pkg'])
    check('its licence file deleted since: the licence stays', len(list(ex.iterdir())), 1)
    put('01.06')
    check('...and goes with the DLC', list(ex.iterdir()), [])

    # Cut right after the swap.
    write(root / 'dlc/Car/Car.rap', RAP)
    swap = pi._swap

    def cut(*a):
        swap(*a)
        raise KeyboardInterrupt
    pi._swap = cut
    try:
        put('01.05', ['Car.pkg'])
    except KeyboardInterrupt:
        pass
    pi._swap = swap
    known = pi.manifest(rec, drive, T)
    check('cut after the swap: the DLC has its licence, and both are known as Ludo\'s',
          (len(list(ex.iterdir())), len(known['licences']), 'USRDIR/car' in known['files']), (1, 1, True))

    # As released, by choice; then a newer version by hand; then an older one.
    put('')
    write(folder / 'PARAM.SFO', param_sfo(APP_VER='02.00', TITLE_ID=T))
    write(folder / 'only in 02.00', b'x')
    put('01.05')
    check('going back from a version put there by hand: none of its files',
          (folder / 'only in 02.00').exists(), False)


def other_disks(tmp):
    """The title folders on another disk than the drive's parent."""
    try:
        far = Path(tempfile.mkdtemp(dir='/dev/shm'))
    except OSError:
        return print('skip another disk: no /dev/shm')
    try:
        if far.stat().st_dev == tmp.stat().st_dev:
            return print('skip another disk: /dev/shm is none')
        root, drive, rec = tmp / 'far', tmp / 'far_drive/dev_hdd0', tmp / 'r8'
        game(root)
        drive.mkdir(parents=True)
        (far / 'game').mkdir()
        (drive / 'game').symlink_to(far / 'game')
        found = pp.scan(root, T, tmp)
        # A container's /dev/shm can be smaller than the room Ludo asks for.
        real, pi.shutil.disk_usage = pi.shutil.disk_usage, lambda p: type('U', (), {'free': 1 << 40})
        try:
            for version in ('01.05', '01.06'):
                pi.install('/a/r', drive, T, pp.chain(found['updates'], version), rec,
                           run=rpcs3()[0], running=lambda: False)
        finally:
            pi.shutil.disk_usage = real
        check('games on another disk', pi.installed(rec, drive, T)['version'], '01.06')
        check('...and nothing left there', [p.name for p in far.iterdir()], ['game'])
    finally:
        shutil.rmtree(far)


def archives(tmp):
    """The disc's own packages in an archive, and two archives read at once."""
    zipped = tmp / 'whole.zip'
    with zipfile.ZipFile(zipped, 'w') as z:
        z.writestr('G/PS3_GAME/INSDIR/DATA000.PKG', pkg('INSIDE', {'a': '1'}, content=5))
        z.writestr('G/dlc/Free.pkg', pkg('FREE', {'f': '1'}))
    found = pp.scan(zipped, T, tmp)
    check("a zipped disc's own package is no add-on", [d.file_name for d in found['dlc']], ['Free.pkg'])

    from romm_sync_engine import sync_core
    real, both, fails = sync_core._extract_archive, threading.Barrier(2, timeout=10), [False]

    def extract(archive, out, *a):
        if fails[0]:
            return False
        write(out / f'{archive.stem}.pkg', pkg(archive.stem, {archive.stem: '1'}))
        both.wait()         # both are unpacked before either is read
        return True
    sync_core._extract_archive = extract
    seen = {}
    try:
        for name in ('ONE', 'TWO'):
            write(tmp / f'at_once/{name}/dlc/{name}.7z', b'7z')
        threads = [threading.Thread(target=lambda n=n: seen.update(
            {n: [d.file_name for d in pp.scan(tmp / 'at_once' / n, T, tmp)['dlc']]})) for n in ('ONE', 'TWO')]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        check('two at once: each its own', seen, {'ONE': ['ONE.pkg'], 'TWO': ['TWO.pkg']})
        write(tmp / 'later/dlc/ONE.7z', b'7z')
        fails[0], both = True, threading.Barrier(1)
        first = pp.scan(tmp / 'later', T, tmp)
        fails[0] = False
        check('a failure that passes is not remembered',
              ([p['why'] for p in first['problems']], len(pp.scan(tmp / 'later', T, tmp)['dlc'])),
              (['archive'], 1))
    finally:
        sync_core._extract_archive = real


def unwritable(tmp):
    """Looking for a cut install must not stop a launch."""
    real, pi.ps3_link.ProcessLock.acquire = pi.ps3_link.ProcessLock.acquire, \
        lambda self: (_ for _ in ()).throw(PermissionError('no'))
    try:
        check('no lock file: said in the log only', pi.recover(tmp / 'dev_hdd0', tmp / 'r9'), None)
    finally:
        pi.ps3_link.ProcessLock.acquire = real


def two_editions(tmp):
    """A PSN game with its disc version's DLC (LittleBigPlanet), beside the disc."""
    N, D = 'NPUA80662', 'BCUS98245'
    psn, disc = tmp / 'ed/psn', tmp / 'ed/disc'
    drive, rec, ex = tmp / 'ed/dev_hdd0', tmp / 'ed/rec', tmp / 'ed/dev_hdd0/home/00000001/exdata'
    sfo = param_sfo(APP_VER='01.00', TITLE_ID=D).decode('latin1')
    write(psn / 'Game.pkg', pkg('GAME', {'USRDIR/EBOOT.BIN': 'e'}, content=5, title=N))
    write(psn / 'update/u.pkg', pkg('GAME', {'up': '1'}, '01.10', title=N))
    write(psn / 'update/theirs.pkg', pkg('GAME', {}, '01.33', title=D))
    write(psn / 'loose.pkg', pkg('LOOSE', {}, title=D))
    kits = {n: pkg(n, {f'USRDIR/{n}': n, 'PARAM.SFO': sfo}, drm=2, title=D, folder=f)
            for n, f in (('KIT', ''), ('MOVE', D), ('FAR', 'BCUS98148DLC0'))}
    for n, data in kits.items():
        write(psn / f'DLC/{n}/{n}.pkg', data)
        write(psn / f'DLC/{n}/{n}.rap', RAP)
        write(disc / f'dlc/{n}/{n}.pkg', data)
        write(disc / f'dlc/{n}/{n}.rap', RAP)
    write(psn / 'DLC/a game.pkg', pkg('A', {}, content=5, title=D))
    write(disc / 'update/u.pkg', pkg('UP', {'eboot': '133', 'USRDIR/KIT': 'KIT'}, '01.33', title=D))
    here = pp.scan(psn, '', tmp)
    check('DLC of the other edition: only from the dlc folder, and no update',
          (here['title_id'], here['game'].file_name, [(d.file_name, d.title_id) for d in here['dlc']],
           sorted(p['file_name'] for p in here['problems'])),
          (N, 'Game.pkg', [('a game.pkg', D), ('FAR.pkg', D), ('KIT.pkg', D), ('MOVE.pkg', D)],
           ['loose.pkg', 'theirs.pkg']))
    write(psn / 'DLC/bad.pkg', pkg('BAD', {}, title=D, folder='../../x'))
    check('a folder outside is refused', [p['why'] for p in pp.scan(psn, '', tmp)['problems']
                                          if p['file_name'] == 'bad.pkg'], ['invalid'])
    _game, far, kit, move = here['dlc']
    base = [here['game'], *here['updates']]
    theirs = pp.scan(disc, D, tmp)
    dfar, dkit, dmove = theirs['dlc']
    run, commands = rpcs3()

    def put(title, packages, **kw):
        pi.install('/a/rpcs3.AppImage', drive, title, packages, rec, running=lambda: False,
                   **{'run': run, **kw})

    def files(title):
        return sorted(n for n in tree(drive / 'game' / title) if n != 'PARAM.SFO')

    def raps():
        return sorted(p.name[20:].strip('0').split('.')[0].strip('0') for p in ex.iterdir())
    put(N, base)
    write(drive / 'game' / f'{D}_USER1/PROFILE', b'mine')
    before = tree(drive / 'game' / N)
    inode = (drive / 'game' / N / 'up').stat().st_ino
    put(N, [*base, kit, far])
    check('it goes in its own folders', (files(D), files('BCUS98148DLC0')), (['USRDIR/KIT'], ['USRDIR/FAR']))
    check('...the game is not installed again', (tree(drive / 'game' / N),
          (drive / 'game' / N / 'up').stat().st_ino), (before, inode))
    check('...it is known, and licensed', (
        set(pi.installed(rec, drive, N)['dlc']) - {here['game'].content_id}, raps()),
        ({kit.content_id, far.content_id}, ['FAR', 'KIT']))
    check('...and no sign of the disc version', (
        pi.installed(rec, drive, D), pi.untouched(rec, drive, D)),
        ({'version': '', 'update': '', 'dlc': [], 'managed': True}, True))
    whole = tree(drive)
    check('RPCS3 fails: as it was', (why(lambda: put(N, [*base, move], run=rpcs3(['MOVE'])[0])),
                                     tree(drive)), ('failed', whole))
    put(N, [*base, move])
    check('another choice', (files(D), (drive / 'game/BCUS98148DLC0').exists(), raps()),
          (['USRDIR/MOVE'], False, ['MOVE']))
    n = len(commands)
    put(N, [here['game'], move])
    check('another version leaves the DLC alone', (len(commands) - n, files(N), files(D)),
          (1, ['USRDIR/EBOOT.BIN'], ['USRDIR/MOVE']))

    # The disc version comes too, with a DLC of its own, one of which is shared.
    put(N, [*base, move, kit])
    write(drive / 'game' / D / 'written', b'by the disc game')
    put(D, [*theirs['updates'], dmove, dfar])
    check("the disc version keeps the other's DLC", files(D),
          ['USRDIR/KIT', 'USRDIR/MOVE', 'eboot', 'written'])
    check('a DLC of the disc in a folder of its own', files('BCUS98148DLC0'), ['USRDIR/FAR'])
    put(D, theirs['updates'])
    check('...also one it had too, and its licence', (files(D), raps()),
          (['USRDIR/KIT', 'USRDIR/MOVE', 'eboot', 'written'], ['KIT', 'MOVE']))
    put(D, [*theirs['updates'], dmove, dkit])
    pi.remove_own(drive, N, rec, running=lambda: False)
    check('the PSN game deleted: the disc version keeps its own', (
        (drive / 'game' / N).exists(), files(D), raps()),
        (False, ['USRDIR/KIT', 'USRDIR/MOVE', 'eboot', 'written'], ['KIT', 'MOVE']))
    put(N, [*base, move])
    pi.remove_own(drive, D, rec, running=lambda: False)
    check('the disc version deleted: the PSN game keeps its own', (files(D), raps()),
          (['USRDIR/MOVE', 'written'], ['MOVE']))
    check('...and is not taken for one installed by hand', (
        pi.installed(rec, drive, D)['managed'], pi.untouched(rec, drive, D)), (True, True))
    new = tmp / 'ed/new'
    for t in (D, N):
        write(new / 'game' / t / 'x', b'')
        pi.moved(rec, t, drive, new)
    check('the drive is linked to another: still known', (
        pi.extras(rec, new, N), pi.installed(rec, new, N)['dlc'][-1]),
        (pi.extras(rec, drive, N), move.content_id))
    pi.remove_own(drive, N, rec, running=lambda: False)
    check('both deleted: what the games wrote stays', (files(D), raps(), files(f'{D}_USER1')),
          (['written'], [], ['PROFILE']))
    check('...and nothing is remembered', pi.extras(rec, drive, N), {'folders': {}, 'licences': []})

    # A game installed without Ludo can have the DLC, and is not touched.
    byhand = tmp / 'ed/hand'
    write(byhand / 'game' / N / 'PARAM.SFO', param_sfo(APP_VER='01.10', TITLE_ID=N))
    write(byhand / 'game' / D / 'PARAM.SFO', param_sfo(APP_VER='01.33', TITLE_ID=D))
    write(byhand / 'game' / D / 'USRDIR/KIT', b'theirs')
    before = tree(byhand)
    drive = byhand
    put(N, [*base, kit, move])
    now = tree(byhand / 'game')
    check('installed by hand: only what was lacking is added', (
        now[f'{D}/USRDIR/KIT'], now[f'{D}/USRDIR/MOVE'], pi.installed(rec, drive, D)['managed']),
        (b'theirs', b'MOVE', False))
    pi.remove_own(drive, N, rec, running=lambda: False)
    check('...and taken out again', {k: v for k, v in tree(byhand).items() if 'exdata' not in k}, before)


def main():
    with tempfile.TemporaryDirectory() as td:
        for test in (reading, installing, by_hand, commands, while_it_runs, damaged, licences, licence_packages, one_of_two,
                     kept_and_not, other_disks, archives, unwritable,
                     two_editions):
            test(Path(td))
    print(f"\nFAILED: {', '.join(FAILURES)}" if FAILURES else '\nall passed')
    return 1 if FAILURES else 0


if __name__ == '__main__':
    sys.exit(main())
