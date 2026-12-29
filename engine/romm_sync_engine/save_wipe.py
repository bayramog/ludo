"""Delete the downloaded games' saves wherever an emulator keeps them: "Log out
& delete downloads and saves".

RetroArch's own save files are not handled here; the caller lists those itself.
This is for what lies elsewhere or in folders: standalone emulators' data, and
the drives, cards and folders of cores that keep saves their own way.

Only saves of games Ludo has downloaded are touched, and only the ones it would
sync: the current profile's user or account. Where several games share a card or
a drive, only the game's own part goes. What can't be told apart stays, and is
reported.
"""
import copy
import logging
import re
import shutil
from pathlib import Path

from . import (cemu_saves, emulator_saves, folder_saves, pcsx2_standalone, profiles,
               ps2_memcard, ps3_games, ps3_link, retrodeck_vita3k, retrodeck_xemu,
               ryujinx, shadps4, sigil_saves, title_ids, vita_games, xbox_saves, xenia)

_VMU_SIZE = 0x20000
_VMU_DIRECTORY = (241 * 512, 254 * 512)
_VMU_FILE_TYPES = (0x33, 0xCC)      # data, game; 0 is a free entry


def busy(sync):
    """The emulator that is open and may be writing saves, by name, or ''."""
    checks = (
        ('RetroArch', sync.is_retroarch_running),
        ('Eden', emulator_saves.eden_is_running),
        ('Ryujinx', emulator_saves.ryujinx_is_running),
        ('Cemu', emulator_saves.cemu_is_running),
        ('xemu', xbox_saves.is_running),
        ('RPCS3', ps3_games.is_running),
        ('Xenia', xenia.is_running),
        ('Vita3K', retrodeck_vita3k.is_running),
        ('shadPS4', shadps4.is_running),
        ('PPSSPP', sync._ppsspp_standalone_running),
    )
    return next((name for name, up in checks if up()), '') or (
        sync._pcsx2_running() or sync._dolphin_running())


def wipe(sync):
    """Delete them. Returns (how many saves went, [what was left alone])."""
    return _Wipe(sync).run()


def _versions(game):
    """The game as its tile has it, then each other version of it on disk."""
    yield game
    rows = {str(s.get('id')): s for s in game.get('_sibling_files') or []
            if isinstance(s, dict)}
    for key, v in (game.get('_variant_downloads') or {}).items():
        local = v.get('local_path') if isinstance(v, dict) else None
        if local and local != game.get('local_path') and str(key).isdigit():
            yield {**game, 'rom_id': int(key), 'local_path': local,
                   'file_name': v.get('file_name') or Path(local).name,
                   'romm_data': rows.get(str(key)) or {}, '_variant_downloads': {}}


class _Wipe:
    PLATFORMS = ('psp', '3ds', 'wii', 'xbox', 'ps3', 'psvita', 'xbox360', 'ps4',
                 'wiiu', 'switch', 'ps2', 'dreamcast')
    AT_ONCE = ('switch', 'ps2', 'dreamcast')    # looked through once for all games

    def __init__(self, sync):
        self.games = [v for g in sync.get_games() or [] if g.get('is_downloaded')
                      for v in _versions(g)]
        # The manager's own finders, seeing every version on disk as a game.
        self.sync = copy.copy(sync)
        self.sync.get_games = lambda: self.games
        self.sync._tile_index = None
        self.sync._title_id_index = None
        self.deleted, self.kept = 0, []

    def run(self):
        from . import sync_core     # which imports this module
        by_platform = {}
        for game in self.games:
            by_platform.setdefault(sync_core._platform_of(game), []).append(game)
        for platform in self.PLATFORMS:
            games = by_platform.get(platform)
            if not games:
                continue
            handler = getattr(self, f'_{platform}')
            if platform in self.AT_ONCE:
                self._try(platform, handler, games)
                continue
            for game in games:
                self._try(game.get('name') or game.get('file_name') or platform,
                          handler, game['rom_id'])
        return self.deleted, list(dict.fromkeys(self.kept))

    def _try(self, name, step, *args):
        try:
            step(*args)
        except Exception as e:      # one odd save must not keep the others here
            logging.error(f"Save wipe: {name}: {e}", exc_info=True)
            self.kept.append(str(name))

    def _remove(self, *paths):
        """Delete these folders; one save, however many it takes."""
        gone = False
        for path in paths:
            path = Path(path)
            if path.is_symlink() or not path.exists():
                if path.is_symlink():
                    logging.warning(f"Save wipe: {path} is a link, left alone")
                    self.kept.append(path.name)
                continue
            shutil.rmtree(path)
            gone = True
            logging.info(f"Save wipe: deleted {path}")
        self.deleted += gone

    def _title(self, rom_id, platform, shape):
        """The game's id if it can be read and looks like one. Never a guess:
        an empty one would match every game's folder."""
        found = self.sync._disc_game(rom_id, platform)
        title = str(found[0].title_id or '').upper() if found else ''
        return title if re.fullmatch(shape, title) else None

    # ── one folder or more per game ──────────────────────────────────────
    def _psp(self, rom_id):
        serial = str(self.sync._rom_save_id(rom_id, 'psp') or '').upper()[:9]
        if re.fullmatch(r'[A-Z]{4}\d{5}', serial):
            for savedata in self.sync._psp_savedata_dirs():
                self._remove(*folder_saves.psp_folders(savedata, serial))

    def _3ds(self, rom_id):
        key = self.sync._title_id_key(self.sync._rom_save_id(rom_id, '3ds'))
        if not re.fullmatch(r'[0-9A-F]{16}', key or ''):
            return
        for card in folder_saves.n3ds_sd_roots(self.sync._folder_save_roots()):
            unit = folder_saves.n3ds_units(card).get(key)
            if unit:
                self._remove(*folder_saves._n3ds_folders(unit).values())

    def _wii(self, rom_id):
        found = self.sync._wii_game(rom_id)
        if not found:
            return
        category, _, code = found[0].save_id.lower().rpartition('/')
        if re.fullmatch(r'[0-9a-f]{8}', code):
            self._remove(*self.sync._core_save_dirs(
                'User', 'Wii', 'title', category or '00010000', code, 'data'))

    def _ps3(self, rom_id):
        found = self.sync._disc_game(rom_id, 'ps3')
        if not found:
            return
        names = ps3_games.titles(found[1])
        with ps3_link.LOCK:
            for base in self.sync._ps3_bases():
                serial = ps3_games.save_id(found[0].title_id, names,
                                           ps3_games.saves_under(base))
                if re.fullmatch(r'[A-Z]{4}\d{5}', serial):
                    self._remove(*ps3_games.save_folders(base, serial))

    def _psvita(self, rom_id):
        title = self._title(rom_id, 'psvita', r'[A-Z]{4}\d{5}')
        if not title:
            return
        for base in [retrodeck_vita3k.data_dir(),
                     *self.sync._core_save_dirs(vita_games.CORE_DIR)]:
            save = base and vita_games.save_folder(base, title)
            if save:
                self._remove(save)

    def _xbox360(self, rom_id):
        title = self.sync._xbox360_title(rom_id)
        if not re.fullmatch(r'[0-9A-F]{8}', title or ''):
            return
        for base in dict.fromkeys((self.sync._xenia_data_dir(), xenia.data_dir(None))):
            saves = base and xenia.save_folder(base, title)
            if saves:
                self._remove(saves, xenia._headers_of(saves))

    def _ps4(self, rom_id):
        title = self.sync._ps4_title(rom_id)
        if not re.fullmatch(r'[A-Za-z0-9_-]{4,}', title or ''):
            return
        for base in dict.fromkeys((
                shadps4.data_dir(f'flatpak:{shadps4.APP_ID}'), self.sync._shadps4_data_dir(),
                shadps4.core_data_dir(self.sync._xbox_system_dir()))):
            saves = base and shadps4.save_folder(base, title)
            if saves:
                # With what a restore cut short left beside it.
                self._remove(saves, *saves.parent.glob(f'{title}.ludo-*'))

    def _wiiu(self, rom_id):
        title = self.sync._wiiu_title_id(rom_id)
        if not re.fullmatch(r'0005[0-9A-F]{12}', title or ''):
            return
        for inst in cemu_saves.installs(self.sync._cemu_executable() or None):
            pid = profiles.cemu_account(inst)
            if isinstance(pid, dict):       # this profile never played there
                continue
            self._wiiu_unit(inst.mlc, title,
                            cemu_saves.active_account(inst) if pid is None else pid)
        option = self.sync.retroarch.core_option(cemu_saves.CORE_DIR, 'cemu_account')
        for folder in self.sync._core_save_dirs(cemu_saves.CORE_DIR):
            inst = cemu_saves.core_install(folder)
            self._wiiu_unit(inst.mlc, title, cemu_saves.core_account(inst, option))

    def _wiiu_unit(self, mlc, title, pid):
        unit = cemu_saves.unit(mlc, title, pid)
        user = unit['account'].parent
        others = [d for d in (user.iterdir() if user.is_dir() else ())
                  if d not in (unit['account'], unit['common']) and d.is_dir()
                  and any(f.is_file() for f in d.rglob('*'))]
        # "common" belongs to every account that has played the game.
        self._remove(unit['account'], *([] if others else [unit['common']]))

    # ── Xbox: every game's saves on one drive ────────────────────────────
    def _xbox(self, rom_id):
        found = self.sync._disc_game(rom_id, 'xbox')
        if not found:
            return
        game, disc = found
        if not re.fullmatch(r'[0-9A-Fa-f]{8}', game.save_id or ''):
            return
        folders = self.sync._core_save_dirs(xbox_saves.HAKUX_NAME, xbox_saves.HAKUX_HDD)
        images = {p.resolve(): p for p in [*self.sync._xbox_images(rom_id), *folders]}
        for image in images.values():
            if image.is_dir():
                self._remove(xbox_saves._title_folder(image, game.save_id))
                continue
            try:
                if xbox_saves.clear_image(image, game, disc):
                    self.deleted += 1
                    logging.info(f"Save wipe: cleared {game.save_id} on {image}")
            except (sigil_saves.SigilError, OSError) as e:
                logging.error(f"Save wipe: {game.save_id} on {image}: {e}")
                self.kept.append(f'xemu ({image.name})')

    # ── Switch: by title id, in whichever emulator has it ────────────────
    def _switch(self, games):
        titles = set()
        for game in games:
            data = game.get('romm_data') or {}
            for value in (self.sync._rom_save_id(game['rom_id'], 'switch'),
                          data.get('title_id'), data.get('save_target'),
                          title_ids.title_id_from_name(
                              game.get('file_name') or data.get('fs_name') or '')):
                key = self.sync._title_id_key(value)
                if key and title_ids.is_switch_title_id(key):
                    titles.add(key)
        shared = profiles.profiles_in_use()     # a console save is every profile's
        override = self.sync._eden_data_override()
        for title, folder in emulator_saves.eden_save_folders(override):
            if title in titles:
                self._remove(folder)
        base = ryujinx.data_dir()
        if base is None:
            return
        user = profiles.ryujinx_user()
        if user and 'error' in user:
            return
        user_id = user['user_id'] if user else ryujinx.current_user(base)
        for title, parts in ryujinx.save_parts(base, user_id).items():
            if title not in titles:
                continue
            for part, folder in parts.items():
                if part == 'device' and shared:
                    continue
                # The folder itself is in Ryujinx's index: empty it, keep it.
                self._empty(folder / '0')
                self._remove(folder / '1')

    def _empty(self, folder):
        entries = list(folder.iterdir()) if folder.is_dir() else []
        for entry in entries:
            if entry.is_dir() and not entry.is_symlink():
                shutil.rmtree(entry)
            else:
                entry.unlink()
        if entries:
            self.deleted += 1
            logging.info(f"Save wipe: emptied {folder}")

    # ── cards shared by every game ───────────────────────────────────────
    def _ps2(self, games):
        """The cards the user's own games are on. A game started by Ludo has a
        card to itself in RetroArch's save folder."""
        folders = []
        system = self.sync._xbox_system_dir()
        if system:
            folders.append(system / 'pcsx2' / 'memcards')
        for executable, key in ((retrodeck_xemu.EXECUTABLE, pcsx2_standalone.KEY),
                                ('flatpak:', pcsx2_standalone.KEY),
                                ('', pcsx2_standalone.KEY), ('', pcsx2_standalone.ARMSX2_KEY)):
            data = pcsx2_standalone.data_dir(executable, key)
            folders.append(pcsx2_standalone.folders(data)['MemoryCards'])
        cards = {c.resolve(): c for f in folders if f.is_dir()
                 # and Ludo's copies of a card it wrote to, from beside it
                 for c in (*sorted(f.glob('*.ps2')), *f.glob('*.ps2.backup'),
                           *f.glob('*.ps2.local-*'))
                 if c.is_file() and not c.is_symlink()}
        if not cards:
            return
        ids = {i for i in (self.sync._rom_save_id(g['rom_id'], 'ps2') for g in games) if i}
        for path in cards.values():
            try:
                self.deleted += ps2_memcard.delete_saves(path, ids)
            except (ps2_memcard.CardError, OSError) as e:
                logging.error(f"Save wipe: {path}: {e}")
                self.kept.append(f'PS2 ({path.name})')

    def _dreamcast(self, games):
        """Flycast's shared cards name no game Ludo could go by, so they stay."""
        system = self.sync._xbox_system_dir()
        for card in sorted((system / 'dc').glob('vmu_save_*.bin')) if system else ():
            data = card.read_bytes()
            entries = data[slice(*_VMU_DIRECTORY)]
            if len(data) == _VMU_SIZE and any(
                    entries[i] in _VMU_FILE_TYPES for i in range(0, len(entries), 32)):
                logging.warning(f"Save wipe: {card} is shared by every game, left alone")
                self.kept.append(f'Dreamcast ({card.name})')
