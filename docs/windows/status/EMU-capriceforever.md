# EMU-capriceforever (#160)

**Implemented-automated: effective snapshot root; disk saves remain open.**
Variants: `amstradcpc`, `gx4000` (no manifest cores). No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | automated-only | Resolves generated `Snapshot/SnapshotDirectory`, including explicit final overrides, for both variants. Exact executable/build, disk/cartridge identity and RomM mapping remain open. |
| Discover/upload/restore without unrelated shared data | automated-only | Whole shared disks/containers are refused. No disk mutation or title-to-snapshot filename heuristic is enabled. Per-game discovery/transport remains open. |
| State slots/compression/version compatibility or evidenced N/A | open | Template enables compressed SNA memory, ROMs, tape and disk-drive inclusion. Exact filenames/slots and version/embedded-media compatibility remain unknown; not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live Windows or Linux transfer; snapshots containing media require native evidence before acceptance. |
| Fixtures/live evidence for every variant | automated-only | Both variants resolve the configured snapshot root and refuse shared data. Live evidence remains open. |

Source: [RetroBat 8.3.1 Caprice.ini](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/capriceforever/Caprice.ini)
sets `SnapshotDirectory=..\..\saves\amstradcpc\capriceforever`,
`SNASaveCompressedMemory=1`, `SNASaveROMs=1`, `SNASaveTape=1`,
`SNASaveDiskDrives=1`. **The template points gx4000 at amstradcpc too**:
the implementation follows effective configuration, not a guessed system folder.
[Comparison generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/CapriceForever.Generator.cs)
can rewrite it per system; that revision is not proven to ship with 8.3.1.

Fixtures: `engine/tests/test_retrobat_saves.py` and
`fixtures/retrobat-save-configs.json`. Shared engine only, no automatic
installation save routing, migration or Linux/Decky behavior change.
