# EMU-xemu-chihiro (#230)

**Automated shared-storage refusal and configuration diagnostics only.**
Research: 2026-11-28. Dependencies: #5, #16, #13; reuse #9/#12.
Variant: `chihiro / xemu-chihiro`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, config, identity and RomM mapping | automated-only | Effective `[sys.files]` HDD/EEPROM and `[chihiro.roms] snapshot_store_path` resolve from explicit launch CWD. Current generator identifies xemu executables; installed fork/version, game identity and server mapping open. |
| Per-game saves without unrelated storage | automated-only | Shared QCOW2 HDD and EEPROM bulk transfer is explicitly unsupported in Ludo. Format-aware title extraction/upload/restore remains open. |
| State slots/compression/version or native absence | automated-only | Shared `chihiro_snapshots.qcow2` is explicitly refused as a per-game state file. Native slot selection, container extraction and compatibility remain open; not native N/A. |
| Windows/process-active/offline and Linux round trips | open | No device or emulator-produced state/container round trip. |
| Variant fixtures/live evidence | automated-only | Pinned Chihiro variant and independent snapshot-store overrides are exercised. Live evidence open. |

8.3.1's Chihiro template points HDD/EEPROM at `saves/xbox`, **not**
`saves/chihiro`, and snapshot storage at
`..\..\saves\chihiro\chihiro_snapshots.qcow2`. The current generator
contains different initialization/migration logic, so no default rewrite or
emulator-name-based root guessing was added. Read the actual effective TOML.

Sources: [8.3.1 Chihiro TOML](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/xemu-chihiro/xemu.toml);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Xemu.Generator.cs).
Current source is not proof of 8.3.1 binary/version behavior.

No production sync routing, writes or migration. Existing F3 shared-format
refusal remains authoritative; backup/recovery/rollback acceptance is open.
Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
