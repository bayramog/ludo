"""Installing PS3 packages, and what is installed of a title.

Everything of a title goes in one folder, ``dev_hdd0/game/<title id>``, each
package over the one before. So a version, or a set of DLC, can't be taken out
again: the folder is made anew from the packages, in a drive of its own that
only this install sees, checked, and then takes the place of the old one. An
install that fails leaves the game as it was.

RPCS3 does the installing (rpcs3_standalone); it needs no window, firmware or
key for it. A manifest per title says which files Ludo put there. Any other
file in the folder was written by the game, and stays with it.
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
from .ps3_packages import DAMAGED, LICENCES, PackageError, opened, read_package

log = logging.getLogger(__name__)

_MARGIN = 512 << 20
_WORK = '.ludo-ps3-install'
KEPT = 'ps3-before-ludo'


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


def moved(records, title_id, old, new):
    """A title's folder was brought from one drive to another: so is its
    manifest. The old one stays, as the folder does when it was copied."""
    known = manifest(records, old, title_id)
    if known:
        _write_manifest(records, new, title_id, known)


def installed(records, drive, title_id):
    """{'version', 'update', 'dlc': [content ids], 'managed'} of a title, or None.

    ``version`` is what the game says it is; ``update`` the update that made it
    so, or '' for none: with only DLC installed there is a version all the same.
    ``managed`` is False for a version Ludo did not install. A folder without
    a version is one the game made, and counts as Ludo's to add to.
    """
    folder = Path(drive) / 'game' / title_id
    if not folder.is_dir():
        return None
    known = manifest(records, drive, title_id)
    version = ps3_games.read_sfo(folder / 'PARAM.SFO').get('APP_VER', '')
    managed = bool(known.get('files')) or not version
    update = known.get('update', '') if managed else version if version > '01.00' else ''
    return {'version': version, 'update': update, 'dlc': known.get('dlc', []),
            'managed': managed}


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
            _recover(drive)
    except OSError as e:    # what it could not put back waits for the next time
        log.error("PS3: could not tidy up after an install: %s", e)


def _beside(drive):
    """Where a title's folder can be made and kept: beside the drive, or in it
    when that is another disk, which a rename can't cross."""
    games = Path(os.path.realpath(drive / 'game'))
    there = next((p for p in (games, drive) if p.is_dir()), drive.parent)
    if there.stat().st_dev == drive.parent.stat().st_dev:
        return drive.parent
    return games.parent


def _recover(drive):
    beside = _beside(drive)
    work = beside / _WORK
    away = [(old, old.name) for old in ps3_link.children(work / 'old')]
    for note in ps3_link.children(work / 'kept', Path.is_file):
        away.append((beside / KEPT / note.read_text(encoding='utf-8'), note.name))
    for old, title_id in away:
        target = drive / 'game' / title_id
        if old.is_dir() and not target.exists():
            os.rename(old, target)
            log.warning("PS3: put %s back after an install that was cut short", target)
    shutil.rmtree(work, ignore_errors=True)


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
            rap = folder / f'{p.content_id}{Path(p.licence).suffix.lower()}'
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
    if known.get('files'):
        return _files(folder) - set(known['files'])
    # Not Ludo's: what an older version holds, a newer one has or replaces, so
    # the rest is the game's. Going back, there is no telling.
    had = ps3_games.read_sfo(folder / 'PARAM.SFO').get('APP_VER', '')
    return _files(folder) if folder.is_dir() and had <= version else set()


def install(exe, drive, title_id, packages, records, *, replace_foreign=False,
            running=ps3_games.is_running, run=subprocess.run, env=None, progress=None,
            selected=None):
    """Make ``title_id``'s folder in ``drive`` from ``packages``, in order.

    With none, what Ludo installed is taken out. Raises PackageError; the game
    is then as it was. 'foreign' means the folder is not Ludo's, and asks for
    ``replace_foreign``: it is then moved to KEPT, beside the drive.
    """
    given, drive = drive, Path(os.path.realpath(drive))

    user = ps3_games.USER
    if rpcs3_common.IS_WINDOWS:
        from . import windows_rpcs3
        if (not re.fullmatch('[A-Z]{4}[0-9]{5}', title_id)
                or any(p.title_id != title_id or not re.fullmatch('[A-Za-z0-9_.-]+', p.content_id)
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
                windows_rpcs3.checked(drive.parent, _WORK)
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
        if foreign and not replace_foreign:
            raise PackageError('foreign', 'This game was installed outside Ludo.',
                               version=now['version'])
        return now, foreign

    if rpcs3_common.IS_WINDOWS:
        verify()
    with _alone(records):
        try:
            with ps3_link.LOCK:
                drive.mkdir(parents=True, exist_ok=True)
                _recover(drive)
                _now, foreign = look()
                if rpcs3_common.IS_WINDOWS:
                    existing = drive / 'game' / title_id
                    previous = tuple(windows_rpcs3.versions(existing)) if existing.is_dir() else ()
                if not packages:
                    _remove(records, drive, title_id, foreign)
                    # Kept as a choice: nothing is not the same as never installed.
                    _write_manifest(records, drive, title_id, _manifest())
                    return
            work = _beside(drive) / _WORK
            _check_room(drive, work.parent, packages, drive / 'game' / title_id if foreign else None,
                        user=user)
            work.mkdir(exist_ok=True)
            total = sum(p.size for p in packages)
            from .sync_core import _unpack_progress
            with _unpack_progress(work, total, progress or (lambda _percent: None)):
                # A folder per run: an RPCS3 that outlived its Ludo goes on
                # writing in the one it was given.
                staged = _run_rpcs3(exe, packages, Path(tempfile.mkdtemp(dir=work)), run, env)
            new = staged / 'game' / title_id
            if rpcs3_common.IS_WINDOWS:
                windows_rpcs3.checked(staged.parent, 'dev_hdd0', 'game', title_id)
                if new.is_dir():
                    # Never import a link to another title or to the installer's scratch tree.
                    for _ in windows_rpcs3.versions(new):
                        pass
                for other in (staged / 'game').iterdir():
                    if other != new and re.fullmatch('[A-Z]{4}[0-9]{5}', other.name):
                        raise PackageError('failed', 'RPCS3 installed more than one title.')
            sfo = ps3_games.read_sfo(new / 'PARAM.SFO')
            if rpcs3_common.IS_WINDOWS:
                base_game = any(p.kind == 'game' for p in packages)
                if sfo.get('TITLE_ID', title_id) != title_id or (
                        base_game and (sfo.get('TITLE_ID') != title_id
                                       or not (new / 'USRDIR' / 'EBOOT.BIN').is_file())):
                    raise PackageError('failed', 'The installed PS3 title does not match its package.')
            version = sfo.get('APP_VER', '')
            last = next((p.version for p in reversed(packages) if p.kind == 'update'), '')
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
                if now:
                    _carry_over(drive / 'game' / title_id, new,
                                _own_files(records, drive, title_id, version), copy=foreign)
                licences = _place_licences(drive, staged, known, packages, user)
                if not foreign:
                    # Both sets until the swap is done, so none passes for the
                    # game's own if it is cut short.
                    _write_manifest(records, drive, title_id, _manifest(
                        placed | set(known.get('files', [])),
                        {*licences, *known.get('licences', [])},
                        known.get('dlc', []), known.get('update', ''), user))
                _swap(drive / 'game' / title_id, new, work, foreign)
                _write_manifest(records, drive, title_id, _manifest(
                    placed, licences, [p.content_id for p in packages if p.kind != 'update'], last, user))
                for name in set(known.get('licences', [])) - set(licences):
                    (_exdata(drive, user) / name).unlink(missing_ok=True)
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
    goes to KEPT for good when it is not Ludo's. _recover() undoes half of it."""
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
    """A free name in KEPT for a title folder of the user's."""
    kept = beside / KEPT
    kept.mkdir(parents=True, exist_ok=True)
    return ps3_link.free_name(kept / folder.name)


def _exdata(drive, user=ps3_games.USER):
    return Path(drive) / 'home' / user / 'exdata'


def _licence_here(drive, package, user):
    return any((_exdata(drive, user) / f'{package.content_id}{s}').is_file() for s in LICENCES)


def _place_licences(drive, staged, before, packages, user):
    """Copy the staged licences the drive lacks. The names of those Ludo has
    put there, now or before, that ``packages`` need."""
    target, ours = _exdata(drive, user), set(before.get('licences', []))
    target.mkdir(parents=True, exist_ok=True)
    needed = {p.content_id for p in packages}
    now = {name for name in ours if Path(name).stem in needed}
    for src in ps3_link.children(_exdata(staged), Path.is_file):
        if rpcs3_common.IS_WINDOWS:
            from . import windows_rpcs3
            if src.stem not in needed:
                continue
            windows_rpcs3.checked(staged, 'home', ps3_games.USER, 'exdata', src.name)
            windows_rpcs3.checked(target, src.name)
        if src.name.lower().endswith(LICENCES) and (
                src.name in ours or not (target / src.name).exists()):
            shutil.copyfile(src, target / src.name)
            now.add(src.name)
    return sorted(now)


def untouched(records, drive, title_id):
    """True for a title nobody has installed or chosen anything for yet."""
    known, now = manifest(records, drive, title_id), installed(records, drive, title_id)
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
    lock = Path(drive) / 'game' / '\uff04locks' / f"{title_id}_v{sfo.get('APP_VER', '')}"
    now, known = installed(records, drive, title_id), manifest(records, drive, title_id)
    if known.get('update') or (now and now['version'] >= max(p.version for p in packages)):
        if not lock.exists():
            lock.parent.mkdir(parents=True, exist_ok=True)
            lock.touch()
    elif known and lock.is_file() and not lock.stat().st_size:
        lock.unlink()


def _write_manifest(records, drive, title_id, data):
    path = _manifest_path(records, drive, title_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(data), encoding='utf-8')
    os.replace(tmp, path)


def _remove(records, drive, title_id, foreign):
    """Take a title's packages out, and leave what the game wrote."""
    folder, known = drive / 'game' / title_id, manifest(records, drive, title_id)
    if foreign:
        os.rename(folder, _keep_aside(folder, _beside(drive)))
        return
    if not known:
        return
    for rel in known.get('files', []):
        (folder / rel).unlink(missing_ok=True)
    for top, _dirs, _names in os.walk(folder, topdown=False):
        with contextlib.suppress(OSError):
            os.rmdir(top)       # only the empty ones go
    for name in known.get('licences', []):
        (_exdata(drive, known.get('user', ps3_games.USER)) / name).unlink(missing_ok=True)
    _manifest_path(records, drive, title_id).unlink(missing_ok=True)
    log.info("PS3: took out what Ludo had installed of %s", title_id)


def remove_own(drive, title_id, records, running=ps3_games.is_running, selected=None):
    """Take out what Ludo installed of a game being deleted, and nothing else."""
    if drive and manifest(records, drive, title_id):
        install(None, drive, title_id, [], records, running=running, selected=selected)
        _manifest_path(records, drive, title_id).unlink(missing_ok=True)
