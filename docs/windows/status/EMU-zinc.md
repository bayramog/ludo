# EMU-zinc (#241)

**Unknown; no Windows save/state support claim.** Research: 2026-11-28.
Dependencies: #5, #16, #13; reuse #9/#12. Variant: `zinc / zinc`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Current generator identifies `ZiNc.exe`; 8.3.1 `zinc.cfg` contains ROM/sound options, not save roots. Installed version, actual game-number/ROM identity and server mapping unverified. |
| Per-game saves without unrelated NVRAM/storage | open | No authoritative 8.3.1 NVRAM filename/root or exclusive ownership established. No whole-emulator directory fallback. |
| State slots/compression/version or native absence | open | Absence of a state option in the RetroBat template is not native absence proof. Slots/format/compatibility remain unknown; no N/A. |
| Windows/process-active/offline and Linux round trips | open | No Windows device or emulator-produced artifacts. |
| Variant fixtures/live evidence | automated-only | Zinc variant explicitly reports unknown saves/states without guessing paths. Live evidence open. |

No inferred `saves/zinc`, per-game adapter, production sync routing, writes or
migration. Reuse existing F3 ownership/format contracts when evidence exists;
backup/failure recovery/rollback acceptance remains open.

Sources: [8.3.1 config](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/zinc/zinc.cfg);
[8.3.1 manifest](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Zinc.Generator.cs).
Current generator is not proof of the shipped 8.3.1 launcher/runtime version.

Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
