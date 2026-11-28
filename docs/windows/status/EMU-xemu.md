# EMU-xemu (#229)

**Automated shared-storage refusal and configuration diagnostics only.**
Research: 2026-11-28. Dependencies: #5, #16, #13; reuse #9/#12.
Variant: `xbox / xemu`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, config, identity and RomM mapping | automated-only | Effective TOML `[sys.files] hdd_path/eeprom_path` read with explicit launch CWD, including absolute/UNC overrides. Current generator identifies `xemu.exe`/`xemuw.exe`; installed version, guest title identity and RomM mapping open. |
| Per-game save discovery/upload/restore without unrelated storage | automated-only | Ludo capability explicitly refuses bulk HDD/EEPROM synchronization. Per-title guest-filesystem extraction/upload/restore remains open; no QCOW2 fallback. |
| State slots/compression/version or native absence | open | Native states and their dependencies/compatibility are not established for the installed version. No N/A claim. |
| Windows/process-active/offline and Linux round trips | open | No Windows device or emulator-produced round trip. |
| Variant fixtures/live evidence | automated-only | Manifest variant, relative/absolute/UNC path overrides, malformed/unsafe settings and missing config are exercised. Live evidence open. |

The 8.3.1 template stores HDD at `..\..\saves\xbox\xbox_hdd.qcow2`
and EEPROM at `..\..\saves\xbox\eeprom.bin`, relative to the emulator's
working directory. These are **shared machine artifacts**, not ROM-stem saves.
The current generator can modify these paths; only the supplied effective
config is read. Missing/blank keys stay unresolved.

Sources: [8.3.1 TOML](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/xemu/xemu.toml);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Xemu.Generator.cs).
The generator is not proof of the 8.3.1 shipped launcher/runtime version.

Capabilities use the existing F2 contract; diagnostics are opt-in engine
functions, not a production sync route. F3 requires format-aware extraction
before writing shared storage. No writes/migration; backup, failure recovery
and rollback acceptance remain open.
Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
