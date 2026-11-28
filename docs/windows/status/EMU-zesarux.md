# EMU-zesarux (#240)

**Unknown; no Windows save/state support claim.** Research: 2026-11-28.
Dependencies: #5, #16, #13; reuse #9/#12.
Variant: `zxspectrum / zesarux`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Current generator identifies `zesarux.exe` and `.zesaruxrc`; installed version, effective media/config/session overrides and server mapping unverified. |
| Per-game saves without unrelated media/storage | open | No authoritative 8.3.1 save path/ownership rule established. Do not treat selected tape/disk media or an emulator directory as an owned save. |
| State slots/compression/version or native absence | open | Native state naming, formats and version compatibility not established; no N/A or guessed numbered-slot claim. |
| Windows/process-active/offline and Linux round trips | open | No device or emulator-produced artifacts. |
| Variant fixtures/live evidence | automated-only | Spectrum variant yields explicit unknown for saves/states; no path fallback. Live evidence open. |

The launcher generator alone is insufficient to prove writable-media
ownership or snapshot compatibility. No inferred `saves/zxspectrum`, production
sync routing, writes or migration. Existing F3 adapters need exact identity and
exclusive/format-aware ownership; backup/recovery/rollback remain open.

Sources: [8.3.1 manifest](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/ZEsarUX.Generator.cs).
Current generator is not proof of the shipped 8.3.1 launcher/runtime version.

Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
