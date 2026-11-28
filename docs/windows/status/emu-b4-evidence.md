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
`SaveIdentity` and `FileSaveAdapter`; it introduces no shell dispatch or new
artifact format. Every batch system/core pair has a gate. Unknown runtimes raise
`NotImplementedError` **before any filesystem write**, even if a caller asks
for exclusive whole-file handling. This is an explicit unsupported **operation**
with capability `unknown`, not proof that the native emulator lacks saves/states.
No emulator receives a native-not-applicable designation.

`RetroBatEvidenceTests` in `engine/tests/test_save_adapters.py` compares all
19 runtime groups / 30 system-core pairs against the pinned manifest and
exercises save and state refusal for every unknown pair while retaining
unrelated sentinel bytes. Snes9x fixtures exercise both system roots, config
overrides, save/state envelope round trips, backups, failed writes, process-active
callbacks and conservative version/OS rejection. Backend RPC upload, selected
runtime startup, Win11 x64 execution, Linux/Windows transfer, migration and
actual in-core loading are still open. No global support capability is enabled.

Brief labels `dreamcast: redream` and `triforce: triforce` have **empty core**
in the pinned XML; these are not invented libretro core IDs. The fixture checks
use the actual manifest. Other named core labels in the batch are retained.

## Verification

| Command | Result on macOS arm64 / Python 3.13.16 |
| --- | --- |
| `python3.13 -m venv .venv && .venv/bin/pip install -e engine && .venv/bin/pip install -e 'app[test]'` | Passed. |
| `.venv/bin/python engine/tests/test_save_adapters.py RetroBatEvidenceTests` | Passed: 5 tests, all 30 manifest pairs covered through subtests. |
| `cd app && ../.venv/bin/pytest -q` | Failed: 29 failed, 622 passed, 3 skipped, 152.37 seconds. No app/desktop/UI code was changed; failures include pre-existing updater-method, setup, release-contract and isolation failures. |
| `cd engine && PATH=$PWD/../.venv/bin:$PATH tests/run.sh` | Blocked: exit 2 before execution, nine pre-existing unclassified test files in `scripts/test-platforms.json`. |
| Direct all-script probe using existing `scripts/test_support.run_child` and its isolated fixture environment | 101 scripts executed: 86 passed, 15 failed the existing failure/skip/zero-test gates. This diagnostic does not replace or claim success for the blocked required runner. |
| `.venv/bin/python -m compileall -q engine/romm_sync_engine/retrobat_saves.py` and `git diff --check` | Passed. |

The unclassified files are `test_emudeck_windows.py`, `test_es_de.py`,
`test_frontend_metadata.py`, `test_frontend_sync_safety.py`,
`test_retroarch_roundtrips.py`, `test_retrobat_export.py`,
`test_retrobat_inventory.py`, `test_save_adapters.py`, `test_windows_lifecycle.py`.
No test classifications were silently changed to make the runner green.

The diagnostic probe's 15 non-passing files are `test_bios_readiness_sigil.py`,
`test_dreamcast_sync.py`, `test_emulator_saves_process.py`,
`test_frontend_sync_safety.py`, `test_play_sessions_linux_boot.py`,
`test_retroarch_process_detect.py`, `test_retroarch_roundtrips.py`,
`test_retrobat_export.py`, `test_save_adapters.py`, `test_save_convert.py`,
`test_server_delete.py`, `test_sigil_saves.py`, `test_switch_content_sigil.py`,
`test_title_ids_sigil.py`, `test_windows_lifecycle.py`. The fixture environment
is isolated; missing Sigil, Linux-only process behavior and integration regressions
are not masked as support evidence.

Final commits and results are also recorded in the external `_logs/emu-b4.result.md`.
The unchanged baseline `test_save_adapters.py` also reproduces failures in
conversion staging, manual-restore backup expectations and slot-copy selection;
this is an additional baseline-failing file beyond the six named in the brief.
It was extracted from the initial HEAD and executed against the unchanged shared
engine to distinguish those failures from the new resolver cases.

No desktop/UI files are modified, so desktop npm checks are not required.
No background/tray/service policy, native game integration, push, issue comment
or other GitHub write is performed. The integration result path named in the task
was absent; the existing phase status documents/contracts were used instead.
