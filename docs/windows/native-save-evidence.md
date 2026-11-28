# Native RetroBat save evidence: batch EMU-b3

Research and fixture execution: 2026-11-28, macOS arm64, Python 3.13.16.
**Partial, automated only. No Windows device, emulator binary, RomM upload or
playable round trip was used.** Installation capabilities remain unknown.
The requested `_logs/integration.result.md` was absent; the checkout starts at
`7c098769c2dc011be76e6011bee74c65ae197a2c`.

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

The table covers mGBA 0.10.5, Mesen 2.1.1 and melonDS 1.0 only. Numeric state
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

## Verification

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

## Live acceptance

For every variant, still record Windows 11 x64 build, installation ID, selected
content member/disc/region, actual executable/hash/version, effective generated
config and explicit RomM server platform mapping. Demonstrate actual discovery,
upload, download/load, unrelated-storage preservation, every native slot,
compression/header handling, running-owner refusal, failed-write/backup recovery
and rollback. Establish compatible Linux/runtime version pairs by loading both
directions; unknown compatibility must remain rejected. Lack of implementation
or a missing generator setting is never proof that native states are absent.
