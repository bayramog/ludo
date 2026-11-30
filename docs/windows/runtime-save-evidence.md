# Runtime save evidence: EMU batch #169 through #187

Research date: 2026-11-28. This is **automated evidence, not Windows support**.
No emulator, Windows device or RomM service was exercised.

## Contracts and limits

`engine/romm_sync_engine/retrobat_saves.py` uses `InstallationProfile`,
`Capability` and `FileSaveAdapter`, not a new transport or save envelope.
`artifact_adapter` requires the selected installation, exact executable,
effective generated configuration, runtime working directory, complete
resolved launch-member inventory and F3 `SaveIdentity`. It returns an existing
file adapter or raises an explicit unsupported/unknown error. Rebuild the
adapter from current effective configuration before every operation.

F2 discovery and the launcher currently expose frontend configuration/argv,
**not the emulatorLauncher's final generated configuration, native executable
version/hash, extracted archive member or savestate mirror lifecycle**.
Application auto-sync wiring remains open. Neither installation capabilities
nor the global support matrix is promoted. Linux/Decky paths are unchanged.
The `available/automated` result describes only this explicit engine API.
Version strings supplied by its caller are not binary version detection.
RomM platform IDs must still be resolved against explicit server metadata using
the existing inventory helper; frontend platform tokens are not RomM IDs.

Per-file backup, hash checking, failed-write recovery, exact member/runtime/core/
slot/format compatibility and active-writer callbacks are inherited from F3.
No cross-OS pair is allowed. Compressed native state bytes are opaque and
preserved without conversion: **native header/codec/load validation is open**.
Shared cards, disks, NAND, guest volumes and containers have no whole-file
fallback. A refusal means Ludo support is missing, not that the emulator lacks
a native feature. No item is marked native N/A without versioned proof.

Filename ownership requires a complete, caller-resolved inventory. Duplicate
case-insensitive stems in the same effective namespace are rejected. ZIP/7z,
playlists, alternate boot members and title-ID/serial heuristics are not guessed.
The direct-content resolver cannot prove arbitrary user-imported files contain
only one game's data. Runtime-generated sidecars require an owned-set adapter.

The second pass adds operation-time checks before discovery, packing and
restore: executable/config/content revisions must match selection, and
destination and input ancestors must remain unlinked (including Windows
reparse points). Changed configuration or retargeted directories fail before
publication. This is a bounded recheck, not an OS-level guarantee against a
concurrent malicious filesystem race. INI decoding reuses the discovery
UTF-8/BOM-marked UTF-16 helper; Python-only DEFAULT inheritance is rejected.
Hatari's configured snapshots additionally require complete per-title,
per-slot path ownership; no whole guest disk/mount is selected.

## Source provenance

The inventory pin is RetroBat **8.3.1**, commit
`ec36b1310a72c9ba5cd159525f96bbf0246170aa`; the unmodified
[manifest](sources/es_systems-8.3.1.cfg) and its SHA-256 are already retained in
[sources/README.md](sources/README.md). Every batch variant is compared to that
pin in the fixture test. Brief labels `dolphin` and Flycast system labels are
not core IDs: their manifest core is absent. FBNeo, GSplus and Hypseus have
explicit core IDs.

Generator research uses emulatorLauncher commit
`2b713647a29747d7838c66d77abbad95f928028b`, read from the public repository on
the research date. **Its correspondence to the launcher shipped in 8.3.1 was
not established.** Generator findings are comparison evidence only, never
hard-coded 8.3.1 defaults. This distinction matters particularly for
standalone DOSBox Pure's `path_saves` (commented as available since 1.0 Preview 6),
Hatari's recently generated per-game snapshots and frontend state mirroring.

## Fixture verification

`engine/tests/test_retrobat_runtime_saves.py` exercises all **37** manifest
variants, including unknown save/state refusals; DeSmuME's ten slots;
jgenesis's ten system variants, every accepted extension, all three path modes,
all ten slots and single-file save subset;
basename collisions; configuration/version/slot/format refusal; exact-byte
pack/restore; unrelated-file retention; unique backup; failed-backup recovery;
active-writer refusal and incompatible envelope-version refusal.
Second-pass fixtures also cover Hatari's configured manual/auto snapshots,
opaque raw/gzip round trips, disabled/global/shared/empty-path refusal and
retargeted-parent/config-change protection.
Gopher64 fixtures cover native portable header/hash naming, resolver slots
0-9, opaque state round trips, duplicate ROM identity, title/ID fallbacks,
alternate-byte-order and removed-marker refusal. Its multi-component saves
and frontend mirrors remain refused/open, respectively.
The fixture executable/content are synthetic, not real emulators or ROMs.
The manifest test verifies selection and refusals, not native save layouts.

Exact verification results and commit IDs are recorded in the batch handoff
`_logs/emu-b2.result.md` outside the repository. First-pass results below are
historical; the integration merge corrected those shared-contract failures.
The merged runner retains its canonical native exclusions/classifications and
registers this batch's portable resolver test once.

| Command | Result on macOS arm64 / Python 3.13.16 |
| --- | --- |
| `python3.13 -m venv .venv && .venv/bin/pip install -e engine && .venv/bin/pip install -e 'app[test]'` | Passed (pip used `-q` to suppress installation output). |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh retrobat_runtime_saves` | Passed: 7 tests, no skips; all 37 manifest variants checked. |
| `cd app && ../.venv/bin/pytest -q` | Failed: 622 passed, 29 failed, 3 skipped; existing update/host/installation contracts and macOS temporary-root aliasing. |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | Failed: 102 files, 87 passed, 15 failed groups; same result on repeat after final fixture changes. |
| `git diff --check` | Passed. |

After merging the reviewed integration branch, the application suite passes
all 717 tests. The engine again has exactly six inherited macOS failure groups
and two documented native-library exclusions. The same six test scripts fail
against the integration worktree read-only. No batch-owned failure remains.
The batch's own changes do not touch desktop/UI or lifetime policy; imported
integration changes are not additional emulator support evidence.

### Second-pass verification

Verified on macOS arm64, Python 3.13.16, after the implementation commits:

| Exact command | Fresh result |
| --- | --- |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh retrobat_runtime_saves` | Passed: 16 tests, no skips; all 37 variants and 630 additional jgenesis extension/mode/slot selections. |
| `cd app && ../.venv/bin/pytest -q` | Passed: 717 tests, no skips; 135.51 seconds. |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | Exit 1: 100 selected files, 94 passed, six inherited macOS failed groups, two documented native-library exclusions. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B ../integration-20261128/engine/tests/run.py --native bios_readiness_sigil dreamcast_sync emulator_saves_process play_sessions_linux_boot switch_content_sigil title_ids_sigil` | Read-only comparison: the same six groups failed against integration-worktree scripts; no batch-owned final failure. |
| `.venv/bin/python -m unittest discover -s scripts/tests -p 'test_test_runner.py' -q` | Passed: 32 runner-contract tests. |
| `git diff --check` | Passed. |

The failed groups are `test_bios_readiness_sigil`, `test_dreamcast_sync`,
`test_emulator_saves_process`, `test_play_sessions_linux_boot`,
`test_switch_content_sigil` and `test_title_ids_sigil`. Native-library exclusions
are `test_save_convert` and `test_sigil_saves`; neither is an executed pass.
Intermediate Gopher64 fixture/expectation failures were fixed before the final
run. The initial merge imported `1dddcd4`; the read-only comparison worktree
reported a later externally advanced commit `d475caa`. Neither that worktree
nor any other branch was modified.

## Live evidence still required

For every variant record Windows 11 x64 build, RetroBat/launcher/emulator version
and binary hash, effective configs and argv, RomM platform ID, ROM file/member/
region/disc and relevant account/serial/driver identity. Exercise real saves,
all native state slots and compression modes, upload/download and in-emulator
load, active-process rejection, offline recovery and migration/rollback.
Seed unrelated shared storage and demonstrate its hashes survive. Cross-OS
transfer needs an actual version-specific pair, not matching extensions.
