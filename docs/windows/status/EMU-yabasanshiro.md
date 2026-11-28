# EMU-yabasanshiro (#237)

**Automated backup-RAM refusal and configuration diagnostics only.**
Research: 2026-11-28. Dependencies: #5, #16, #13; reuse #9/#12.
Variant: `saturn / yabasanshiro`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, config, identity and RomM mapping | automated-only | Explicit effective `yabause.ini` keys `[0.9.11] General\SaveStates` and `Memory\Path` are read relative to launch CWD. Current generator identifies `yabasanshiro.exe`; installed version/game serial and server mapping open. |
| Per-game saves without unrelated shared storage | automated-only | Shared backup RAM explicitly refused by Ludo; format-aware per-title extraction/upload/restore remains open. |
| State slots/compression/version or native absence | open | A state directory does not establish filenames, slots, compression or compatibility. No native N/A claim. |
| Windows/process-active/offline and Linux round trips | open | No device or emulator-produced artifacts. |
| Variant fixtures/live evidence | automated-only | Saturn variant and BOM/CRLF INI path overrides exercised; no writes. Live evidence open. |

The current generator sets backup RAM to
`saves/saturn/yabasanshiro/bkram.bin` and states to
`saves/saturn/yabasanshiro/sstates`. These are **not confirmed defaults for the
launcher shipped with 8.3.1**; diagnostics read only actual supplied settings.
`bkram.bin` cannot be uploaded as one game's save. Missing/blank keys remain
unresolved rather than selecting another root.

Sources: [8.3.1 manifest](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Yabasanshiro.Generator.cs).

No production sync routing, writes or migration. Reuse F3 format-aware
ownership before transfers; backup/failure recovery/rollback remain open.
Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
