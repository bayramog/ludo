# Core batch #98-#122: automated evidence boundaries

Recorded 2026-11-28 on macOS arm64, Python 3.13.16. **Partial, not Windows
support or issue closure.** No Windows or Linux emulator was executed.
Shared implementation and fixtures: `9fc33a8fb1d4815576fa7917d5d2d2af49301c86`.
The supplied `_logs/integration.result.md` was absent; the existing phase
status files and adapters were inspected instead.

## Shared implementation

`retroarch_saves.core_artifact_names` contains one data-driven, manifest-keyed
table; `core_artifact_paths` uses the existing `InstallationProfile`,
`SaveIdentity` and `effective_directories` contracts. Callers must supply the
selected installation, exact RomM file/member identity, runtime/core versions,
actual launch content/working directory, actual generated config and effective
core options.
Wrong installations, foreign regions/members, archive identities and unknown
layouts are refused explicitly. No server platform IDs or installed binary
versions are inferred from the manifest. This is an opt-in engine resolver;
automatic RetroBat launch-config capture/backend routing remains open.
Existing Linux/Decky discovery, restore, UI and capability declarations are
unchanged. This table does not assert cross-core or cross-version compatibility.

File candidates are exact content stems, preserving region text. States use
`.state`, `.stateN` (positive numbered slots), `.state.auto` and the matching
`.png` sidecar. PNG candidates are optional native artifacts, not a promise a
thumbnail exists. Raw/gzip/RZIP bytes continue through the existing F3-02
adapter unchanged. Writable disks, shared NVRAM, cards and emulator-wide
userdata are never swept up by a directory glob or a whole-file fallback.
Unsupported here means **refused by this adapter**, not native N/A.

`CoreLayoutTests` in `engine/tests/test_retroarch_roundtrips.py` exercises all
43 brief variants, verifies their membership in the pinned manifest, selects the
library's game override, resolves save/quick/slot42/auto/PNG candidates or
explicit refusal, and round trips synthetic bytes through F3's
`FileSaveAdapter` with retained backups. Additional cases cover FDS format
options, shared-storage refusal, default/unknown roots, region mismatch,
archive/path traversal and symlink escape. These are fixtures, not native
format conversion/load tests.

## RetroBat directory evidence

The [8.3.1 template](https://github.com/RetroBat-Official/retrobat/blob/8.3.1/system/templates/retroarch/retroarch.cfg)
has `savefile_directory = ":\saves"`, empty `savestate_directory`,
core-sorted saves, unsorted states, thumbnails and compression enabled.
Its `:\` paths are relative to the RetroArch application directory, **not**
the ROM. The shipped template alone cannot establish effective runtime roots.
The [launcher snapshot 4b51a563](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/LibRetro.Generator.cs)
writes `<configured saves>/<system>` for these cores, disables save core
sorting except Dolphin, and obtains states through `EsSaveStates.GetSavePath`.
This separate repository has no 8.3.1 tag; the inspected snapshot is **not
proven to be the launcher shipped in RetroBat 8.3.1**. Exact effective state
roots and ES per-core/state-path overrides therefore remain open. No guessed
`saves/<system>/<core>` state root is encoded.

The resolver reads base/includes, core, content-directory and game overrides,
then explicit session settings through F3-02. Missing effective roots raise
`NotImplementedError` rather than falling back to profile folders, another
installation, the current directory or guessed RetroBat defaults. Actual
launcher-generated config/appendconfig and working-directory capture must be
supplied by the existing F2/F3 integration before runtime use.

## Sources and version boundary

The [pinned manifest](https://github.com/RetroBat-Official/retrobat/blob/8.3.1/system/templates/emulationstation/es_systems.cfg)
is also checked in at `docs/windows/sources/es_systems-8.3.1.cfg`.
Core-specific authoritative libretro docs/source links are in each child
status file; mutable docs/source were read on 2026-11-28 and are **not installed
binary pins**. RetroArch frontend semantics remain the F3-02 source reference,
[v1.22.2 runloop](https://github.com/libretro/RetroArch/blob/v1.22.2/runloop.c)
and [configuration](https://github.com/libretro/RetroArch/blob/v1.22.2/configuration.c).
The fixtures use `fixture-1` runtime/core labels, not real versions.
Installed core library names must be verified against the table before use;
notably PUAE source says `PUAE` whereas its docs describe `puae`, and `pcsx2`
docs redirect to LRPS2 without proving the manifest binary's identity.

## Recovery and remaining acceptance

F3's staged writes retain unique `.backup-*` copies; paired F3-02 state/PNG
writes retain `.local-*` copies and roll back failed replacements. Existing
failure-injection fixtures remain the recovery contract. This batch adds no
format migration and does not silently convert FDS formats or shared cards.
To recover, close the owner, restore the retained original to its exact
destination, keep the backup, then prove the emulator can load it. Migration
and Windows filesystem/native loading evidence remain open.

Every issue still needs exact Windows 11 x64 build, RetroBat/RetroArch and
core hashes/versions, authoritative live RomM metadata mapping, launch member,
effective generated configs/options, native save/state creation and loading,
Windows/Linux transfers in both directions, another game's preserved data,
failed-write recovery and migration/rollback evidence. Docs saying no battery
save or no states do not close an installed-version acceptance item as N/A.

## Automated verification

Base Ludo commit: `7c098769c2dc011be76e6011bee74c65ae197a2c`. No desktop/UI files
changed, so desktop npm checks were not required.

| Command | Result |
| --- | --- |
| `python3.13 -m venv .venv && .venv/bin/pip install -e engine && .venv/bin/pip install -e 'app[test]'` | Passed (pip output quieted). |
| `.venv/bin/python engine/tests/test_retroarch_roundtrips.py CoreLayoutTests -q` | Passed: 5 tests, 43 manifest variants; no skips. |
| `git diff --check` and `.venv/bin/python -m compileall -q engine/romm_sync_engine/retroarch_saves.py engine/tests/test_retroarch_roundtrips.py` | Passed. |
| `cd app && ../.venv/bin/pytest -q` | Failed: 29 failed, 622 passed, 3 skipped, 151.89 seconds. Failures are in update/host/RPC/install/release/path-fixture integration outside this batch. No new resolver caller was added to the backend. |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | Failed before execution: exit 2, nine inherited unclassified test files. Inventory was not silently changed or exclusions added. |

Supplemental diagnostics invoked all 101 actual engine scripts through the
existing `test_support.run_child` isolated fixture environment, **without
claiming the failed inventory gate passed**: 86 scripts passed, 15 failed
(including skips/zero-test enforcement). Results are structurally recorded in
the session artifact `core-b4-engine-diagnostic.json` and the batch result log.
This does not match the supplied six-failure baseline; the actual checkout has
additional inherited integration tests and inventory drift.

The existing 28 `RoundtripTests` were compared with the adapter extracted
read-only from base `HEAD` and with this implementation under equivalent
fixture environments: both produced the same 6 failing subcases and 2 errors.
The new 5 `CoreLayoutTests` passed independently. Existing legacy round-trip
failures were neither hidden nor fixed outside scope.

The unclassified files are `test_emudeck_windows.py`, `test_es_de.py`,
`test_frontend_metadata.py`, `test_frontend_sync_safety.py`,
`test_retroarch_roundtrips.py`, `test_retrobat_export.py`,
`test_retrobat_inventory.py`, `test_save_adapters.py`, and
`test_windows_lifecycle.py`. Exact commit lists and final verification are
recorded in `_logs/core-b4.result.md` outside the repository.
