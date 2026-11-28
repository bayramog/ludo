# EMU-raine / #212

Status: **implemented-automated (states only), acceptance partial**.
Variants: `neogeo`, `neogeocd`. Battery saves remain unknown/refused.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Raine.Generator.cs)
selects `raine.exe` (fallback `raine32.exe`), edits
`config/raine32_sdl.cfg`, and forces `[neogeo] shared_saveram=0`. It sets
ROM/BIOS/screenshot directories, not a demonstrated effective save/state root.
Disabling shared saveram does not establish native filenames or Neo Geo CD
memory-card ownership.

The second pass pins **Raine 0.97.5** at
`eba156164353443bdc7647c5e138edfe6cca7e8b`.
[Native Windows root initialization](https://github.com/zelurker/raine/blob/eba156164353443bdc7647c5e138edfe6cca7e8b/source/raine.c)
sets `dir_cfg.exe_path` from the executable path (or CWD for a bare executable
name); the pinned launcher fixes both to its configured `raine` folder.
[savegame.c](https://github.com/zelurker/raine/blob/eba156164353443bdc7647c5e138edfe6cca7e8b/source/savegame.c)
names states from `current_game->main_name`, not the content basename:
`savegame/<name>.sv0` through `.sv9` for Neo Geo,
`savegame/ncd_<name>.sv0` through `.sv9` for Neo Geo CD.
Native states are gzip streams (`gzopen(..., "wb9")`).
The shared rule table preserves those bytes without transcoding; it requires
exact `0.97.5` version identities, caller-evidenced native game name and exclusive
filename ownership. No in-core decode/load or cross-version/OS claim is made.
The same version evidence does not enable unknown native builds.

[neocd.c](https://github.com/zelurker/raine/blob/eba156164353443bdc7647c5e138edfe6cca7e8b/source/neocd/neocd.c)
settles the native save paths but also exposes why raw save adapters are unsafe:
`savedata/<name>.saveram` when `shared_saveram=0` can initially load
`savedata/neogeo.saveram`. Card files are `savedata/<name>-neogeo.bin` (Neo Geo)
or `savedata/<name>.bin` (CD), with fallback to content-local `memcard.bin`.
A per-game filename is not proof that all contained entries belong to that game.
All battery/card operations stay unknown and refuse before writes; neither a
shared-saveram setting nor `exclusive=True` authorizes whole-card/container copies.
No whole `savedata` tree is synchronized.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping per variant | automated-only | Configured executable folder and source-native roots/naming implemented; actual binary/hash, native game-name collection and mapping remain open. |
| Owned save discovery/upload/restore | open | Native battery/card paths established, but shared fallback contents require format-aware extraction. Both variants refuse raw save writes. |
| States, slots, compression, compatibility or native N/A | automated-only | Both native naming schemes and every slot 0-9 preserve gzip bytes through exact-file envelopes. Native loading/compatibility remains open; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence per variant | automated-only | Both systems cover every native slot, gzip preservation, writer/failed-write/version refusal and unchanged shared save sentinels. Live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
