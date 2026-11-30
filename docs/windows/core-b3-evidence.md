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
native feature. Modern MAME/Midway frontend paths do not include native
driver `.sta` or autosave containers. MAME2000/2010 frontend states and
unidentified MAME2014 states are explicitly refused.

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
| #72 holani | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/holani.md), [second-pass source](#second-pass-source-findings) | States named by content; source exports no frontend SaveRam/RTC despite the docs' Saves marker. Explicit refusal, not hardware/native N/A. |
| #73 jollycv | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/jollycv.md) | `.srm`, frontend states, both ColecoVision/CreatiVision variants; actual cartridge support remains live-open. |
| #74 kronos | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/kronos.md) | Default `kronos/saturn` or `kronos/stv`; share-with-Beetle changes naming. Shared backup storage refused. States documented unstable. |
| #75 m2000 | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/m2000.md) | `Default.cas` created without content; cassette can contain multiple programs, not a ROM-specific battery file. States declared. |
| #76 mame | [metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/mame_libretro.info), [second-pass source](#second-pass-source-findings) | Frontend serialization implemented; paths covered for all 48 variants, driver behavior live-open. Source uses lowercase `mame/{cfg,diff,nvram,input,states,snaps}`; BIOS/software/device-dependent NVRAM is not exclusive content storage and remains refused. |
| #77 mame2000 | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/mame2000.md), [second-pass source](#second-pass-source-findings) | Source serialization callbacks are stubs despite docs' States marker. Native `mame2000/nvram/<driver>.nv` and memcards exist; refuse frontend states and native driver-shared storage, not native N/A. |
| #79 mame2003_midway | [metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/mame2003_midway_libretro.info), [second-pass source](#second-pass-source-findings) | Midway source implements frontend serialization. Native NVRAM uses `mame2003/nvram/<driver>.nv`, sharing another core's namespace; refuse native saves/cards/diffs while resolving possible frontend states. |
| #81 mame2010 | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/mame_2010.md), [metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/mame2010_libretro.info) | Save root includes `mame2010/{nvram,memcard,image,cfg,...}`. Metadata explicitly says `savestate=false`; resolver refuses states, installed binary still open. |
| #82 mame2014 | [pinned options](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/retroarch/retroarch-core-options.cfg) | Inventory/options exist, but no `mame2014_libretro.info` at researched metadata revision. Do not alias to MAME2015/2016. Core version, names, ownership and serialization unknown. |
| #84 mednafen_gba | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/beetle_gba.md), [source](https://github.com/libretro/beetle-gba-libretro/blob/b158166237b17253188cfdbe73a8a0b9fe4b3a8c/libretro.cpp) | Mednafen mode: `<stem>.<ROM-MD5>.sav/.eep`; libretro mode: `.srm`. Unknown mode/hash refused, not computed from archive bytes. |
| #85 mednafen_lynx | [docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/beetle_lynx.md), [second-pass source](#second-pass-source-findings) | State suffix documented; source exposes only system RAM, not frontend battery/RTC. Explicit source-specific refusal, not hardware/native N/A. |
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

First-pass local verification: macOS/Darwin arm64, CPython 3.13.16, integration base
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
[`runloop_path_set_names`](https://github.com/libretro/RetroArch/blob/v1.22.2/runloop.c#L8141-L8157)
and [`runloop_get_savestate_path`](https://github.com/libretro/RetroArch/blob/v1.22.2/runloop.c#L7615-L7644):
the former appends `.srm`/`.state`, the latter leaves zero unnumbered,
appends positive slots and maps negative slots to `.auto`. The caller uses
the existing bank's `auto` identity, not an arbitrary negative slot string.
[`task_save.c`](https://github.com/libretro/RetroArch/blob/v1.22.2/tasks/task_save.c#L1124-L1178)
passes the complete state path to thumbnail generation. These are source
contracts, not a claim that every core binary can serialize every game.
[`task_screenshot.c`](https://github.com/libretro/RetroArch/blob/v1.22.2/tasks/task_screenshot.c#L318-L328)
appends `.png` to that complete path.
The pinned RetroBat
[`build.ini`](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/build.ini)
requests RetroArch 1.22.2 but downloads emulatorLauncher from a moving
`continuous` URL. That source does not provide an immutable 8.3.1 launcher
commit; the effective installed/generated config remains required.

## Second-pass source findings

These are immutable source pins read publicly on 2026-11-28, not installed
RetroBat core versions. Where source and a docs/metadata feature checkmark
disagree, source bounds the opt-in resolver. Native behavior still requires
the exact Windows binary and game/driver/version identity.

| Issue | Source pin / anchors | Newly settled facts and implementation |
| --- | --- | --- |
| #76 | `libretro/mame` `5f5a07748ce5c239c4118463ce8e6473743d4859`: [frontend callbacks](https://github.com/libretro/mame/blob/5f5a07748ce5c239c4118463ce8e6473743d4859/src/osd/libretro/libretro-internal/libretro.cpp#L1002-L1064), [native root options](https://github.com/libretro/mame/blob/5f5a07748ce5c239c4118463ce8e6473743d4859/src/osd/libretro/libretro-internal/retro_init.cpp#L106-L154), [path setup](https://github.com/libretro/mame/blob/5f5a07748ce5c239c4118463ce8e6473743d4859/src/osd/libretro/libretro-internal/retro_init.cpp#L539-L575), [namespace](https://github.com/libretro/mame/blob/5f5a07748ce5c239c4118463ce8e6473743d4859/src/osd/libretro/libretro-internal/libretro_shared.h#L26), [NVRAM naming](https://github.com/libretro/mame/blob/5f5a07748ce5c239c4118463ce8e6473743d4859/src/emu/machine.cpp#L1184-L1214) | Frontend serializer writes/reads buffers and can return zero/failure for a running driver. All 48 variants now resolve possible frontend slots/PNGs. Native NVRAM uses system basename, optional nondefault BIOS suffix, optional loaded software basename, and device tag with colons changed to underscores. Paths are lowercase `SAVEDIR/mame/{cfg,diff,nvram,input,states,snaps}` unless `mame_paths_enable` bypasses them. Native `.sta`/auto and NVRAM remain refused, not confused with frontend `.state`. |
| #77 | `libretro/mame2000-libretro` `181b42e5da0d2f0c7a2e59244f23633ed594de2e`: [callbacks](https://github.com/libretro/mame2000-libretro/blob/181b42e5da0d2f0c7a2e59244f23633ed594de2e/src/libretro/libretro.c#L1307-L1335), [native roots](https://github.com/libretro/mame2000-libretro/blob/181b42e5da0d2f0c7a2e59244f23633ed594de2e/src/libretro/libretro.c#L1018-L1105), [NVRAM filename](https://github.com/libretro/mame2000-libretro/blob/181b42e5da0d2f0c7a2e59244f23633ed594de2e/src/libretro/fileio.c#L765-L791), [memcard filename](https://github.com/libretro/mame2000-libretro/blob/181b42e5da0d2f0c7a2e59244f23633ed594de2e/src/libretro/fileio.c#L981-L986), [selected driver](https://github.com/libretro/mame2000-libretro/blob/181b42e5da0d2f0c7a2e59244f23633ed594de2e/src/mame.c#L835-L861) | Serialization size is zero and serialize/unserialize return false; battery memory is null/zero. Resolver now explicitly refuses all frontend state slots as source-unsupported. Native `SAVEDIR/mame2000/nvram/<driver>.nv` exists; memcard filenames are independent of content. Neither absence of frontend saves nor the docs' state checkmark authorizes bulk native restore. |
| #79 | `libretro/mame2003_midway` `fb5fb047d0efd9fdc9d56e50fa377f5e47569d35`: [serialization](https://github.com/libretro/mame2003_midway/blob/fb5fb047d0efd9fdc9d56e50fa377f5e47569d35/src/libretro/libretro.c#L578-L655), [namespace](https://github.com/libretro/mame2003_midway/blob/fb5fb047d0efd9fdc9d56e50fa377f5e47569d35/src/libretro/osd.c#L30), [native roots](https://github.com/libretro/mame2003_midway/blob/fb5fb047d0efd9fdc9d56e50fa377f5e47569d35/src/libretro/osd.c#L207-L246), [driver filename](https://github.com/libretro/mame2003_midway/blob/fb5fb047d0efd9fdc9d56e50fa377f5e47569d35/src/fileio.c#L172-L178), [extension](https://github.com/libretro/mame2003_midway/blob/fb5fb047d0efd9fdc9d56e50fa377f5e47569d35/src/fileio.c#L801-L803), [driver selection](https://github.com/libretro/mame2003_midway/blob/fb5fb047d0efd9fdc9d56e50fa377f5e47569d35/src/mame.c#L529-L535) | Midway itself implements serialization; frontend slots/PNGs resolve. Native NVRAM is `SAVEDIR/mame2003/nvram/<driver>.nv`, intentionally in the shared MAME2003 namespace. Raw native restore, memcards and diff trees stay refused. |
| #72 | `LLeny/holani-retro` `d0d79b4928e3d32695294142784c033ce7aeda9b`: [runtime name](https://github.com/LLeny/holani-retro/blob/d0d79b4928e3d32695294142784c033ce7aeda9b/src/lib.rs#L35-L43), [memory callbacks](https://github.com/LLeny/holani-retro/blob/d0d79b4928e3d32695294142784c033ce7aeda9b/src/lib.rs#L178-L201), [core dependency](https://github.com/LLeny/holani-retro/blob/d0d79b4928e3d32695294142784c033ce7aeda9b/Cargo.toml) | SaveRam/RTC are zero/None; explicit frontend battery-memory refusal. Fixture library name corrected to lowercase `holani`, rather than the docs' directory label. The pinned dependency's [serializable cartridge EEPROM](https://github.com/LLeny/holani/blob/1.0.0/src/cartridge/mod.rs) means no hardware/native absence is inferred. |
| #85 | `libretro/beetle-lynx-libretro` `fcdefcfb3c11d6d2e71be076a5d3df2e88ab73ed`: [memory callbacks](https://github.com/libretro/beetle-lynx-libretro/blob/fcdefcfb3c11d6d2e71be076a5d3df2e88ab73ed/libretro.cpp#L612-L624) | Only system RAM is exported; other memory types are null/zero. Frontend battery/RTC refusal is now source-specific, not a guessed `.srm` or hardware/native absence claim. |

#82 remains unknown: the public GitHub API redirects the historical
[`libretro/mame2014-libretro`](https://api.github.com/repos/libretro/mame2014-libretro)
name to [`libretro/mame2015-libretro`](https://github.com/libretro/mame2015-libretro).
That is evidence of repository rename history only, not the release's DLL
identity. All three variants keep explicit refusals. No MAME2015 layout or
version compatibility is silently assigned to MAME2014.

The eight fixture cases cover every manifest variant and admitted save format,
source-specific refusals, four state slots, and recovery. The new MAME fixture
uses a `.zip` content stem and preserves a separate native NVRAM marker while
writing frontend states and refusing NVRAM/card/diff/native-state requests.
It does not execute a driver or substitute synthetic bytes for native acceptance.

## Second-pass verification

Final code commit: `0ddf0e4cea47df57c6f2b6eb3015e0d6d090363c`.
macOS arm64, CPython 3.13.16 in the existing worktree `.venv`; no dependency
installation was needed. No batch-owned desktop/UI files changed.

| Exact command | Fresh result |
| --- | --- |
| `cd app && ../.venv/bin/pytest -q` | Passed: 718 tests, zero failures/skips, 135.20 seconds. |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | Exit 1: 100 selected files, 94 passed, six inherited macOS groups failed; two documented native-library exclusions. Batch fixture passed all eight tests. |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh core_b3 retroarch_roundtrips save_adapters` | Passed: three files, 62 unittest cases, no failures/skips/exclusions. |
| `.venv/bin/python -m unittest discover -s scripts/tests -q` | Passed: 53 tests. Intentional negative-runner diagnostics are not suite failures. |
| `.venv/bin/python -m compileall -q engine/romm_sync_engine/retroarch_saves.py engine/tests/test_core_b3_layouts.py` | Passed. |
| `git diff win/integration-20261128..HEAD --check` | Passed. |

The six remaining groups are `test_bios_readiness_sigil`,
`test_dreamcast_sync`, `test_emulator_saves_process`,
`test_play_sessions_linux_boot`, `test_switch_content_sigil` and
`test_title_ids_sigil`. The same six failed in a read-only integration-worktree
run at `d475caa` using its `.venv` and `PYTHONDONTWRITEBYTECODE=1`.
All are inherited, outside batch ownership; no batch-caused failure remains.
`test_save_convert` and `test_sigil_saves` are explicit native-library
exclusions, not passed tests or hidden skips. Final local logs are retained in
ignored `.venv/core-b3-second-{app,engine,runner}-final.log`.
