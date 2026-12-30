"""Updates and DLC of a PS3 game: what is here, on RomM and installed.

The backend's side of romm_sync_engine.ps3_packages and ps3_install, which
read and install packages. This finds the ones of a library game, fetches from RomM those that
are missing -- never the game itself -- and has the user's choice installed.
"""
import logging
import os
import threading
from pathlib import Path

from romm_sync_engine import paths, ps3_games, ps3_install, ps3_packages, title_ids
from romm_sync_engine.ps3_link import LinkError
from romm_sync_engine.ps3_packages import PackageError
from romm_sync_engine.rpcs3_standalone import MIN_VERSION


def _title_id(game):
    """The title id of a game that is a disc, or '' for one that is a package."""
    root = ps3_games.game_root(game)
    if root is None or root.suffix.lower() == '.pkg':
        return ''
    if root.is_dir():
        for sfo in (root / 'PS3_GAME' / 'PARAM.SFO', root / 'PARAM.SFO'):
            found = ps3_games.read_sfo(sfo).get('TITLE_ID')
            if found:
                return found.upper()
        return ''
    return (title_ids.title_id_from_rom(root, platform='ps3') or '').upper()


class Ps3AddOns:
    """One per backend. The methods block: the RPCs call them off the loop."""

    def __init__(self, backend):
        self._backend = backend
        # rom id -> {'state': 'downloading' or 'installing', 'percent', 'file_name',
        #            'what': the choice being changed, 'update' or 'dlc'}
        self.progress = {}
        self._claiming = threading.Lock()
        self._failed = set()    # rom ids not to try again at every launch

    # ── Reading ──────────────────────────────────────────────────────────────

    @property
    def _records(self):
        return ps3_install.records_dir()

    def _game(self, rom_id):
        """(library entry, its path) of a downloaded PS3 game, or None."""
        g = self._backend._games_index().get(rom_id) or {}
        local = g.get('local_path') if g.get('is_downloaded') else None
        if (not local or not Path(local).exists()
                or not ps3_games.is_ps3(self._backend._platform_slug_for(g))):
            return None
        return g, Path(local)

    def _installer(self):
        """ps3_installer(), once the drives that can be linked without asking
        are: what is installed first would make both hold something, and the
        user would be asked for no reason."""
        ra = self._backend._retroarch
        try:
            ra.ps3_link().check()
        except LinkError as e:
            logging.warning(f"[PS3] {e}")
        return ra.ps3_installer()

    def _scan(self, local):
        work = paths.machine_cache_dir()
        work.mkdir(parents=True, exist_ok=True)
        return ps3_packages.scan(local, _title_id(local), work)

    def _server_files(self, rom_id, local):
        """The add-on files RomM has for a game in a folder, as
        [{'id', 'path' (in the game's folder), 'size', 'kind'}]."""
        rom = self._backend._server_rom(rom_id) if local.is_dir() else {}
        out = []
        for f in rom.get('files') or []:
            name, kind = f.get('file_name') or '', str(f.get('category') or '').lower()
            if (kind not in ('update', 'dlc') or not f.get('id') or f.get('missing_from_fs')
                    or Path(name).suffix.lower() not in ps3_packages.SUFFIXES):
                continue
            folder = f"/{f.get('file_path') or ''}/".partition(f"/{rom.get('fs_name')}/")[2]
            rel = Path(folder or kind) / name
            if rel.is_absolute() or '..' in rel.parts:
                continue
            out.append({'id': f['id'], 'path': rel.as_posix(), 'kind': kind,
                        'size': f.get('file_size_bytes') or 0})
        return out

    @staticmethod
    def _is_here(local, f):
        """Is RomM's file on this device, whole? An archive may have been
        unpacked into a folder of its name."""
        here = local / f['path']
        if here.is_file():
            return here.stat().st_size == f['size']
        return here.suffix.lower() in ps3_packages.ARCHIVES and here.with_suffix('').is_dir()

    def _offers(self, rom_id, local):
        """(updates, DLC, problems) RomM has and this device lacks. A DLC is
        its package and its licence, in one entry."""
        missing = [f for f in self._server_files(rom_id, local) if not self._is_here(local, f)]
        problems = [{'file_name': Path(f['path']).name, 'why': 'empty-on-romm'}
                    for f in missing if not f['size']]
        missing = [f for f in missing if f['size']]
        updates = [{'key': f['path'], 'file_name': Path(f['path']).name, 'size': f['size'],
                    'version': ps3_packages.version_in_name(f['path']), 'files': [f]}
                   for f in missing
                   if f['kind'] == 'update' and not f['path'].lower().endswith(ps3_packages.LICENCES)]
        groups = {}
        for f in missing:
            if f['kind'] == 'dlc':
                path = Path(f['path'])
                # dlc/<name>/ holds one DLC; straight in dlc/, the name pairs them.
                key = path.parent.as_posix() if len(path.parts) > 2 else path.with_suffix('').as_posix()
                groups.setdefault(key, []).append(f)
        dlc = [{'key': key, 'file_name': Path(key).name, 'size': sum(f['size'] for f in files),
                'files': files} for key, files in groups.items()]
        return sorted(updates, key=lambda u: (u['version'], u['file_name'])), dlc, problems

    @staticmethod
    def _needed(have, offers, version):
        """The updates to fetch for a version, or an offer's key: that one, and
        the older ones missing, unless all it goes over is here."""
        if ps3_packages.has_chain(have['updates'], version):
            return []
        pick = next((o for o in offers if version in (o['version'], o['key'])), None)
        upto = pick['version'] if pick else version
        return [o for o in offers if o is pick or (o['version'] and o['version'] <= upto)]

    @staticmethod
    def _dlc_on(now, have):
        """The content ids of the DLC installed. A game that is a package is
        in the engine's list too."""
        itself = {have['game'].content_id} if have['game'] else set()
        return set((now or {}).get('dlc', [])) - itself

    @staticmethod
    def _made_for(offer, title):
        """The other title a DLC on RomM is for, as far as its names say."""
        named = {ps3_packages.title_in_name(f['path']) for f in offer['files']} - {''}
        return min(named) if named and title not in named else ''

    def state(self, rom_id):
        """What the game page shows. {'kind': None} for no add-ons at all."""
        found = self._game(rom_id)
        if not found:
            return {'kind': None}
        _g, local = found
        _exe, drive, why = self._backend._retroarch.ps3_installer()
        if why == 'retrodeck':
            return {'kind': None}       # it has its own RPCS3, left alone
        have = self._scan(local)
        updates, dlc, problems = self._offers(rom_id, local)
        title = have['title_id']
        if not title or not (have['updates'] or have['dlc'] or have['game'] or updates or dlc
                             or have['problems'] or problems):
            return {'kind': None}
        now = ps3_install.installed(self._records, drive, title) if drive else None
        on = self._dlc_on(now, have)
        gone = sorted(on - {d.content_id for d in have['dlc']})
        return {
            'kind': 'base', 'title_id': title, 'why_not': why, 'min_version': MIN_VERSION,
            'installed': now,
            'updates': [
                {'version': u.version, 'file_name': u.file_name,
                 'count': len(needed), 'size': sum(n['size'] for n in needed)}
                for u in have['updates'] for needed in [self._needed(have, updates, u.version)]],
            'dlc': [{'id': d.content_id, 'file_name': d.file_name, 'enabled': d.content_id in on,
                     'no_licence': d.licensed and not d.licence,
                     'made_for': d.title_id if d.title_id != title else ''} for d in have['dlc']]
                   # Installed, and its package deleted since: it can only be taken out.
                   + [{'id': i, 'file_name': i, 'enabled': True, 'no_licence': False,
                       'gone': True} for i in gone],
            'server_updates': [
                {'version': u['version'], 'key': u['key'], 'file_name': u['file_name'],
                 'count': len(needed), 'size': sum(n['size'] for n in needed)}
                for u in updates for needed in [self._needed(have, updates, u['key'])]],
            'server_dlc': [{**{k: d[k] for k in ('key', 'file_name', 'size')},
                            'made_for': self._made_for(d, title)} for d in dlc],
            'problems': have['problems'] + problems,
        }

    # ── Changing ─────────────────────────────────────────────────────────────

    def _claim(self, rom_id):
        """Install one game at a time: they share the drive."""
        with self._claiming:
            if self.progress:
                raise PackageError('busy', 'Another PS3 game is being installed.')
            self.progress[rom_id] = {'state': 'preparing', 'percent': 0, 'file_name': '',
                                     'what': 'update'}

    def _fetch(self, rom_id, local, offers):
        """Download the files of ``offers`` into the game's folder."""
        files = [f for o in offers for f in o['files']]
        total, done = sum(f['size'] for f in files), 0
        state = self.progress[rom_id]
        for f in files:
            name = Path(f['path']).name

            def moved(p, f=f, done=done):
                if isinstance(p, dict) and p.get('progress') is not None:
                    state['percent'] = int(100 * (done + f['size'] * float(p['progress'])) / total)
            state.update(state='downloading', file_name=name)
            ok, message = self._backend._romm_client.download_rom(
                rom_id, f['path'], local, progress_callback=moved, file_ids=str(f['id']))
            if not ok:
                raise PackageError('download', f'{name}: {message}', file_name=name)
            done += f['size']

    def apply(self, rom_id, version, dlc, replace=False):
        """Make the game as chosen: ``version`` ('' as released, or an update's
        version or key) with ``dlc`` (content ids, or keys of RomM's). What is
        only on RomM is downloaded first. Returns {'status': 'ok'}, or the
        PackageError's why with its message and details."""
        try:
            self._claim(rom_id)
        except PackageError as e:
            return {'status': e.why, 'message': str(e)}
        try:
            found = self._game(rom_id)
            if not found:
                return {'status': 'not-here'}
            _g, local = found
            exe, drive, why = self._installer()
            if not exe:
                return {'status': why, 'version': MIN_VERSION}
            have, wanted = self._scan(local), set(dlc or [])
            now = ps3_install.installed(self._records, drive, have['title_id'])
            if version == (now or {}).get('update', ''):
                self.progress[rom_id]['what'] = 'dlc'
            # Asked before anything is fetched: the user may well say no.
            title, on = have['title_id'], self._dlc_on(now, have)
            own = {d.content_id for d in have['dlc'] if d.home(title) == title}
            # Only DLC that goes in other folders changes: a game installed
            # without Ludo is then left alone, its updates here or not.
            aside = bool(now and not now['managed'] and version == now['update']
                         and not wanted & own and wanted != on)
            if now and not now['managed'] and not replace and not aside:
                return {'status': 'foreign', 'version': now['version']}
            gone = wanted & on - {d.content_id for d in have['dlc']}
            if gone:
                # The folder is made anew, so it would go without a word.
                name = min(gone)
                raise PackageError('gone', f'The package of {name} is not here any more.',
                                   file_name=name)
            fetch = []
            if version and not aside and not ps3_packages.has_chain(have['updates'], version) \
                    or wanted - {d.content_id for d in have['dlc']}:
                updates, offered, _problems = self._offers(rom_id, local)
                fetch = [*([] if aside else self._needed(have, updates, version)),
                         *(d for d in offered if d['key'] in wanted)]
            if fetch:
                self._fetch(rom_id, local, fetch)
                have = self._scan(local)
            got = {local / f['path'] for o in fetch for f in o['files']}
            if version not in {'', *(u.version for u in have['updates'])}:
                # Its name didn't say which version it was; now its header does.
                version = next((u.version for u in have['updates'] if u.path in got), version)
            folders = {p.with_suffix('') for p in got if p.suffix.lower() in ps3_packages.ARCHIVES}
            chosen = [d for d in have['dlc'] if d.content_id in wanted or d.path in got
                      or folders & set(d.path.parents)]
            if aside and any(d.home(title) == title for d in chosen):
                if not replace:     # one from RomM turned out to be the game's own
                    return {'status': 'foreign', 'version': now['version']}
                aside = False
            self._install(rom_id, exe, drive, have, version, chosen, replace, aside=aside)
            return {'status': 'ok'}
        except PackageError as e:
            logging.warning(f"[PS3] rom {rom_id}: {e}")
            return {'status': e.why, 'message': str(e), **e.details}
        finally:
            self.progress.pop(rom_id, None)

    def _install(self, rom_id, exe, drive, have, version, dlc, replace=False, progress=None,
                 aside=False):
        state = self.progress[rom_id]
        state.update(state='installing', percent=0, file_name='')
        ra = self._backend._retroarch

        def moved(percent):
            state['percent'] = percent
            if progress:
                progress(percent)
        ps3_install.install(
            exe, drive, have['title_id'],
            dlc if aside else [*([have['game']] if have['game'] else []),
                               *ps3_packages.chain(have['updates'], version), *dlc],
            self._records, replace_foreign=replace, running=ra.ps3_running,
            env=ra._host_subprocess_env(),
            progress=moved, only_extras=aside, **self._windows_target(ra))

    @staticmethod
    def _windows_target(ra):
        if os.name != 'nt':
            return {}
        from romm_sync_engine import windows_rpcs3
        return {'selected': lambda: windows_rpcs3.target(ra)}

    def install_downloaded(self, rom_id, local, progress=None):
        """Install everything that came with a game: its newest update and all
        its own DLC, as for a Switch game. Why it could not be, or ''. A title the
        user made a choice for, or installed without Ludo, is left as it is.
        ``progress(percent)`` follows it."""
        try:
            exe, drive, _why = self._installer()
            have = self._scan(Path(local)) if exe else {}
            if not have.get('title_id') or not (have['updates'] or have['dlc'] or have['game']):
                return ''
            if os.name == 'nt' and self._backend._retroarch.ps3_running():
                return 'Close RPCS3 and RetroArch before installing PS3 packages.'
            ps3_install.recover(drive, self._records)
            if not ps3_install.untouched(self._records, drive, have['title_id']):
                return ''
            self._claim(rom_id)
        except (PackageError, OSError) as e:
            logging.warning(f"[PS3] {local}: {e}")
            return str(e)
        try:
            newest = ps3_packages.newest(have['updates'])
            # One without its licence would refuse the lot. One made for another
            # title is for the user to choose.
            dlc = [d for d in have['dlc'] if (d.licence or not d.licensed)
                   and d.title_id == have['title_id']]
            self._install(rom_id, exe, drive, have, newest, dlc, progress=progress)
            return ''
        except (PackageError, OSError) as e:
            logging.warning(f"[PS3] {local}: {e}")
            return str(e)
        finally:
            self.progress.pop(rom_id, None)

    def path_to_boot(self, g, launch_path, progress=None):
        """(what to launch, why it can't be). A game that is a package runs
        from the drive, and is installed there first if it isn't.
        ``progress(percent)`` follows an install."""
        if self.progress:
            return None, 'Wait for the PS3 update to finish installing before playing.'
        exe, drive, no_rpcs3 = self._backend._retroarch.ps3_installer()
        root = ps3_games.game_root(launch_path) if launch_path else None
        if no_rpcs3 != 'retrodeck' and root and ps3_games.unreadable_dump(root):
            return None, ("This copy of the disc is still encrypted, so no emulator can start "
                          "it. It has to be dumped again with a tool that decrypts it.")
        if not exe:
            if os.name == 'nt' and no_rpcs3 not in ('none', 'too-old'):
                return None, no_rpcs3
            return launch_path, None
        if os.name == 'nt' and self._backend._retroarch.ps3_running():
            return None, 'Close RPCS3 and RetroArch before starting a PS3 game.'
        ps3_install.recover(drive, self._records)
        local = Path(g['local_path'])
        if Path(launch_path or '').suffix.lower() != '.pkg':
            # Downloaded before RPCS3 was here, or by an older Ludo. The disc
            # plays without its updates, so a failure doesn't stop it.
            rom_id = g.get('rom_id')
            if (rom_id not in self._failed and not self._backend._retroarch.ps3_running()
                    and self.install_downloaded(rom_id, local, progress)):
                self._failed.add(rom_id)
            title = _title_id(local)
            if title and root and root.is_dir() and not self._backend._retroarch.ps3_running():
                try:
                    ps3_install.settle_disc(root, drive, title, self._records)
                except OSError as e:
                    logging.warning(f"[PS3] {local}: {e}")
            return launch_path, None
        title = self._scan(local)['title_id']
        if not title:
            return launch_path, None
        folder = Path(drive) / 'game' / title
        if not (folder / 'USRDIR' / 'EBOOT.BIN').is_file():
            why = self.install_downloaded(g.get('rom_id'), local, progress)
            if why:
                return None, why
        if not (folder / 'USRDIR' / 'EBOOT.BIN').is_file():
            return None, 'RPCS3 could not install this game.'
        if os.name == 'nt' and ps3_games.read_sfo(folder / 'PARAM.SFO').get('TITLE_ID') != title:
            return None, 'The installed PS3 game does not match its package.'
        return str(folder), None

    def forget(self, g):
        """Take out what Ludo installed of a game about to be deleted. Saves,
        and what the user installed, stay."""
        local = Path(g.get('local_path') or '')
        if not ps3_games.is_ps3(self._backend._platform_slug_for(g)) or not g.get('local_path'):
            return
        try:
            _exe, drive, _why = self._backend._retroarch.ps3_installer()
            title = self._scan(local)['title_id'] if drive and local.exists() else ''
            if title:
                ps3_install.remove_own(drive, title, self._records,
                                        running=self._backend._retroarch.ps3_running,
                                        **self._windows_target(self._backend._retroarch))
        except (PackageError, OSError) as e:
            logging.warning(f"[PS3] {local.name}: its updates stay installed: {e}")
