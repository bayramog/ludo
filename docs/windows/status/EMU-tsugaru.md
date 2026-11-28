# EMU-tsugaru (#226)

**Unknown; no Windows save/state support claim.** Research: 2026-11-28.
Dependencies: #5, #16, #13; reuse #9/#12 installation identity and discovery.
Variant: `fmtowns / tsugaru / tsugaru`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, game identity and RomM mapping | open | Generator identifies `Tsugaru_CUI.exe`; installed version, launch arguments/media identity and server platform mapping are unverified. |
| Per-game save discovery/upload/restore; unrelated storage preserved | open | No authoritative 8.3.1 per-game save location or ownership rule established. Writable media must not become a whole-disk fallback. |
| State slots, compression and version compatibility / native absence | open | Native naming, slots and format remain unknown; no N/A assertion. |
| Windows round trips, active process, offline recovery, Linux transfer | open | No Windows device or emulator-produced artifacts; no compatible OS/version pair evidenced. |
| Variant fixtures and live evidence | automated-only | `test_standalone_saves.py` covers the pinned variant and returns explicit `unknown` for saves/states; live evidence remains open. |

The shared `standalone_saves.save_capabilities` consumes existing
`RetroBatInstallation`/`LaunchContext` facts and `Capability` states. It does not
activate sync, upload a new envelope to RomM, or override F3/RetroArch behavior.
No data is written or migrated; backup/recovery/rollback acceptance is open
until an owned artifact can use the existing F3 adapters.

Sources: [8.3.1 manifest](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg);
[Tsugaru generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Tsugaru.Generator.cs).
The generator is a separately pinned current revision, **not proof of the
launcher shipped with 8.3.1**. Its executable/argument observations are research
leads, not validated effective Windows settings.

Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
