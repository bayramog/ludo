# EMU-winuae (#228)

**Automated configuration diagnostics only; transfers unknown.**
Research: 2026-11-28. Dependencies: #5, #16, #13; reuse #9/#12.
Variants: `amiga500`, `amiga1200`, `amiga4000`, `amigacd32`, `amigacdtv`.
The brief names `cd32`/`cdtv` cores; the pinned XML has no cores for either
WinUAE row. Fixtures cover both the literal manifest and these brief aliases;
this does not prove the launcher accepts the aliases.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, config, identity and RomM mapping | automated-only | Read-only effective INI lookup of `[WinUAE] StatefilePath`, `SaveimagePath`, `NVRAMPath`, relative to explicit launch CWD. `winuae64.exe` observed in current generator; installed version, selected UAE config/media and server mapping open. |
| Per-game saves without unrelated cards/HDD/userdata | open | Disk images, WHDLoad storage and CD32/CDTV NVRAM require ownership/format evidence. No disk/NVRAM or whole-directory transfer is enabled. |
| State slots/compression/version or native absence | open | Configured state directory is not proof of filename, slot or compatibility. Native absence is not asserted. |
| Windows/process-active/offline and Linux round trips | open | No device or emulator-produced fixture; recovery and compatibility unverified. |
| Every variant's fixture/live evidence | automated-only | All five manifest rows and both brief aliases fail closed; CRLF/BOM INI overrides exercised. Live evidence open. |

The 8.3.1 template sets `StatefilePath=..\..\saves\amiga\winuae\`
and `SaveimagePath=.\Saveimages\`. The current generator instead writes
`saves/<system>/winuae`, NVRAM and saveimages subdirectories, plus per-game
WHDLoad directories. **Do not silently replace template values with these
current generator rules**. Read the actual effective INI and UAE launch config.
Missing path keys remain unresolved (`None`), not another installation's path.
Second-pass fixtures exercise diagnostic paths separately for all five rows
and both aliases. Python INI `[DEFAULT]` inheritance is disabled: a setting
outside `[WinUAE]` cannot supply a missing emulator path. Whitespace-only
settings remain unresolved.

Sources: [8.3.1 INI](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/winuae/winuae.ini);
[8.3.1 manifest](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Uae.Generator.cs).
Generator revision is not tied to the shipped 8.3.1 launcher.

No production sync routing or data migration; backup/recovery/rollback remain
open. Existing F3 format-aware adapters must establish ownership before writes.
Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
