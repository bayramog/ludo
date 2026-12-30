"""Installing PS3 packages, and what is installed of a title.

Everything of a title goes in one folder, ``dev_hdd0/game/<title id>``, each
package over the one before. So a version, or a set of DLC, can't be taken out
again: the folder is made anew from the packages, in a drive of its own that
only this install sees, checked, and then takes the place of the old one. An
install that fails leaves the game as it was.

RPCS3 does the installing (rpcs3_standalone); it needs no window, firmware or
key for it. A manifest per title says which files Ludo put there. Any other
file in the folder was written by the game, and stays with it.

A DLC can go in another folder: one of its own, or that of the disc version,
which may be installed too. Those files are added to what is there, and a
record per game, its extras, says which they are. A package of licences is one
too: it goes with the user's other licences.
"""
import contextlib
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import emulator_build, paths, ps3_games, ps3_link, rpcs3_common, rpcs3_standalone
from .ps3_packages import DAMAGED, EXDATA, LICENCES, PackageError, opened, read_package

log = logging.getLogger(__name__)

_MARGIN = 512 << 20


# ── What is installed ───────────────────────────────────────────────────────

def records_dir():
    """Where the manifests of this machine's installs are."""
    return paths.machine_cache_dir() / 'ps3_packages'


def lock_file(records):
    """Held by the one Ludo on this machine that changes the PS3 drives."""
    return Path(records) / 'install.lock'


def _manifest_path(records, drive, title_id):
    at = hashlib.sha1(os.path.realpath(drive).encode('utf-8', 'surrogateescape')).hexdigest()
    return Path(records) / at[:12] / f'{title_id}.json'


def manifest(records, drive, title_id):
    """What Ludo installed of this title in this drive, or {}."""
    try:
        data = json.loads(_manifest_path(records, drive, title_id).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


# ── DLC in other folders ────────────────────────────────────────────────────

def extras(records, drive, title_id):
    """What Ludo installed for this title outside its folder:
    {'folders': {name: {'files', 'dlc'}}, 'licences'}."""
    return _read_extras(_extras_path(records, drive, title_id))


def _extras_path(records, drive, title_id):
    return _manifest_path(records, drive, title_id).with_name(f'{title_id}.extras.json')


def _read_extras(path):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return {'folders': dict(data['folders']), 'licences': list(data['licences']),
                **({'user': data['user']} if 'user' in data else {})}
    except (OSError, ValueError, KeyError, TypeError):
        return {'folders': {}, 'licences': []}


def _write_extras(records, drive, title_id, data):
    path = _extras_path(records, drive, title_id)
    if data['folders'] or data['licences']:
        _write_json(path, data)
    else:
        path.unlink(missing_ok=True)


def _all_extras(records, drive, but=''):
    """[(title id, its extras)] of every title in this drive except ``but``."""
    found = _manifest_path(records, drive, 'x').parent.glob('*.extras.json')
    return [(owner, _read_extras(p)) for p in sorted(found)
            for owner in [p.name[:-len('.extras.json')]] if owner != but]


def _at(drive, folder, user=ps3_games.USER):
    """Where the extras of ``folder`` are in ``drive``."""
    return _exdata(drive, user) if folder == EXDATA else Path(drive) / 'game' / folder


def _unpacked_licences(staged, packages):
    """The licences that came out of a package, not those laid beside one."""
    beside = {_licence_name(p) for p in packages if p.licence}
    return {p.name for p in ps3_link.children(_exdata(staged), Path.is_file)
            if p.name.lower().endswith(LICENCES) and p.name not in beside}


def _claimed(records, drive, folder, but='', user=ps3_games.USER):
    """The files in ``folder`` that are some title's extras."""
    return {f for _owner, e in _all_extras(records, drive, but)
            if folder != EXDATA or e.get('user', ps3_games.USER) == user
            for f in e['folders'].get(folder, {}).get('files', [])}


def _extra_ids(known):
    return [i for part in known['folders'].values() for i in part['dlc']]


def _with(one, two):
    """Both extras as one."""
    folders = {}
    for name in [*one['folders'], *two['folders']]:
        a, b = (e['folders'].get(name, {'files': [], 'dlc': []}) for e in (one, two))
        folders[name] = {**a, **b, **{k: list(dict.fromkeys([*a[k], *b[k]]))
                                      for k in ('files', 'dlc')}}
    return {'folders': folders,
            **({'user': two.get('user', one.get('user'))} if 'user' in one or 'user' in two else {}),
            'licences': list(dict.fromkeys([*one['licences'], *two['licences']]))}


def _put_extras(records, drive, title_id, staged, packages, user=ps3_games.USER):
    """Add the staged files of ``packages`` to their folders, and take out the
    extras this title had before that are not among them. A file that is
    another title's, or was not Ludo's, stays as it is."""
    before, by_folder = extras(records, drive, title_id), {}
    for p in packages:
        by_folder.setdefault(p.home(title_id), []).append(p.content_id)
    now, moves = {'folders': {}, 'licences': []}, []
    if user != ps3_games.USER:
        now['user'] = user
    if packages:
        now['licences'] = _place_licences(records, drive, staged, before, packages, user)
    in_exdata = _licences(records, drive, user=user, but=_extras_path(records, drive, title_id))
    for name, ids in by_folder.items():
        src, dst = _at(staged, name), _at(drive, name, user)
        mine = set(before['folders'].get(name, {}).get('files', []))
        others = (set(manifest(records, drive, name).get('files', []))
                  | _claimed(records, drive, name, but=title_id, user=user)
                  | (in_exdata if name == EXDATA else set()))
        brought = (_unpacked_licences(staged, packages) - set(now['licences'])
                   if name == EXDATA else _files(src))
        files = []
        for rel in sorted(brought):
            there = os.path.lexists(dst / rel)
            if not there or rel in mine and rel not in others:
                moves.append((src / rel, dst / rel))
            if not there or rel in mine or rel in others:
                files.append(rel)
        now['folders'][name] = {'files': files, 'dlc': ids}
    # Both until it is done, so what a cut short one leaves is known as Ludo's.
    _write_extras(records, drive, title_id, _with(before, now))
    for src, dst in moves:
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.replace(src, dst)
    for name, part in before['folders'].items():
        folder = _at(drive, name, user)
        keep = {*now['folders'].get(name, {}).get('files', []),
                *manifest(records, drive, name).get('files', []),
                *_claimed(records, drive, name, but=title_id, user=user),
                *((in_exdata | set(now['licences'])) if name == EXDATA else ())}
        _take_out(folder, set(part['files']) - keep)
    unpacked = set(now['folders'].get(EXDATA, {}).get('files', []))
    for name in set(before['licences']) - set(now['licences']) - in_exdata - unpacked:
        (_exdata(drive, user) / name).unlink(missing_ok=True)
    _write_extras(records, drive, title_id, now)


def _take_out(folder, files):
    """Delete ``files`` from ``folder``, and the folders that leaves empty."""
    if not files:
        return
    for rel in files:
        (folder / rel).unlink(missing_ok=True)
    for top, _dirs, _names in os.walk(folder, topdown=False):
        with contextlib.suppress(OSError):
            os.rmdir(top)       # only the empty ones go


def _move_extras(records, folder, old, new, won):
    """moved(), for what is some title's extras in ``folder``."""
    theirs = [(o, e['folders'][folder], e['licences']) for o, e in _all_extras(records, old)
              if folder in e['folders']]
    if won is None:     # nor is what was known of a folder deleted since
        for owner, e in _all_extras(records, new):
            if e['folders'].pop(folder, None):
                _write_extras(records, new, owner, e)
    for owner, part, licences in theirs:
        _write_extras(records, new, owner, _with(
            extras(records, new, owner), {'folders': {folder: part}, 'licences': licences}))


def moved(records, title_id, old, new, won=None):
    """A title's folder was brought from one drive to another: so is its
    manifest. The old one stays, as the folder does when it was copied.

    ``won``: None when only ``old`` had the title. Else the two folders were
    made one, and it says whether ``old``'s version was the newer.
    An empty ``title_id`` stands for the licences, of every title.
    """
    if not title_id:
        _move_extras(records, EXDATA, old, new, True)
        return
    _move_extras(records, title_id, old, new, won)
    theirs, mine = manifest(records, old, title_id), manifest(records, new, title_id)
    if won is None:
        if theirs:
            _write_manifest(records, new, title_id, theirs)
        else:       # nor is what was known of a folder deleted since
            _manifest_path(records, new, title_id).unlink(missing_ok=True)
        return
    base, extra = (theirs, mine) if won else (mine, theirs)
    if base.get('files'):
        def both(key):
            return dict.fromkeys([*base.get(key, []), *extra.get(key, [])])
        _write_manifest(records, new, title_id, _manifest(
            both('files'), both('licences'), both('dlc'), base.get('update', '')))
    elif won:
        # Not Ludo's, so what is known of the one it replaced must not stand.
        _manifest_path(records, new, title_id).unlink(missing_ok=True)


def installed(records, drive, title_id):
    """{'version', 'update', 'dlc': [content ids], 'managed'} of a title, or None.

    ``version`` is what the game says it is; ``update`` the update that made it
    so, or '' for none: with only DLC installed there is a version all the same.
    ``managed`` is False for a version Ludo did not install. A folder without
    a version is one the game made, and counts as Ludo's to add to.
    """
    folder = Path(drive) / 'game' / title_id
    other = extras(records, drive, title_id)
    elsewhere = [i for name, part in other['folders'].items()
                 if _at(drive, name, other.get('user', ps3_games.USER)).is_dir() for i in part['dlc']]
    if not folder.is_dir():
        return ({'version': '', 'update': '', 'dlc': elsewhere, 'managed': True}
                if elsewhere else None)
    known = manifest(records, drive, title_id)
    version = ps3_games.read_sfo(folder / 'PARAM.SFO').get('APP_VER', '')
    if not known.get('files') and 'PARAM.SFO' in _claimed(records, drive, title_id):
        left = {e['folders'].get(title_id, {}).get('left')
                for _owner, e in _all_extras(records, drive)}
        if version <= '01.00' or version in left:
            version = ''    # that is of a DLC installed for another edition
    managed = bool(known.get('files')) or not version
    update = known.get('update', '') if managed else version if version > '01.00' else ''
    return {'version': version, 'update': update,
            'dlc': [*known.get('dlc', []), *elsewhere], 'managed': managed}


def _files(folder):
    return {p.relative_to(folder).as_posix() for p in Path(folder).rglob('*')
            if p.is_file() or p.is_symlink()}


@contextlib.contextmanager
def _alone(records):
    """One install at a time, whichever Ludo on this machine runs it."""
    with ps3_link.alone(lock_file(records)) as ours:
        if not ours:
            raise PackageError('busy', 'Another PS3 game is being installed.')
        yield


def recover(drive, records):
    """Put back a title folder that an install, cut short, had moved away."""
    try:
        with _alone(records):
            _tidy(Path(os.path.realpath(drive)))
    except PackageError:
        pass            # an install is running, and tidies up itself
    except OSError as e:
        log.error("PS3: could not look for an install that was cut short: %s", e)


def _tidy(drive):
    try:
        with ps3_link.LOCK:
            ps3_link.put_back(drive)
    except OSError as e:    # what it could not put back waits for the next time
        log.error("PS3: could not tidy up after an install: %s", e)


# ── Installing ──────────────────────────────────────────────────────────────

def _set_out(packages, folder, tmp):
    """Lay ``packages`` out for one run: numbered, as RPCS3 installs a folder
    by name, and each licence under the content id RPCS3 looks for."""
    folder.mkdir(parents=True)
    by_archive = {}
    for n, p in enumerate(packages):
        target = folder / f'{n:03d}.pkg'
        if p.member:
            by_archive.setdefault(p.path, []).append((target, p.member))
        else:
            try:
                target.symlink_to(p.path.resolve())
            except OSError:     # a disk without links (exFAT)
                shutil.copyfile(p.path, target)
        if p.licence:
            rap = folder / _licence_name(p)
            if p.member:
                by_archive.setdefault(p.path, []).append((rap, p.licence))
            else:
                shutil.copyfile(p.licence, rap)
    for archive, wanted in by_archive.items():
        try:
            with opened(archive, tmp) as members:
                for target, member in wanted:
                    with members[member][1]() as src, target.open('wb') as dst:
                        shutil.copyfileobj(src, dst, 1 << 20)
        except DAMAGED as e:
            raise PackageError('archive', f'{archive.name} is damaged: {e}',
                               file_name=archive.name) from e


def _run_rpcs3(exe, packages, work, run, env):
    """Install packages only into this run's private drive."""
    if rpcs3_common.IS_WINDOWS:
        # The portable folder wins over all environment variables. Copy
        # just the selected build and its DLLs, never the live VFS or profile.
        source = Path(exe)
        private = work / 'rpcs3.exe'
        shutil.copyfile(source, private)
        for dll in source.parent.iterdir():
            if dll.suffix.lower() == '.dll' and dll.is_file():
                shutil.copyfile(dll, work / dll.name)
        _set_out(packages, work / 'in', work)
        env = {k: v for k, v in (os.environ if env is None else env).items()
               if k.upper() != 'RPCS3_CONFIG_DIR'}
        cmd = [str(private), '--headless', '--installpkg', str(work / 'in')]
        _install_packages(cmd, run, env, work / 'log' / 'RPCS3.log', packages)
        return work / 'dev_hdd0'
    config, cache = work / 'config', work / 'cache'
    for d in (config, cache):
        d.mkdir(parents=True)
    _set_out(packages, work / 'in', work)
    exe = str(exe)
    if not exe.startswith('flatpak:') and rpcs3_standalone.is_portable(exe):
        # Its portable/ folder would win over XDG_CONFIG_HOME. From here, there
        # is none beside it.
        if not emulator_build.is_appimage(exe):
            raise PackageError('portable', 'This RPCS3 keeps its settings beside it. '
                               'Use its AppImage to install updates.')
        copy = work / 'rpcs3.AppImage'
        shutil.copy2(os.path.realpath(exe), copy)
        exe = str(copy)
    grants = [(work, 'rw'), *{(p.path.resolve().parent, 'ro') for p in packages if not p.member}]
    cmd = rpcs3_standalone.argv(
        exe, ['--headless', '--installpkg', str(work / 'in')], grants,
        [('XDG_CONFIG_HOME', config), ('XDG_CACHE_HOME', cache)])
    _install_packages(cmd, run, env, cache / 'rpcs3' / 'RPCS3.log', packages)
    return config / 'rpcs3' / 'dev_hdd0'


def _install_packages(cmd, run, env, log_path, packages):
    try:
        rpcs3_common.run_headless(cmd, run, 4 * 3600, env)
    except (OSError, subprocess.SubprocessError) as e:
        raise PackageError('failed', f'RPCS3 could not install the files: {e}') from e
    try:
        said = log_path.read_text(encoding='utf-8', errors='replace').replace('\\', '/')
    except OSError:
        said = ''
    done = set(re.findall(r'Successfully installed .*?/(\d{3})\.pkg', said))
    for n, p in enumerate(packages):
        if f'{n:03d}' not in done:
            raise PackageError('failed', f'RPCS3 could not install {p.file_name}.',
                               file_name=p.file_name)


def _carry_over(old, new, keep, copy):
    """Give ``new`` the files of ``old`` named in ``keep`` that it lacks.
    ``copy`` when the old folder stays, or the two would share the files."""
    for rel in keep:
        src, dst = old / rel, new / rel
        if dst.exists() or dst.is_symlink():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        with contextlib.suppress(OSError):
            if not copy:
                os.link(src, dst, follow_symlinks=False)
                continue
        shutil.copy2(src, dst, follow_symlinks=False)


def _own_files(records, drive, title_id, version):
    """The files of an installed title that are the game's, not a package's."""
    folder = Path(drive) / 'game' / title_id
    known = manifest(records, drive, title_id)
    others = _claimed(records, drive, title_id)
    if known.get('files'):
        return _files(folder) - (set(known['files']) - others)
    # Not Ludo's: what an older version holds, a newer one has or replaces, so
    # the rest is the game's. Going back, there is no telling.
    had = ps3_games.read_sfo(folder / 'PARAM.SFO').get('APP_VER', '')
    if not folder.is_dir():
        return set()
    return _files(folder) if had <= version else _files(folder) & others


def install(exe, drive, title_id, packages, records, *, replace_foreign=False,
            running=ps3_games.is_running, run=subprocess.run, env=None, progress=None,
            only_extras=False, selected=None):
    """Make ``title_id``'s folder in ``drive`` from ``packages``, in order, and
    add the DLC among them that goes elsewhere. When only one of the two
    changes, the other is left alone, and always with ``only_extras``.

    With none, what Ludo installed is taken out. Raises PackageError; the game
    is then as it was. 'foreign' means the folder is not Ludo's, and asks for
    ``replace_foreign``: it is then moved to ps3_link.KEPT, beside the drive.
    """
    given, drive = drive, Path(os.path.realpath(drive))

    user = ps3_games.USER
    if rpcs3_common.IS_WINDOWS:
        from . import windows_rpcs3
        if (not re.fullmatch('[A-Z]{4}[0-9]{5}', title_id)
                or any((p.title_id != title_id and p.kind != 'dlc')
                       or not re.fullmatch('[A-Za-z0-9_.-]+', p.content_id)
                       or (p.home(title_id) != EXDATA and not re.fullmatch(
                           '[A-Z]{4}[0-9]{5}[A-Za-z0-9_-]*', p.home(title_id)))
                       for p in packages)):
            raise PackageError('invalid', 'PS3 package title mismatch.')
        if selected is None:
            raise PackageError('failed', 'No verified Windows PS3 drive.')
        try:
            original = selected()
            user = original.user
        except (OSError, ValueError) as exc:
            raise PackageError('failed', str(exc)) from exc

    def verify():
        if running():
            raise PackageError('running', 'Quit the PS3 game that is running first.')
        if rpcs3_common.IS_WINDOWS:
            try:
                if original.drive != drive or selected() != original:
                    raise ValueError('The chosen PS3 drive or player changed.')
                windows_rpcs3.checked(drive, 'game', title_id, 'PARAM.SFO')
                windows_rpcs3.checked(drive, 'home', user, 'exdata')
                windows_rpcs3.checked(ps3_link.beside(drive), ps3_link.WORK)
                other = extras(records, drive, title_id)
                if (other['licences'] or EXDATA in other['folders']) and (
                        other.get('user', ps3_games.USER) != user):
                    raise ValueError('These add-ons belong to a different RPCS3 user.')
                for name in other['folders']:
                    if name != EXDATA:
                        windows_rpcs3.checked(drive, 'game', name)
                owner = manifest(records, drive, title_id)
                if owner.get('licences') and owner.get('user', ps3_games.USER) != user:
                    raise ValueError('These licences belong to a different RPCS3 user.')
            except (OSError, ValueError) as exc:
                raise PackageError('failed', str(exc)) from exc

    def look():
        """What is there now, and whether it is not Ludo's. Asked again before
        the folder is replaced: RPCS3 can take an hour to get there."""
        verify()
        if Path(os.path.realpath(given)) != drive:
            raise PackageError('failed', 'The PS3 folder was linked to another one meanwhile.')
        now = installed(records, drive, title_id)
        foreign = bool(now and not now['managed'])
        if foreign and not replace_foreign and parts()[0]:
            raise PackageError('foreign', 'This game was installed outside Ludo.',
                               version=now['version'])
        return now, foreign

    if rpcs3_common.IS_WINDOWS:
        verify()
    main = [p for p in packages if p.home(title_id) == title_id]
    extra = [p for p in packages if p.home(title_id) != title_id]
    last = next((p.version for p in reversed(main) if p.kind == 'update'), '')

    def same_main():
        now, known = installed(records, drive, title_id), manifest(records, drive, title_id)
        if now and not now['managed']:
            return last == now['update'] and all(p.kind != 'dlc' for p in main)
        if not main or not known.get('files'):
            return not main and not known.get('files')
        return ((drive / 'game' / title_id).is_dir() and last == known.get('update', '')
                and {p.content_id for p in main if p.kind != 'update'} == set(known['dlc']))

    def same_extras():
        known = extras(records, drive, title_id)
        return ({p.content_id for p in extra} == set(_extra_ids(known))
                and all(_at(drive, name, user).is_dir() for name in known['folders'])
                and all((_exdata(drive, user) / f).is_file()
                        for f in known['folders'].get(EXDATA, {}).get('files', [])))

    def parts():
        """(is the title's own folder to be made anew, are its extras?) Both
        when nothing changes: the user is putting right what is there."""
        own, others = (True, False) if only_extras else (same_main(), same_extras())
        return (True, True) if own and others else (not own, not others)

    def without_packages(foreign):
        if do_main:
            _remove(records, drive, title_id, foreign)
        if do_main or not foreign and not manifest(records, drive, title_id):
            # Kept as a choice: nothing is not the same as never installed.
            _write_manifest(records, drive, title_id, _manifest())

    with _alone(records):
        try:
            with ps3_link.LOCK:
                drive.mkdir(parents=True, exist_ok=True)
                ps3_link.put_back(drive)
                _now, foreign = look()
                if rpcs3_common.IS_WINDOWS:
                    existing = drive / 'game' / title_id
                    previous = tuple(windows_rpcs3.versions(existing)) if existing.is_dir() else ()
                do_main, do_extras = parts()
                packages = [*(main if do_main else []), *(extra if do_extras else [])]
                if not packages:
                    without_packages(foreign)
                    if do_extras:
                        _put_extras(records, drive, title_id, None, [], user)
                    return
            work = ps3_link.beside(drive) / ps3_link.WORK
            _check_room(drive, work.parent, packages,
                        drive / 'game' / title_id if foreign and do_main else None, user=user)
            work.mkdir(exist_ok=True)
            total = sum(p.size for p in packages)
            from .sync_core import _unpack_progress
            with _unpack_progress(work, total, progress or (lambda _percent: None)):
                # A folder per run: an RPCS3 that outlived its Ludo goes on
                # writing in the one it was given.
                staged = _run_rpcs3(exe, packages, Path(tempfile.mkdtemp(dir=work)), run, env)
            if rpcs3_common.IS_WINDOWS:
                allowed = {p.home(title_id) for p in packages}
                windows_rpcs3.checked(staged, 'game')
                windows_rpcs3.checked(staged, 'home', ps3_games.USER, 'exdata')
                for folder in ps3_link.children(staged / 'game', Path.is_dir):
                    if folder.name not in allowed:
                        raise PackageError('failed', 'RPCS3 installed an unexpected title.')
                    windows_rpcs3.checked(staged, 'game', folder.name)
                    windows_rpcs3.checked(drive, 'game', folder.name)
                    for _ in windows_rpcs3.versions(folder):
                        pass
            for p in extra if do_extras else ():
                name = p.home(title_id)
                if not (_unpacked_licences(staged, packages) if name == EXDATA
                        else _at(staged, name).is_dir()):
                    raise PackageError('failed', f'RPCS3 could not install {p.file_name}.',
                                       file_name=p.file_name)
            if not (main and do_main):
                with ps3_link.LOCK:
                    _now, foreign = look()
                    without_packages(foreign)
                    _put_extras(records, drive, title_id, staged, extra, user)
                log.info("PS3: installed %d DLC for %s in other folders", len(extra), title_id)
                return
            new = staged / 'game' / title_id
            if rpcs3_common.IS_WINDOWS:
                windows_rpcs3.checked(staged.parent, 'dev_hdd0', 'game', title_id)
                if new.is_dir():
                    # Never import a link to another title or to the installer's scratch tree.
                    for _ in windows_rpcs3.versions(new):
                        pass
            sfo = ps3_games.read_sfo(new / 'PARAM.SFO')
            if rpcs3_common.IS_WINDOWS:
                base_game = any(p.kind == 'game' for p in packages)
                if sfo.get('TITLE_ID', title_id) != title_id or (
                        base_game and (sfo.get('TITLE_ID') != title_id
                                       or not (new / 'USRDIR' / 'EBOOT.BIN').is_file())):
                    raise PackageError('failed', 'The installed PS3 title does not match its package.')
            version = sfo.get('APP_VER', '')
            if not new.is_dir() or (last and version != last):
                raise PackageError('failed', 'RPCS3 did not install this version.')
            placed = _files(new)
            with ps3_link.LOCK:
                now, foreign = look()
                if rpcs3_common.IS_WINDOWS:
                    current = tuple(windows_rpcs3.versions(existing)) if existing.is_dir() else ()
                    if current != previous:
                        raise PackageError('failed', 'The installed PS3 game changed.')
                known = manifest(records, drive, title_id)
                if (drive / 'game' / title_id).is_dir():
                    _carry_over(drive / 'game' / title_id, new,
                                _own_files(records, drive, title_id, version), copy=foreign)
                licences = _place_licences(records, drive, staged, known, main, user)
                if not foreign:
                    # Both sets until the swap is done, so none passes for the
                    # game's own if it is cut short.
                    _write_manifest(records, drive, title_id, _manifest(
                        placed | set(known.get('files', [])),
                        {*licences, *known.get('licences', [])},
                        known.get('dlc', []), known.get('update', ''), user))
                _swap(drive / 'game' / title_id, new, work, foreign)
                _write_manifest(records, drive, title_id, _manifest(
                    placed, licences, [p.content_id for p in main if p.kind != 'update'], last, user))
                for name in (set(known.get('licences', [])) - set(licences)
                             - _licences(records, drive, user=user, but=_manifest_path(records, drive, title_id))):
                    (_exdata(drive, user) / name).unlink(missing_ok=True)
                if do_extras:
                    _put_extras(records, drive, title_id, staged, extra, user)
            log.info("PS3: installed %s, version %s, %d package(s)",
                     title_id, version or 'as released', len(packages))
        except (OSError, ValueError) as e:
            raise PackageError('failed', f'The files could not be installed: {e}') from e
        finally:
            _tidy(drive)


def _check_room(drive, disk, packages, copied=None, user=ps3_games.USER):
    """Raise unless ``disk`` has room for ``packages``, and for the files taken
    over from the folder ``copied``, and each package has its licence."""
    for p in packages:
        if p.licensed and not p.licence and not _licence_here(drive, p, user):
            raise PackageError('licence', f'{p.file_name} has no licence (.rap).',
                               file_name=p.file_name)
    # What is in an archive is taken out first; a .7z whole, then what is wanted.
    copies = {'.zip': 2, '.7z': 3}
    need = (sum(p.size * (copies[p.path.suffix.lower()] if p.member else 1)
                for p in packages)
            + (ps3_link.size_of(copied) if copied else 0) + _MARGIN)
    if need > shutil.disk_usage(disk).free:
        raise PackageError('space', f'{need / 1e9:.1f} GB of free space needed.', size=need)


def _swap(folder, new, work, foreign):
    """``new`` in the place of ``folder``, whose old one waits in ``work``, or
    goes to ps3_link.KEPT for good when it is not Ludo's. ps3_link.put_back()
    undoes half of it."""
    folder.parent.mkdir(parents=True, exist_ok=True)
    if folder.exists():
        if foreign:
            old = _keep_aside(folder, work.parent)
            note = work / 'kept' / folder.name
            note.parent.mkdir(parents=True, exist_ok=True)
            note.write_text(old.name, encoding='utf-8')
        else:
            old = work / 'old' / folder.name
            old.parent.mkdir(parents=True, exist_ok=True)
        os.rename(folder, old)
    os.rename(new, folder)


def _keep_aside(folder, beside):
    """A free name in ps3_link.KEPT for a title folder of the user's."""
    kept = beside / ps3_link.KEPT
    kept.mkdir(parents=True, exist_ok=True)
    return ps3_link.free_name(kept / folder.name)


def _licences(records, drive, but=None, user=ps3_games.USER):
    """Every licence Ludo has put in this drive, for any title. ``but``: the
    one record not to count, a path."""
    out = set()
    for path in _manifest_path(records, drive, 'x').parent.glob('*.json'):
        with contextlib.suppress(OSError, ValueError, AttributeError):
            if path != but:
                data = json.loads(path.read_text(encoding='utf-8'))
                if data.get('user', ps3_games.USER) != user:
                    continue
                out |= {*data.get('licences', []),
                        *data.get('folders', {}).get(EXDATA, {}).get('files', [])}
    return out


def _exdata(drive, user=ps3_games.USER):
    return Path(drive) / 'home' / user / 'exdata'


def _licence_name(package):
    """The name RPCS3 looks for a package's licence under."""
    return f'{package.content_id}{Path(package.licence).suffix.lower()}'


def _licence_here(drive, package, user):
    return any((_exdata(drive, user) / f'{package.content_id}{s}').is_file() for s in LICENCES)


def _place_licences(records, drive, staged, before, packages, user):
    """Copy the staged licences the drive lacks. The names of those Ludo has
    put there, now or before, for this title or another, that ``packages`` need."""
    target, ours = _exdata(drive, user), set(before.get('licences', []))
    target.mkdir(parents=True, exist_ok=True)
    needed = {p.content_id for p in packages}
    known = ours | _licences(records, drive, user=user)
    now = {name for name in ours if Path(name).stem in needed}
    for src in ps3_link.children(_exdata(staged), Path.is_file):
        if rpcs3_common.IS_WINDOWS:
            from . import windows_rpcs3
            if src.stem not in needed:
                continue
            windows_rpcs3.checked(staged, 'home', ps3_games.USER, 'exdata', src.name)
            windows_rpcs3.checked(target, src.name)
        if src.name.lower().endswith(LICENCES) and src.stem in needed and (
                src.name in known or not (target / src.name).exists()):
            shutil.copyfile(src, target / src.name)
            now.add(src.name)
    return sorted(now)


def untouched(records, drive, title_id):
    """True for a title nobody has installed or chosen anything for yet."""
    known, now = manifest(records, drive, title_id), installed(records, drive, title_id)
    if extras(records, drive, title_id)['folders']:
        return False
    if known.get('files'):
        return now is None      # its folder was deleted since
    return not known and (now is None or now['managed'])


def _manifest(files=(), licences=(), dlc=(), update='', user=ps3_games.USER):
    return {'files': sorted(files), 'licences': list(licences), 'dlc': list(dlc),
            'update': update, **({'user': user} if user != ps3_games.USER else {})}


# ── Packages on the disc itself ─────────────────────────────────────────────

def _on_disc(root):
    """The packages RPCS3 installs when it first starts an unpacked disc."""
    top = Path(root) / 'PS3_GAME'
    return [*(p for p in sorted(top.glob('INSDIR/*.PKG')) if p.is_file()),
            *(p for p in sorted(top.glob('PKGDIR/PKG*/INSTALL.PKG')) if p.is_file()),
            *(p for p in sorted(Path(root).glob('PS3_EXTRA/D*/DATA000.PKG')) if p.is_file())]


def settle_disc(root, drive, title_id, records):
    """Keep RPCS3 from installing the disc's own update over a newer one.

    It does so at a game's first start, and refuses to start the game when a
    newer update is there already. An empty file in its lock folder is how it
    remembers that the disc's packages are in. This makes that file when the
    user has chosen an update, or installed one as new as the disc's, and takes
    it back when Ludo has put the game as released, which for such a disc is
    with its own update. Only for an unpacked disc: an image isn't looked into.
    """
    packages = []
    try:
        for path in _on_disc(root):
            packages.append(read_package(path))
    except PackageError as e:
        log.warning("PS3: a package on the disc of %s: %s", title_id, e)
        return
    if not packages or any(p.kind != 'update' or p.title_id != title_id for p in packages):
        return      # none, or something no update of the game brings
    sfo = ps3_games.read_sfo(Path(root) / 'PS3_GAME' / 'PARAM.SFO')
    lock = Path(drive) / 'game' / ps3_link.MARKS / f"{title_id}_v{sfo.get('APP_VER', '')}"
    now, known = installed(records, drive, title_id), manifest(records, drive, title_id)
    if known.get('update') or (now and now['version'] >= max(p.version for p in packages)):
        if not lock.exists():
            lock.parent.mkdir(parents=True, exist_ok=True)
            lock.touch()
    elif known and lock.is_file() and not lock.stat().st_size:
        lock.unlink()


def _write_manifest(records, drive, title_id, data):
    _write_json(_manifest_path(records, drive, title_id), data)


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(data), encoding='utf-8')
    os.replace(tmp, path)


def _remove(records, drive, title_id, foreign):
    """Take a title's packages out, and leave what the game wrote."""
    folder, known = drive / 'game' / title_id, manifest(records, drive, title_id)
    if foreign:
        os.rename(folder, _keep_aside(folder, ps3_link.beside(drive)))
        return
    if not known:
        return
    for owner, e in _all_extras(records, drive):
        part = e['folders'].get(title_id, {})
        if 'PARAM.SFO' in part.get('files', []):    # stays, with this version in it
            part['left'] = ps3_games.read_sfo(folder / 'PARAM.SFO').get('APP_VER', '')
            _write_extras(records, drive, owner, e)
    _take_out(folder, set(known.get('files', [])) - _claimed(records, drive, title_id))
    mine = _manifest_path(records, drive, title_id)
    user = known.get('user', ps3_games.USER)
    for name in set(known.get('licences', [])) - _licences(records, drive, but=mine, user=user):
        (_exdata(drive, user) / name).unlink(missing_ok=True)
    _manifest_path(records, drive, title_id).unlink(missing_ok=True)
    log.info("PS3: took out what Ludo had installed of %s", title_id)


def remove_own(drive, title_id, records, running=ps3_games.is_running, selected=None):
    """Take out what Ludo installed of a game being deleted, and nothing else."""
    if not drive:
        return
    known = manifest(records, drive, title_id)
    if known or extras(records, drive, title_id)['folders']:
        install(None, drive, title_id, [], records, running=running, only_extras=not known, selected=selected)
        _manifest_path(records, drive, title_id).unlink(missing_ok=True)
