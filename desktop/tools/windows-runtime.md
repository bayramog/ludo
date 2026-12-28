# Windows x64 backend

The desktop shell expects `python/python.exe` and `app-src/desktop/backend/server.py` under
Electron's resources directory. This build produces those directories and notices.
The renderer, installer and release workflow are separate.

## Build and exercise it

Use Windows x64 with CPython 3.14 (including pip), Git, CMake, Visual Studio's
C++ workload and 7-Zip. From a clean Ludo checkout in PowerShell run

```powershell
$pin = (Get-Content engine/romm_sync_engine/bin/SIGIL_COMMIT -Raw).Trim()
git clone https://github.com/rommapp/argosy-sigil sigil-build/source
git -C sigil-build/source checkout --detach $pin
git -C sigil-build/source submodule update --init --recursive
python desktop/tools/prepare_windows_runtime.py --sigil sigil-build/source
& desktop/runtime/windows-x64/python/python.exe -B desktop/tests/windows_runtime.py
```

Pass `--output` to stage a fresh directory elsewhere. Existing output is never
overwritten. Keep the tree outside ASAR. The embedded interpreter ignores the
user site, registry and Python environment. It ships without pip. The backend
checks native file hashes and required imports before it announces readiness.

The smoke test starts the real server with only System32 on PATH, calls an RPC
and closes the owner pipe. It also hides each native dependency in turn, checks
ZIP and 7z on Unicode paths, runs the engine's synthetic conversion tests and
restores two saves on a disposable sparse NTFS image. It requires no ROMs,
accounts or running RomM server. A hosted Windows runner has build tools installed,
so a clean Windows 11 installation remains a separate release check.

## RetroBat save paths

Select the RetroArch executable under `RetroBat/emulators` or
`RetroBat/system/emulators`. The installation must contain `retrobat.exe`.
Ludo resolves the saves and BIOS roots from `emulationstation/emulatorLauncher.cfg`
at launch and sync time. A disconnected configured drive stops the affected
operation. Reconnect the drive before retrying.

Ludo uses the system and game settings from `es_settings.cfg`, installed cores
and the state directories in `es_savestates.cfg`. A pinned Ludo core takes
priority. For example, a Game Boy save can live in `saves/gb` and its state
in `saves/gb/libretro.mgba`. A GBA game with the same name keeps a separate
copy in `saves/gba`. The last game to rewrite `retroarch.cfg` cannot choose
the next game's destination.

Cemu, Ryujinx, Eden, PCSX2, ARMSX2, RPCS3 and Xenia keep their own storage
rules. Use RetroBat once to initialize portable profiles and check any reported
folder mismatch before syncing. PPSSPP, xemu and Vita3K use existing save
readers. shadPS4 has path discovery only. Ludo never treats an entire disk
image, shared memory card or NAND as a single game's save.

### PlayStation 3 on Windows

Select RPCS3 for PS3 and choose the installed or portable executable. A missing
pinned build suspends sync. Windows reads `config/vfs.yml` below the data
root, in order of precedence `portable/`, the directory portion of
`RPCS3_CONFIG_DIR` (include a trailing separator for a directory), then the
executable directory. Default `dev_hdd0` and `dev_flash` live under that root.
A custom data folder must match the active root or its config folder.
For RetroBat, run a game there first so the generated VFS matches the
configured PS3 storage. Ludo leaves that file intact.

Use RPCS3’s active player, or specify an existing eight-digit `rpcs3_user`
in the Ludo profile's `[Emulators]` settings. With multiple Ludo profiles,
set a separate RPCS3 user per profile. Ludo passes `--user-id` and syncs only
that user's matching save folders. The RetroArch core keeps its own drive.
Close RPCS3 and RetroArch before restore or package installation.

The embedded runtime runs `test_windows_rpcs3.py` with synthetic data and
the packaged Sigil DLL. For device acceptance, use a disposable profile,
an owned disc dump and a supported package. Check the firmware location,
the selected user, a moved drive, offline USB, and a RomM restore while
RPCS3 is open and after closing it. Verify a second profile and a different
title remain untouched.

### Xbox 360 on Windows

Select a Xenia Canary executable. Current Windows Canary defaults to the
executable directory. Ludo also recognizes an existing Documents/Xenia
installation when there is no local configuration, content or portable
marker. An explicit data directory selects the folder containing
`xenia-canary.config.toml`. The Storage section's `storage_root` must be
absolute when set. A relative `content_root` is based on that storage root.
Ludo passes absolute paths to the selected build and leaves the TOML intact.

For RetroBat, start the game there once to initialize portable storage.
Ludo checks the generated content root against the configured RetroBat
saves directory and uses the game's player-one setting when present.
Otherwise the first signed-in slot wins. A single existing account can
sign in automatically. When several accounts are present, choose one in
Canary. For multiple Ludo profiles, set each profile's `[Emulators]`
`xenia_xuid` to its existing 16-digit hexadecimal account ID.

Use a disposable player and an owned Xbox 360 game for device acceptance.
Check the disc, extracted default.xex and supported game package paths.
Make progress, close Canary, then restore from RomM on a second Windows
installation using the same account. Reopen the save there, advance and
repeat in reverse. Check the displayed save name and progress, plus the
other account, other game and shared DLC. During a second download,
start Canary or disconnect the drive and verify no restore is confirmed.
The runtime runs `test_windows_xenia.py` with synthetic saves and packages.

### RetroBat device checks

The embedded runtime suite runs `test_windows_retrobat.py` with synthetic
folders. For device acceptance, use a disposable profile and two same-named
games on different systems. Alternate launches, change the selected core,
restore a state, and check that only the expected game's files change.

## Refresh dependencies

* Use the same Sigil revision, submodules and header as `scripts/build_sigil.sh`.
  The version string alone cannot identify the V2 sync layout. The DLL is built
  from source with the static MSVC runtime. Sigil and vendored notices are copied
  into `notices/`.
* The CPython embeddable ZIP and [7-Zip Extra](https://www.7-zip.org/download.html)
  are pinned by SHA-256 in `prepare_windows_runtime.py`. Verify new hashes against
  the official release pages. Only the standalone x64 `7za.exe` and its license
  are extracted from Extra. The corresponding [7-Zip source](https://github.com/ip7z/7zip/tree/26.06)
  is available under the terms in that license.
* For the wheel lock, use an empty directory on Windows x64 with CPython 3.14.
  Resolve the engine and desktop requirements with
  `uv pip compile engine/pyproject.toml desktop/backend/requirements.txt --python-version 3.14 --python-platform x86_64-pc-windows-msvc --only-binary :all: --generate-hashes -o resolved.txt`.
  Run `python -m pip download --only-binary=:all: --require-hashes -r resolved.txt -d wheels`.
  Keep each selected distribution's exact version and the matching wheel hash
  from `Get-ChildItem wheels/*.whl | ForEach-Object { python -m pip hash $_.FullName }`
  in `windows-requirements.txt`.
  Check the desktop requirements against both projects' runtime dependencies.
  Rerun the embedded job after any change. Wheel metadata and license files stay
  with their distributions.
