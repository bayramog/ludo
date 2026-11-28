# Emulator batch b4: portable evidence

Research: 2026-11-28. Target inventory is
[RetroBat 8.3.1](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg),
also retained at `docs/windows/sources/es_systems-8.3.1.cfg`.
Launcher sources are pinned to the public `retrobat-8.3.1` branch tip
`b4e600bbf4dc9ba021f53cd9553e961fe707ec33`, not current master.
This source pin is not an installed executable hash.

The [launcher template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/emulatorLauncher.cfg)
sets `saves=.\..\saves` relative to `emulationstation`. #12 already resolves
actual launcher path overrides and emulator directories. Paths below use those
resolved roots, never a hardcoded `C:\RetroBat`. Native generator settings can
override or fail to create roots; a source default alone is not effective runtime
evidence. All live config, installed binary version/hash and RomM mappings remain
open unless a child explicitly reports otherwise.

`engine/romm_sync_engine/retrobat_saves.py` reuses existing `Capability`,
`SaveIdentity`, `FileSaveAdapter`, launcher path resolution and reparse-point
checks; it introduces no shell dispatch or new artifact envelope.
Every batch system/core pair has a gate. Unknown operations raise
`NotImplementedError` **before any filesystem write**, even if a caller asks
for exclusive whole-file handling. This is an explicit unsupported **operation**
with capability `unknown`, not proof that the native emulator lacks saves/states.
No emulator receives a native-not-applicable designation.

`RetroBatEvidenceTests` in `engine/tests/test_save_adapters.py` compares all
19 runtime groups / 30 system-core pairs against the pinned manifest and
exercises save and state refusal for every unknown pair while retaining
unrelated sentinel bytes. The data-driven native format table covers Snes9x,
Stella, Supermodel and Raine (states only), with separate format/slot/root facts
and a single artifact implementation. Snes9x fixtures exercise both system roots,
all 100 slots, native config comments/duplicates/continuations, BOM refusal, launcher-folder
overrides and linked-parent refusal. Stella uses exact effective Cart_Name,
all ten slots and CTY/FA2 files, never shared AtariVox/SaveKey EEPROM. Supermodel
uses the native loader name and effective game catalog, never an archive-stem
guess. Both Raine variants exercise all ten slots and distinct CD state prefixes;
shared-saveram/card fallback means battery saves remain unknown.
New runtimes exercise backups, failed writes, process-active callbacks and
conservative version/OS rejection. Native revisions are pinned per issue.
Caller-evidenced ownership and native identity remain prerequisites, not a claim
that fixture transport identifies live content. Backend RPC upload, selected
runtime startup, Win11 x64 execution, Linux/Windows transfer, migration and
actual in-core loading are still open. No global support capability is enabled.

Brief labels `dreamcast: redream` and `triforce: triforce` have **empty core**
in the pinned XML; these are not invented libretro core IDs. The fixture checks
use the actual manifest. Other named core labels in the batch are retained.

## Verification

Second pass, 2026-11-28: merged `win/integration-20261128` (`1dddcd4`) as
`5e9cb30` without conflicts. Integration owns the first-pass runner/application
fixes; the batch did not reclassify or suppress any test. Final required suites
were rerun after all implementation and fixture changes.

| Command | Result on macOS arm64 / Python 3.13.16 |
| --- | --- |
| Existing worktree `.venv` | Reused Python 3.13.16 environment; dependencies present, no reinstall needed. |
| `.venv/bin/python engine/tests/test_save_adapters.py RetroBatEvidenceTests` | Passed: 12 tests, all 19 groups / 30 manifest pairs covered through subtests. |
| `.venv/bin/python engine/tests/test_save_adapters.py` | Passed: 38 tests, also passed under the canonical runner. |
| `cd app && ../.venv/bin/pytest -q` | Passed: 717 tests, zero failures/skips, 135.39 seconds. |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | Exit 1: 99 selected files, 93 passed, six inherited macOS failed groups; two documented native-library exclusions. |
| Read-only six-file comparison against the integration worktree | Reproduced all six failing groups with `python -B tests/run.py --native` and the exact filenames below; no batch-caused failing groups. |
| `.venv/bin/python -m compileall -q engine/romm_sync_engine/retrobat_saves.py` and `git diff --check` | Passed. |

The six inherited groups are `test_bios_readiness_sigil.py`,
`test_dreamcast_sync.py`, `test_emulator_saves_process.py`,
`test_play_sessions_linux_boot.py`, `test_switch_content_sigil.py` and
`test_title_ids_sigil.py`. Four need unavailable native Sigil; two require Linux
`/proc`. None are batch-owned files. The read-only comparison worktree had
externally advanced to `d475caa`; it still reproduced the same groups, matching
the supplied integration report's `1dddcd4` baseline. No other worktree/branch
was edited. Previously inherited adapter failures are fixed by the integration
merge and the owned adapter test file now passes.
The canonical runner's two exclusions are `test_save_convert.py` and
`test_sigil_saves.py`; these are not executed passes or new batch exclusions.

First-pass failures remain recorded historically in the external
`_logs/emu-b4.result.md`; its `Second pass` section supersedes those counts.

No desktop/UI files are modified, so desktop npm checks are not required.
No background/tray/service policy, native game integration, push, issue comment
or other GitHub write is performed. Public source reads only were performed.
Integration and per-issue sources distinguish fixture automation from live
Windows acceptance, which remains open for every issue.
