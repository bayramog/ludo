# EMU-xroar (#236)

**Unknown transfers; native snapshot dependencies documented.**
Research: 2026-11-28. Dependencies: #5, #16, #13; reuse #9/#12.
Variants: `coco / xroar`, `dragon32 / xroar`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Current generator identifies `xroar.exe`, `-c xroar.conf`, machine/cart overrides and selected media. Installed version, effective paths and RomM mappings open for both systems. |
| Per-game saves without unrelated disks/HDD | open | Writable tape/floppy/HDD media needs ownership/format evidence. No storage-image bulk transfer. |
| State slots/compression/version or native absence | open | Official manual documents Ctrl+S snapshots and `.sna` loading; external ROM/disk images are referenced by filename, not embedded. No safe ROM-stem/numbered-slot convention or version/OS compatibility established. |
| Windows/process-active/offline and Linux round trips | open | No device or emulator-produced snapshot; external dependency relocation/recovery unverified. |
| Every variant's fixtures/live evidence | automated-only | Both manifest variants fail closed with unknown saves/states; no auto `.sna` discovery. Live evidence open separately. |

The manual's newer 1.x overview notes a new snapshot format for additional
machines. Do not infer interchangeable snapshots from `.sna` extensions or
synthetic byte round trips. Its mutable documentation is research evidence,
not a version pin for the 8.3.1 emulator binary.

Sources: [official manual, snapshots](https://www.6809.org.uk/xroar/doc/xroar.html#Snapshots);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Xroar.Generator.cs);
[8.3.1 manifest](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg).
Current generator is not tied to the 8.3.1 shipped launcher.

No production sync routing, writes or migration. Reuse F3 only with proven
ownership/dependencies; backup/failure recovery/rollback remain open.
Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
