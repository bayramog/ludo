# EMU-xroar (#236)

**Automated explicit-option diagnostics; snapshot transfers unknown.**
Research: 2026-11-28. Dependencies: #5, #16, #13; reuse #9/#12.
Variants: `coco / xroar`, `dragon32 / xroar`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Current generator identifies `xroar.exe`, `-c xroar.conf`, machine/cart overrides and selected media. Installed version, effective paths and RomM mappings open for both systems. |
| Per-game saves without unrelated disks/HDD | open | Writable tape/floppy/HDD media needs ownership/format evidence. No storage-image bulk transfer. |
| State slots/compression/version or native absence | automated-only | Official 1.13 manual documents `.sna` and explicit `-snap-motoroff filename`; that path is fixture-tested for both systems. External ROM/disk references and installed-version compatibility prevent a transfer claim. No numbered-slot matcher. |
| Windows/process-active/offline and Linux round trips | open | No device or emulator-produced snapshot; external dependency relocation/recovery unverified. |
| Every variant's fixtures/live evidence | automated-only | Both manifest variants fail closed for transfers; decoded tape-write/motoroff-state overrides and missing/invalid paths are fixture-tested separately. No automatic `.sna` discovery; live evidence open. |

The manual's newer 1.x overview notes a new snapshot format for additional
machines. Do not infer interchangeable snapshots from `.sna` extensions or
synthetic byte round trips. Its mutable documentation is research evidence,
not a version pin for the 8.3.1 emulator binary.

Sources: [official 1.13 manual, snapshots](https://www.6809.org.uk/xroar/doc/xroar.shtml#Snapshots);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Xroar.Generator.cs);
[8.3.1 manifest](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg).
Current generator is not tied to the 8.3.1 shipped launcher.

## Second-pass source findings

The earlier `.html` manual link now returns 404; the official `.shtml` manual
was checked instead and identifies itself as version 1.13.
[File options](https://www.6809.org.uk/xroar/doc/xroar.shtml#File-options)
specify `-tape-write filename`, and
[debugging options](https://www.6809.org.uk/xroar/doc/xroar.shtml#Debugging-options)
specify `-snap-motoroff filename`, overwritten each time the tape motor turns
off. The shared `effective_option_locations` table diagnoses only those
decoded, session-effective paths. It does not merge configuration, detect
snapshot ownership, enable the operation or assume numbered slots.

The manual confirms floppy write-back is enabled by default in 1.x: selected
media is not safely interpreted as a separate game save. Snapshot dependencies
still reference external images by name. Version 1.13 documentation does not
establish the installed 8.3.1 runtime or a compatible Windows/Linux pair.

No production sync routing, writes or migration. Reuse F3 only with proven
ownership/dependencies; backup/failure recovery/rollback remain open.
Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
