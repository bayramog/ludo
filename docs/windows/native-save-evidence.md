# Native RetroBat save evidence: batch EMU-b3

Research and fixture execution: 2026-11-28, macOS arm64, Python 3.13.16.
**Partial, automated only. No Windows device, emulator binary, RomM upload or
playable round trip was used.** Installation capabilities remain unknown.
The first pass started at `7c098769c2dc011be76e6011bee74c65ae197a2c`.
The second pass merged integration snapshot
`1dddcd499ccdaca13fd20c63c0a273b09cdebaff` in `72d6b7c`, preserving both
test intents and resolving one duplicate classification conflict.

## Evidence boundaries

The [8.3.1 manifest](sources/README.md) at
`ec36b1310a72c9ba5cd159525f96bbf0246170aa` is the inventory pin.
It contains 114 variants for this batch. It proves frontend selections, not
installed executable versions, effective paths or RomM platform IDs.

Generator research uses immutable emulatorLauncher revision
`4b51a563bd95e55955c6590706eae4b4c0f089f9` (the public continuous tag observed
during research). **Its correspondence to the launcher shipped in 8.3.1 is
unverified.** Proposed generator paths in issue documents are research facts,
not fallback destinations. The runtime resolver reads an explicitly supplied
post-generator native config; it does not assume those proposed paths exist.
The pinned [Mesen template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/mesen/settings.json)
records version 2.1.1, but even that is not an installed binary version.

## Shared engine seam

`engine/romm_sync_engine/retrobat_saves.py:file_adapter` returns the existing
`FileSaveAdapter`. It consumes the existing `InstallationProfile`,
`LaunchContext` and `SaveIdentity`, the effective native config, a complete
content-member ownership inventory for the effective roots and an owning-writer
callback. No shell-specific code, new transport, profile schema, service,
launcher policy or Linux/Decky save behavior changes.

The caller must establish exact runtime versions, native config selection and
complete ownership first. These facts are **not** present in current RetroBat
launch records. Accordingly the seam is opt-in and is **not wired to production
sync, RPC uploads or frontend capability promotion**. Existing RomM payloads
are unchanged; the versioned envelope is not the legacy RomM save wire format.
Completing that integration remains open for every issue.

The table covers mGBA 0.10.5, Mesen 2.1.1, melonDS 1.0 and a deliberately
restricted Mednafen 1.32.1 explicit-template configuration. Numeric state
slots are canonical ASCII and bounded to the researched ranges. Only explicit
absolute save/state overrides are resolved; missing, relative, default/home
paths and unreadable/malformed configs do not fall back to another installation.
The native config must belong to the selected installation's `emulators`
subtree. External emulator-config layouts remain open.

Only ordinary, directly selected content files with evidenced extensions are
admitted. Archives, playlists, NAND launches and ambiguous same-stem members
(including case aliases and duplicate inventory entries) are refused. Content
escaping the ROM root through a symlink is refused. The complete ownership
inventory is a required caller fact, not inferred by scanning ROM filenames.
No shared memory card, HDD, NAND, SD image or directory is copied.
Second-pass refusals also cover different-stem component filename collisions
and existing symlink/junction aliases in effective output roots or ancestors.
Root checks happen at resolution; they are not an OS-level sandbox against a
concurrent external directory swap. Caller ownership remains necessary.

The existing envelope stages beside the destination, fsyncs, retains unique
backups and refuses restore/discovery while the supplied owner is writing.
Restore checks exact member, RomM file ID, runtime/core version, kind, format
and slot. Cross-OS compatibility is deliberately not granted. Native state
bytes are preserved, not decompressed/recompressed or claimed loadable.
Version equality is conservative provenance, not proof that arbitrary bytes
are a valid native state. Source-native compression/header validation remains
open. Generic transfer, failed-write recovery and identity-mismatch tests are
in `test_save_adapters.py`; no new migration is performed.

To roll back, close the owning runtime, retain current data and copy the desired
`<file>.backup-<unique-id>` to its original filename. Backups are never replaced
or garbage-collected by this work. Multi-component saves are independent file
artifacts, not an atomic complete-game bundle. Real crash, NTFS sharing,
power-loss recovery and external-launch ownership remain open.

## First-pass verification (historical, superseded below)

| Command | Result |
| --- | --- |
| `python3.13 -m venv .venv && .venv/bin/pip install -e engine && .venv/bin/pip install -e 'app[test]'` | passed |
| `.venv/bin/python engine/tests/test_save_adapters.py NativeRetroBatTests` | passed: five tests, 114 pinned variants plus seven brief-only selections; all numbered slots, save components, two installations, overrides and refusal cases |
| `.venv/bin/python engine/tests/test_save_adapters.py` | failed: 31 tests; three failures and three errors in pre-existing `AdapterTests`; the five new tests passed |
| `PYTHONPATH=$PWD/engine .venv/bin/python <session>/files/baseline-save-adapters.py` | failed identically: original HEAD file, 26 tests, three failures and three errors; new code is not involved |
| `cd app && ../.venv/bin/pytest -q` | failed: 29 failed, 622 passed, three skipped, 152.38 seconds; backend/updater/setup/release/RPC failures, no app files changed |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | blocked, exit 2: eight pre-existing unclassified files; no engine scripts executed |

The engine runner initially reported nine unclassified files. The touched
`test_save_adapters.py` is now classified portable; eight unrelated integrated
files remain unclassified: `test_emudeck_windows.py`, `test_es_de.py`,
`test_frontend_metadata.py`, `test_frontend_sync_safety.py`,
`test_retroarch_roundtrips.py`, `test_retrobat_export.py`,
`test_retrobat_inventory.py`, `test_windows_lifecycle.py`.
No inventory-integrity check was suppressed. The anticipated six macOS baseline
script failures cannot be assessed through the blocked runner.

No desktop/UI files changed, so npm validation was not required. No GitHub
commands, pushes, network writes, other worktree changes or lifetime changes
were made.

## Second-pass verification and depth

The merge repaired all six first-pass shared-adapter failures and the runner's
unclassified-file gate; no batch-specific changes to those shared mechanisms
were needed. The backend's first-pass 29 failures also disappeared.
Fresh verification on macOS arm64 / Python 3.13.16:

| Exact command | Result |
| --- | --- |
| `cd app && ../.venv/bin/pytest -q` | Passed at final implementation/research commit `f413546`: 717 tests, zero failures/skips, 135.04 seconds |
| `.venv/bin/python engine/tests/test_save_adapters.py NativeRetroBatTests` | Passed: 8 methods; all 114 pinned variants plus 6 actual brief-only alternatives; 31 supported state variants / 275 slot mappings and 18 save variants / 27 component mappings |
| `.venv/bin/python engine/tests/test_save_adapters.py` | Passed: 34 methods |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | Exit 1: 99 selected files, 93 passed, exactly 6 inherited macOS failed groups and 2 documented native-library exclusions; adapter file passed all 34 methods |
| `.venv/bin/python -m unittest discover -s scripts/tests -q` | Passed: 53 tests; merged exhaustive classification remains valid |
| `git diff --check` | Passed |

The six failures are `test_bios_readiness_sigil.py`, `test_dreamcast_sync.py`,
`test_emulator_saves_process.py`, `test_play_sessions_linux_boot.py`,
`test_switch_content_sigil.py`, `test_title_ids_sigil.py`. They match the
integration report exactly; these tests and the examined Sigil/title/process
implementations are unchanged against the **merged** integration snapshot.
No failing file is owned by this batch; no own failure remains.
The integration branch advanced externally after the merge; its newer
`test_emulator_saves_process.py` differs, but this batch did not change that file.
No other worktree or branch was modified or used for write-producing tests.
Desktop/UI changes are integration imports only; this pass changed neither.

New source-backed mappings: Mednafen's explicit `%f.%x` / `%f.%X` overrides,
15 direct-cartridge state variants (slots 0-9), and 11 variants' file components.
Default hash-dependent templates remain refused, never reconfigured.
See [EMU-mednafen](status/EMU-mednafen.md) for the official source archive hash,
module call sites and precise boundaries.

Fixed review findings: Mesen cross-component filename collisions, mGBA global
player-ID config precedence, output-root aliases, incomplete per-variant
slot/component round trips, and the incorrect first-pass `gbc: gb` brief claim.
The six real brief-only alternatives are Kega's sega32x core and Mednafen's
mastersystem, megadrive, nes, saturn and segastv cores.
MAME 0.280, PCSX2 v2.4.0 and immutable Oricutron source settle additional
filename/header facts in their receipts, but missing native identity/version
binding still makes adapter activation unsafe. Those receipts remain unknown.
The author's Jynx source establishes `.lynxsnapshot`/`.tap` dialog outputs,
and the recovered NO$GBA publisher site establishes snapshot/multiplayer and
SAV/SNA compression facts. Neither provides this launch's output identity,
so both remain explicit unknown refusals. Further MagicEngine and jzintv
author-documentation retrieval attempts remained unavailable.
Native codec validation, production RomM integration and all live/cross-OS
acceptance remain open; synthetic byte round trips are not native loading.

## Live acceptance

For every variant, still record Windows 11 x64 build, installation ID, selected
content member/disc/region, actual executable/hash/version, effective generated
config and explicit RomM server platform mapping. Demonstrate actual discovery,
upload, download/load, unrelated-storage preservation, every native slot,
compression/header handling, running-owner refusal, failed-write/backup recovery
and rollback. Establish compatible Linux/runtime version pairs by loading both
directions; unknown compatibility must remain rejected. Lack of implementation
or a missing generator setting is never proof that native states are absent.
