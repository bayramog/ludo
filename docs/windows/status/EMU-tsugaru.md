# EMU-tsugaru (#226)

**Automated explicit-option diagnostics; transfers unknown.** Research: 2026-11-28.
Dependencies: #5, #16, #13; reuse #9/#12 installation identity and discovery.
Variant: `fmtowns / tsugaru / tsugaru`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, game identity and RomM mapping | open | Generator identifies `Tsugaru_CUI.exe`; installed version, launch arguments/media identity and server platform mapping are unverified. |
| Per-game save discovery/upload/restore; unrelated storage preserved | open | No authoritative 8.3.1 per-game save location or ownership rule established. Writable media must not become a whole-disk fallback. |
| State slots, compression and version compatibility / native absence | automated-only | Native file commands and explicitly configured quick-state filename are established for a pinned source revision; ownership/dependencies and installed-version compatibility remain open. No automatic numbered-slot matcher or N/A assertion. |
| Windows round trips, active process, offline recovery, Linux transfer | open | No Windows device or emulator-produced artifacts; no compatible OS/version pair evidenced. |
| Variant fixtures and live evidence | automated-only | Manifest variant returns explicit unknown transfers; decoded CMOS/quick-state option overrides, missing options, unsafe paths and unexpanded special paths are fixture-tested without writes. Live evidence remains open. |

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

## Second-pass source findings

[Native argument parser](https://github.com/captainys/TOWNSEMU/blob/1ca4ec4f05cc55458e0d4a7a661559af9b068529/src/main_cui/argv/townsargv.cpp#L1087-L1129)
uses `-QUICKSTATESAVE filename` (not the help text's differently spelled
`-QUICKSAVESTATE`). `QSAVE`/`QLOAD` use that exact configured file.
`SAVESTATE filename`/`LOADSTATE filename` accept a caller-selected filename;
`SAVESTATEM number` stores a state in RAM, not a numbered disk slot.
See [command implementation](https://github.com/captainys/TOWNSEMU/blob/1ca4ec4f05cc55458e0d4a7a661559af9b068529/src/main_cui/command/townscommand.cpp#L1466-L1530).

`effective_option_locations` reads only decoded, session-effective `-CMOS`
and `-QUICKSTATESAVE` values against an explicit launch CWD. It does not parse
raw argv, combine a `.tsugaru` profile with overrides, or infer a game name.
[Special-path expansion](https://github.com/captainys/TOWNSEMU/blob/1ca4ec4f05cc55458e0d4a7a661559af9b068529/src/cpputil/cpputil.cpp#L1183-L1238)
uses `${name}`; unresolved placeholders are rejected and aliases must already
be expanded by the caller. The [official command documentation](https://github.com/captainys/TOWNSEMU/blob/1ca4ec4f05cc55458e0d4a7a661559af9b068529/command.md)
identifies CMOS as machine BIOS settings, not a game's save.

[State serialization](https://github.com/captainys/TOWNSEMU/blob/1ca4ec4f05cc55458e0d4a7a661559af9b068529/src/towns/townsstate.cpp#L5-L29)
writes length-prefixed device data and documents external image search rules;
hard disks are not auto-mounted from a state. A quick-state file therefore
does not prove a self-contained, per-game or cross-version artifact. This
source revision is not a pin for the emulator binary installed by 8.3.1.

Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
