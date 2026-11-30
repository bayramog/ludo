# Core batch #123-#144: automated evidence boundary

The shared `retroarch_saves.CORE_SAVE_LAYOUTS` table covers all 22 cores and
every variant listed by the briefs and the pinned support matrix.
`core_artifact_capability` uses the existing installation `Capability` result.
`core_artifact_adapter` binds the selected `InstallationProfile`,
`LaunchContext` and exact F3 `SaveIdentity` to the existing `FileSaveAdapter`;
it is an **opt-in engine seam, not enabled production RetroBat synchronization**.
The installation runtime remains explicitly unavailable in `RetroArchInterface`.
No shell, Linux desktop, Decky, settings migration or lifetime policy changed.

## Effective locations and naming

The [8.3.1 RetroArch template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/retroarch/retroarch.cfg)
has application-relative `:\saves`, empty state directory, core save sorting,
no state sorting, and auto-index/PNG support. It is **not** a generated launch
configuration. The reduced fixture preserves these settings.

The launcher source observed at
[`38b0f98`](https://github.com/RetroBat-Official/emulatorlauncher/blob/38b0f98355d0302e8fac4ba095927ff521bfe9b6/emulatorLauncher/Generators/LibRetro.Generator.cs)
writes the configured launcher save root plus the **exact manifest system**
as `savefile_directory`. It disables core save sorting for all cores in this
batch (`CoreSaveSort` contains only dolphin); these cores ordinarily use
`<configured saves>/<system>/<content stem>.<part>`. Custom `retroarch.*`
settings are applied last to the generated config. This source revision is
**not a pin of the binary bundled in RetroBat 8.3.1**.

[`EsSaveStatesExtensions.GetSavePath`](https://github.com/RetroBat-Official/emulatorlauncher/blob/38b0f98355d0302e8fac4ba095927ff521bfe9b6/emulatorLauncher/EsSaveStatesExtensions.cs)
uses the frontend state-directory template and its special default-core
directory, expanding system/emulator/core placeholders under the launcher
save root. No universal `<system>/<core>` state path is assumed.
The caller must supply the actual generated config/state root; missing roots
are rejected, not filled with installation inventory defaults.

Resolution reuses F3-02's base -> core -> content-directory -> content config
overrides and final explicit session overlay, including `:/`, `~/`,
in-content settings and independent combined content/core sorting. A new
optional explicit `working_dir` resolves relative settings against the actual
launch CWD; existing callers retain their former CWD behavior. `library_name`
must be obtained from the selected core, not title-cased from its manifest ID.
In particular, VICE uses `VICE x64`-style names, inspected VecX uses `VecX`,
Uzem uses `Uzem`, and current ymir metadata calls the core `Emir`.
Installed binary names and versions remain open.

Ordinary single-content saves use only evidenced parts (`.srm`, optionally
`.rtc`). Numbered states use `.stateN`, slot zero/quick uses `.state`, automatic
uses `.state.auto`; PNG companions append `.png` to the complete state name.
Payloads are opaque bytes, not a claim of cross-core/version codec compatibility.
F3-02's raw/gzip/RZIP and paired-thumbnail writer remain authoritative.
The versioned file seam does **not** itself bundle PNGs; the paired writer is
tested separately, and a production state-plus-thumbnail transport remains open.

No basename search or region renaming is performed. The full member must match
the selected content under this installation's ROM root. Archive launches with
unresolved members, linked GB variants, unknown/enabled link options, and
subsystem launches are refused rather than attributing multiple games to one.
MSU-1 media is content, not save data. Multi-disc playlist identity must be the
actual launched playlist; extracted/disc/subsystem identity must be resolved
before the adapter is called.

## Coverage, writes and remaining work

`engine/tests/test_retrobat_core_saves.py` exercises every listed variant:
ordinary battery parts and quick/42/auto states either round-trip through the
versioned file adapter with backups and an unrelated neighbor, or are explicitly
refused without writes. Generated roots and core/directory/game overrides are
exercised for every admitted state variant. Expected save parts and unsafe
variants are independently asserted rather than deriving permission from the
implementation's capability result. Library-name fixtures are independent
source expectations, not a second runtime mapping.
Shared cards, disk/printer files,
bad members/archives/slots, unknown roots, core/runtime version changes,
unproven cross-OS restores and running writers are refused. A paired PNG failure
preserves both originals through the existing recovery writer, now patched at
its integration-owned `save_adapters` implementation.

Different ROM members with the same case-insensitive stem and effective
artifact root refuse exclusive restoration. This includes nested directories
and custom roots shared across systems; ordinary declared per-system roots
remain independent. A mismatched member/system, aliased destination/content
directory, or unreadable ownership scan fails explicitly before writes.
The source-backed companion table excludes nonlaunchable SNES `.msu`/`.pcm`
assets and Emir `.bin` tracks (not listed among its pinned launch extensions).
Realistic MSU-1 and Emir CUE fixtures preserve these files without packing them
or mistaking them for competing launch members. Other cores' launchable `.bin`
content is not globally excluded.
Reparse-point detection is simulated portably without requiring Windows
symlink privileges. This is a launch-time ownership check, not a filesystem
snapshot: the caller must exclude content/config/path changes and independent
launches during transfer. No live multi-process ownership evidence is claimed.

Retained `<file>.backup-<unique-id>` or `.local-*` files are the rollback source.
Close the emulator and Ludo, preserve current data, and restore the selected
backup to its exact original name. Fixture recovery copies are actually read
back and manually restored. No data/schema migration is introduced; uninstalling
the opt-in seam does not rename or convert existing files. Native Windows
sharing violations, filesystem/power-loss durability and independent launches
remain open, as do migration of existing shared containers and live recovery.

Source research was read-only on 2026-11-28. The pin for current libretro docs is
[`f25e7dd`](https://github.com/libretro/docs/tree/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library);
core-info observations are pinned to
[`eac3a27`](https://github.com/libretro/libretro-core-info/tree/eac3a2784d428444aa2bd472039b5c5540141af1).
These sources describe their revisions, **not installed Windows core versions**.
Source/doc contradictions are recorded in the per-issue documents. No
authoritative RomM platform ID was available; frontend/database labels are not
used as RomM metadata. All such mappings and Windows/Linux playable transfers
remain open. The first pass used integration `7c09876`; the second pass merged
reviewed integration `d475caa2363eaca645fdc79abdf3bbd79fc07a2a` in `f1754e8`.
The available integration report ended at `1dddcd4`; the actual merged tip
also includes subsequent #8 hardlink-cleanup and #11 fixture-process ownership
fixes. The shared paired writer and owner-documented native exclusions are
retained.

The integrated runner initially refused all tests because nine pre-existing
engine scripts were absent from `scripts/test-platforms.json`. They and the
new batch script were classified as portable. Merge reconciliation removes
duplicate entries and retains integration's two explicit #8 native-library
exclusions; the batch adds only its own script. Remaining inherited failures
are reported separately, not converted to passes.

## Verified outcomes

Host: macOS/Darwin 27.2 arm64, CPython 3.13.16. No Windows device, core DLL,
RetroArch binary or live RomM transfer was used. All **34 manifest variants**
are covered by twelve fixture tests, including explicit refusals and
an explicitly selected second installation with the same filename.
The seven scoped implementation commits are `ce9bae4`, `4b3ee97`, `122ba74`,
`ea56151`, `0ebd2fb`, `56a1c33`, `2f4a7e5`; their bodies reference every issue
in the batch. Final fixture/documentation commit is recorded in
`_logs/core-b5.result.md` outside this worktree.

| Exact command | Result |
| --- | --- |
| `python3.13 -m venv .venv && .venv/bin/pip install -q -e engine && .venv/bin/pip install -q -e 'app[test]'` | Passed; requested editable environment created. |
| `cd app && ../.venv/bin/pytest -q` | Passed: 718 tests, no failures/skips; 135.20s. |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | Exit 1: 100 selected files, 94 passed, six inherited macOS failed groups; two explicit integration-owned #8 exclusions. Batch script: twelve cases passed, zero skips. |
| `.venv/bin/python -m unittest discover -s scripts/tests -q` | Passed: 53 tests; the printed `NO TESTS RAN` is an intentionally failing runner fixture, not the enclosing suite result. |
| `git diff --check` | Passed. |
| Desktop/Decky typecheck/build/test | Not rerun: no authored desktop, UI or Decky changes; reviewed integration imports its separately verified shell changes. |

The first-pass engine failure groups were:
`test_bios_readiness_sigil.py`, `test_dreamcast_sync.py`,
`test_emulator_saves_process.py`, `test_frontend_sync_safety.py`,
`test_play_sessions_linux_boot.py`, `test_retroarch_process_detect.py`,
`test_retroarch_roundtrips.py`, `test_retrobat_export.py`,
`test_save_adapters.py`, `test_save_convert.py`, `test_server_delete.py`,
`test_sigil_saves.py`, `test_switch_content_sigil.py`,
`test_title_ids_sigil.py`, `test_windows_lifecycle.py`.
These included integration fixture/API mismatches and runner-rejected skips,
not just the six originally advertised macOS failures.

All 15 groups were executed against a read-only Git archive of unchanged
integration `7c098769c2dc011be76e6011bee74c65ae197a2c` inside ignored `.venv/`;
all 15 reproduced. The archive is a temporary source copy, **not another
branch/worktree**. The full archive backend run had 30 failures, 621 passes
and three skips (an additional install-lock fixture failure). A focused
baseline run with explicit archive-bound engine/backend import paths reran
all 29 current failing backend nodes: **all 29 reproduced**, in 20.58s.
No inherited failing test was altered, suppressed or declared passing.
Those results describe only the old base, not the reviewed integration.
The second-pass shared F3-01/F3-02 fixtures pass after that merge. Native
acceptance and production routing remain open.

Ignored verification logs retain command output and bounded baseline
comparisons in `.venv/core-b5-*.log` and
`.venv/core-b5-baseline-results.json`. Temporary baseline source/config copies
are removed after validation. No network writes, pushes or issue operations
were performed.

## Second-pass source findings

#144 is now source-backed **implemented-automated**: pinned Emir exposes a
fresh internal backup RAM buffer for per-content `.srm`, while shared
`smpc.bin` remains excluded. #132 has source-backed absence of frontend battery
RAM, in-place writable media and a fixed CWD printer file. #127 has exact
shared CWD/nvram EEPROM paths, not speculative per-game SRAM. #140's `.nvr`
basename comes from the selected Mega-Cart image, possibly the first playlist
member, not necessarily the launched playlist stem; unsupported attribution
remains explicit. Each status document links the inspected source revision
and preserves the unknown bundled-version/live-acceptance boundary.

The final six failed groups are `test_bios_readiness_sigil.py`,
`test_dreamcast_sync.py`, `test_emulator_saves_process.py`,
`test_play_sessions_linux_boot.py`, `test_switch_content_sigil.py`, and
`test_title_ids_sigil.py`. All six were rerun against the integration worktree
with the batch interpreter and bytecode writes disabled:

`cd ../integration-20261128/engine && PYTHONDONTWRITEBYTECODE=1 ../../core-b5/.venv/bin/python -B tests/run.py --native bios_readiness_sigil dreamcast_sync emulator_saves_process play_sessions_linux_boot switch_content_sigil title_ids_sigil`

Result: six selected files, all six failed, zero exclusions. Only the output
log was written in this batch's ignored `.venv/`; the integration source,
branch, installation and working tree were not changed. The post-merge batch
failure was solely the old paired-writer patch target; it is fixed. Final
verification has zero own failed groups. Updated evidence is in
`.venv/core-b5-second-*-final.log` and `.venv/core-b5-second-inherited.log`.
