# EMU-ares (#155)

**Unknown: per-medium filenames and seven brief/core discrepancies remain open.**
No Windows device was used.

Brief variants:
`colecovision:ColecoVision`, `fds:FamicomDiskSystem`, `gamegear:GameGear`,
`gb:GameBoy`, `gba:GameBoyAdvance`, `gbc:GameBoyColor`,
`laseractive:MegaLD,NecLD`, `mastersystem:MasterSystem`, `megacd:MegaCD`,
`megadrive:MegaDrive`, `n64:Nintendo64`, `n64dd:Nintendo64DD`, `nes:Famicom`,
`ngp:NeoGeoPocket`, `ngpc:NeoGeoPocketColor`, `pcengine:PCEngine`,
`pcenginecd:PCEngineCD`, `satellaview:SuperFamicom`, `sega32x:Mega32X`,
`sg1000:SG-1000`, `snes:SuperFamicom`, `sufami:SuperFamicom`,
`supergrafx:SuperGrafx`, `wswan:WonderSwan`, `wswanc:WonderSwanColor`.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | open | Manifest omits Ares cores for fds, mastersystem, megacd, megadrive, nes, sega32x, sg1000. Those exact brief selections reject rather than silently aliasing. Exact executable/build, effective BML defaults and RomM mapping are unverified. |
| Discover/upload/restore without unrelated shared data | automated-only | All brief variants are covered by unknown/invalid-selection fixtures. Whole cards/disks are refused. Cartridge memories, FDS/N64DD media, multi-slot Sufami and shared cards need separate format/ownership evidence. |
| State slots/compression/version compatibility or evidenced N/A | open | Template exposes save/load/increment/decrement hotkeys, not state filenames, slot bounds, serialization compatibility or absence proof. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No native Ares/Windows/live RomM session or cross-OS build pair. |
| Fixtures/live evidence for every variant | automated-only | All 26 brief system/core pairs checked against the hashed pin; seven undeclared core pairs reject explicitly. Other pairs return unknown and refuse shared storage. Live evidence remains open. |

Sources: [pinned manifest](../sources/es_systems-8.3.1.cfg);
[RetroBat 8.3.1 settings.bml](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/ares/settings.bml)
has an empty `Paths/Saves`, so no effective root is inferable from the template.
[Comparison Ares generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Ares.Generator.cs)
sets `Paths/Saves` to `<effective saves>/<system>/ares`, but this revision is
not proven to ship with 8.3.1 and does not prove each medium's naming/ownership.

No per-system guessed extensions or bulk card restore, no BML default fallback,
installation-wide capability promotion, migration or Linux/Decky change.
