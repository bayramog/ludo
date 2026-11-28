# CORE batch B3: automated contracts, not Windows support

Researched 2026-11-28 against integration base `7c09876`. No emulator/core
binary, Windows device, Linux transfer or RomM server was used. All 25 issues
remain **partial acceptance**. Their individual assessments are in
`status/CORE-<issue-number>.md`. Source revisions below are research pins,
**not the versions shipped in or installed by RetroBat 8.3.1**.

## Shared implementation and boundaries

`retroarch_saves.core_artifact_paths` is an opt-in filename/path seam in the
existing shared engine. It reuses `effective_directories`, `portable_member`
and the snapshot bank's `state_suffix`; it neither registers a new installation
capability nor changes legacy desktop/Decky discovery or RomM's wire format.
There is no shell branching or automatic migration.

The caller must supply the selected installation's generated RetroArch config,
actual runtime `library_name`, actual loaded content member, explicit fallback
roots (or `{}`), and resolved session/profile directory settings. The library
name is not inferred from a DLL ID or `.info` display name. Core, content-folder,
game and include overrides remain read-only; session settings win. Unknown
roots fail explicitly. A playlist uses its own stem only if it was actually
loaded; an extracted/selected disc member uses that member's stem. Region,
RomM file ID and versions still belong to `SaveIdentity`, not a guessed slug.

Known per-content saves retain their native suffix; quick slot `0` is `.state`,
numbered slots are `.stateN`, auto is `.state.auto`, and the associated
thumbnail is the complete state filename plus `.png`. This resolves possible
locations, not whether auto saving, thumbnails or serialization are enabled
and working on a particular binary. A missing file is not proof of a missing
native feature. MAME driver-specific states are conservatively refused.

The existing `FileSaveAdapter` still requires exclusive per-game ownership and
exact member/runtime/core/version/format/slot identity, rejects unevidenced
cross-OS transfers, and stages/backups before writing. Paired states/thumbnails
use existing `replace_artifacts`, which stages both, rolls back a failed second
replacement, and retains recovery backups. No memory card, writable disk,
NAND, SD image, cassette collection or whole MAME tree is admitted by the new
resolver. A caller cannot request those as `.srm` to obtain a raw fallback.
Core options and compression/native codec compatibility must be recorded
before native transfers; identical names alone establish nothing.

## RetroBat 8.3.1 paths and overrides

Pinned RetroBat revision:
[`ec36b1310a72c9ba5cd159525f96bbf0246170aa`](https://github.com/RetroBat-Official/retrobat/tree/ec36b1310a72c9ba5cd159525f96bbf0246170aa).
The committed [manifest](sources/es_systems-8.3.1.cfg) is checked independently
against every table variant in `test_core_b3_layouts.py`.

The pinned [launcher template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/emulatorLauncher.cfg)
sets `saves=.\..\saves` relative to `emulationstation`.
The pinned [RetroArch template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/retroarch/retroarch.cfg)
sets save directory `:\saves` relative to RetroArch, core sorting true,
state directory empty, state sorting false, auto overrides true, state
compression and thumbnails true. **Those are pre-launch templates, not
effective emulatorLauncher output.** In particular an empty state root must
not silently become a guessed `saves/<system>` directory.

The researched [generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/LibRetro.Generator.cs)
sets save root to configured `saves/<system>` (modern `mame` uses `saves`),
disables save sorting except Dolphin, and delegates state paths to
[`EsSaveStatesExtensions.GetSavePath`](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/EsSaveStatesExtensions.cs).
That helper uses frontend state directory/default-core rules, falling back
to `saves/<system>`. **This is a later source snapshot, not an established
8.3.1 generator pin.** The 8.3.1 effective generator/version and state rules
remain open. Fixtures model explicit generated roots and overrides; production
must read actual generated config/launch session, not hardcode this snapshot.

The pinned [core-option template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/retroarch/retroarch-core-options.cfg)
provides important counterexamples to generic SRAM assumptions:

- `gba_use_mednafen_save_method=mednafen`; the resolver requires the effective
  option and core-computed ROM MD5. `libretro` instead selects `.srm`.
- `kronos_use_beetle_saves=enabled`; Kronos's documented default
  `kronos/{saturn,stv}` is not sufficient to determine this release's saves.
- Beetle Saturn `shared_int` and `shared_ext` are enabled: `.bkr`/`.bcr`
  cannot be treated as exclusive per-game files by default.
- Beetle PSX HW shared cards are disabled and card-0 method is `libretro`,
  but card formats/options still require game-aware handling, not raw replacement.
- hatariB writable floppy saving is enabled; hard disk is initially `<none>`
  and read-only. Other settings can introduce shared disk/NVRAM storage.
- melonDS DS homebrew/DSi SD cards are enabled and NAND is `dsi_nand.bin`;
  their bytes and indexes are not ordinary cartridge SRAM.

## Per-core authoritative research

Documentation links below pin libretro/docs revision
`f25e7dda983271162e4bbb8ca247129d361f8f77`. Metadata links pin
libretro-core-info `eac3a2784d428444aa2bd472039b5c5540141af1`.
Declarations describe those source snapshots only; absence of a field is not
native absence. No issue is closed as native-not-applicable.

| Issue / core | Source | Evidenced layout / conservative boundary |
| --- | --- | --- |
| #70 hatari | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/hatari.md) | States declared; disk writes/config/HDD are not per-content SRAM. Save naming/ownership open; refuse bulk disks. |
| #71 hatarib | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/hatarib.md) | Modified floppy copies/overlays go to save root; `hatarib.nvram` in system root; HDD supported. Names and ownership open; states only. |
| #72 holani | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/holani.md) | States named by content; Saves marked supported but battery filename absent. Save remains unknown, not N/A. |
| #73 jollycv | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/jollycv.md) | `.srm`, frontend states, both ColecoVision/CreatiVision variants; actual cartridge support remains live-open. |
| #74 kronos | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/kronos.md) | Default `kronos/saturn` or `kronos/stv`; share-with-Beetle changes naming. Shared backup storage refused. States documented unstable. |
| #75 m2000 | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/m2000.md) | `Default.cas` created without content; cassette can contain multiple programs, not a ROM-specific battery file. States declared. |
| #76 mame | [metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/mame_libretro.info) | Metadata lists STATES/NVRAM/INPUT/SNAPS/CFG/MEMCARD/DIFF under `SAVEDIR/mame`; do not copy a whole shared tree. Exact native names/casing, driver/content ownership and serialization remain unknown for all 48 variants. |
| #77 mame2000 | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/mame2000.md) | Docs list states and no frontend Saves; this is not proof that native NVRAM is absent. Driver/version state and NVRAM layout open. |
| #79 mame2003_midway | [metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/mame2003_midway_libretro.info) | Basic serialization declared; no established Midway-specific NVRAM/driver ownership. Refuse generic saves/states rather than reuse MAME2003 assumptions. |
| #81 mame2010 | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/mame_2010.md), [metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/mame2010_libretro.info) | Save root includes `mame2010/{nvram,memcard,image,cfg,...}`. Metadata explicitly says `savestate=false`; resolver refuses states, installed binary still open. |
| #82 mame2014 | [pinned options](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/retroarch/retroarch-core-options.cfg) | Inventory/options exist, but no `mame2014_libretro.info` at researched metadata revision. Do not alias to MAME2015/2016. Core version, names, ownership and serialization unknown. |
| #84 mednafen_gba | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/beetle_gba.md), [source](https://github.com/libretro/beetle-gba-libretro/blob/b158166237b17253188cfdbe73a8a0b9fe4b3a8c/libretro.cpp) | Mednafen mode: `<stem>.<ROM-MD5>.sav/.eep`; libretro mode: `.srm`. Unknown mode/hash refused, not computed from archive bytes. |
| #85 mednafen_lynx | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/beetle_lynx.md) | State suffix documented; battery location not established. Save stays unknown. |
| #86 mednafen_ngp | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/beetle_neopop.md), [source](https://github.com/libretro/beetle-ngp-libretro/blob/a50d5ac288a81f2104ddf43195a4efdd15c72227/libretro.c) | `<stem>.flash` in frontend save root; both monochrome/color variants, no SRAM relabeling. |
| #87 mednafen_pce | [source](https://github.com/libretro/beetle-pce-libretro/blob/974fe085a9842be2069afc95beaf469a90e9ae44/libretro.cpp) | `RETRO_MEMORY_SAVE_RAM` exports cartridge/CD backup RAM to frontend `.srm`; actual CD/member/options compatibility open. |
| #88 mednafen_pce_fast | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/beetle_pce_fast.md) | `.srm` and frontend states; both cartridge/CD variants. No claim of interoperability with non-fast PCE. |
| #89 mednafen_pcfx | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/beetle_pc_fx.md) | `.srm` and states documented; no bulk external-card adapter. |
| #90 mednafen_psx_hw | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/beetle_psx_hw.md) | Cards in frontend save root; state suffixes. All card restore refused by this seam, existing game-aware codec needs native evidence. |
| #91 mednafen_saturn | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/beetle_saturn.md) | `.bkr`, `.bcr`, `.smpc`; shared internal/external template defaults. Exact shared basename/merge and RTC ownership open; refuse generic save. |
| #92 mednafen_snes | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/beetle_bsnes.md), [source](https://github.com/libretro/beetle-bsnes-libretro/blob/5f05e4c785e936c928ac468e129c55b6f08592cb/libretro.cpp) | `.srm` and `.rtc`; actual library is `Mednafen bSNES`, not metadata display name `Beetle bsnes`. |
| #93 mednafen_supergrafx | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/beetle_sgx.md) | `.srm`, states; Force SuperGrafx modes have incompatible states. Filename resolution does not authorize mode conversion. |
| #94 mednafen_vb | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/beetle_vb.md) | `.srm`, states; only cartridges providing battery storage produce saves. |
| #95 mednafen_wswan | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/beetle_cygne.md) | `.srm`, states; both WonderSwan/Color variants retain exact member identity. |
| #96 melonds | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/melonds.md), [source](https://github.com/libretro/melonDS/blob/4081e8358e66f1ea11879560be6b813dfeaab75a/src/libretro/libretro.cpp) | Source writes `<stem>.sav` to `GET_SAVE_DIRECTORY`, contrary to doc's cache heading. Slot-2 `.srm` ownership remains open. |
| #97 melondsds | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/melonds_ds.md) | Cartridge `.srm`; SD images/indexes and DSiWare `.public/.private/.banner.sav` refused. Legacy melonDS states explicitly cannot migrate; NAND/title/MAC identity remains open. |

## Verification and recovery

`engine/tests/test_core_b3_layouts.py` independently reads the pinned XML and
exercises all 81 assigned variants, layered roots, slots 0/1/42/auto, native
suffix fixtures, unknown roots/modes/hashes, shared-container refusals, exact
loaded member selection, two installations and session precedence. Byte
transport uses existing versioned adapters; cross-OS/version mismatches fail
before writes. A paired replacement failure preserves old state/PNG and an
unrelated card. These are synthetic bytes, not playable emulator states.

After a failed restore, close the owning emulator and preserve any
`.backup-*` / `.local-*` recovery copies before restoring the original
filename. Existing F3-01/F3-02 documents describe crash/rollback boundaries.
No save migration is introduced here. Native restore/rollback, simultaneous
external launcher exclusion, NTFS sharing/junctions, power loss, exact
Windows/Linux version pairs and real in-core load/resume remain open.
Verification outcomes and commits are recorded in the batch result log;
individual status documents do not assert a passing Windows CI/device run.

Local verification: macOS/Darwin arm64, CPython 3.13.16, integration base
`7c09876` plus this batch's changes. No desktop/UI files changed.

| Command | Result |
| --- | --- |
| `python3.13 -m venv .venv && .venv/bin/pip install -q -e engine && .venv/bin/pip install -q -e 'app[test]'` | Passed. |
| `.venv/bin/python engine/tests/test_core_b3_layouts.py` | Passed: 6 tests, all 25 cores / 81 manifest variants exercised; no skips. |
| `cd app && ../.venv/bin/pytest -q` | Failed: 29 failed, 622 passed, 3 skipped (153.42 seconds). |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | Blocked: exit 2, nine pre-existing integration test files are unclassified in `test-platforms.json`. New fixture is registered. |
| Direct fallback using `scripts.test_support.run_child` for every engine script | 102 scripts executed with existing isolated-profile/output gates: 87 passed, 15 failed; not a passing suite. |
| `.venv/bin/python -m unittest discover -s scripts/tests -p test_test_runner.py -q` | Failed: 25 passed, 2 failed because the same pre-existing classification gap prevents entrypoint/filter checks. |
| `.venv/bin/python -m compileall -q engine/romm_sync_engine/retroarch_saves.py engine/tests/test_core_b3_layouts.py` | Passed. |
| `git diff --check` / staged whitespace check | Passed. |

The following results describe the first pass, before the integration merge.
They are superseded by the second-pass verification below.

The user-supplied six-failure historical baseline is not the full behavior of
this integrated checkout. The runner now inventories 102 scripts and refuses
unclassified entries before execution. These nine pre-existing gaps were
confirmed against `git show 7c09876:scripts/test-platforms.json` and were not
reclassified without native-platform evidence:
`test_emudeck_windows`, `test_es_de`, `test_frontend_metadata`,
`test_frontend_sync_safety`, `test_retroarch_roundtrips`,
`test_retrobat_export`, `test_retrobat_inventory`, `test_save_adapters`,
`test_windows_lifecycle`.

The direct fallback failures were `test_bios_readiness_sigil`,
`test_dreamcast_sync`, `test_emulator_saves_process`,
`test_frontend_sync_safety`, `test_play_sessions_linux_boot`,
`test_retroarch_process_detect`, `test_retroarch_roundtrips`,
`test_retrobat_export` (unexpected skip), `test_save_adapters`,
`test_save_convert` (unexpected skip), `test_server_delete`,
`test_sigil_saves` (zero-test gate), `test_switch_content_sigil`,
`test_title_ids_sigil`, `test_windows_lifecycle`. All 15 failures recur when
loading the unchanged base `retroarch_saves.py`; this is a failure comparison,
not a complete unmodified-checkout baseline. Some native-harness assertion
counts differ with import timing. The affected RetroArch/save-adapter fixture
failure counters match the base-module comparison.

A second complete backend run loading that unchanged base module reproduced
the **same 29 failing cases, 622 passes and 3 skips** (150.86 seconds).
Most failures involve the pre-existing missing backend `_update_restriction`,
plus installation/release/path fixture contracts. No backend or existing
test behavior was changed to suppress them. No Windows CI run was dispatched,
no network writes were performed, and no desktop/Decky build was required.

## Second-pass review

Merged integration tip `d475caa2363eaca645fdc79abdf3bbd79fc07a2a` without
discarding either intent: core filename resolution remains opt-in, while
artifact replacement is imported from the integration-owned `save_adapters`.
The batch's failure-injection fixture now patches that actual writer, rather
than the removed RetroArch-local implementation. First merged verification:
backend 718 passed; engine 100 selected files, 93 passed, the six inherited
macOS groups failed plus that batch fixture, two documented native exclusions.
All six inherited groups were reproduced read-only in the integration
worktree at the same tip; none is in batch-owned files.

Save-name/byte-transport cases now enumerate every admitted format for every
manifest-checked variant, instead of maintaining a second handwritten variant
table. Expected filenames remain independent of the production templates.
Relative fallback roots and non-component library names are refused. An
archive-qualified `archive.zip#member` path is also refused: the caller must
resolve the actual member, not let a ZIP pseudo-path become a guessed stem or
content-directory override. No new writer or shared-container adapter was
added.

Common frontend filenames are grounded in RetroArch 1.22.2
[`runloop_path_set_names` and `runloop_get_savestate_path`](https://github.com/libretro/RetroArch/blob/v1.22.2/runloop.c#L7615-L7644):
the former appends `.srm`/`.state`, the latter leaves zero unnumbered,
appends positive slots and maps negative slots to `.auto`. The caller uses
the existing bank's `auto` identity, not an arbitrary negative slot string.
[`task_save.c`](https://github.com/libretro/RetroArch/blob/v1.22.2/tasks/task_save.c#L1124-L1178)
passes the complete state path to thumbnail generation. These are source
contracts, not a claim that every core binary can serialize every game.
The pinned RetroBat
[`build.ini`](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/build.ini)
requests RetroArch 1.22.2 but downloads emulatorLauncher from a moving
`continuous` URL. That source does not provide an immutable 8.3.1 launcher
commit; the effective installed/generated config remains required.
