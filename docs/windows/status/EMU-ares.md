# EMU-ares (#155)

**Implemented-automated: explicit BML save root and native state naming.**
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
| Executable/version, effective config, game identity, RomM mapping | automated-only | Resolves explicit generated BML `Paths/Saves`; empty defaults refuse. Manifest omits seven brief cores, which reject rather than aliasing. Exact installed build, automatic config provenance and RomM mapping remain open. |
| Discover/upload/restore without unrelated shared data | automated-only | Valid selections resolve explicit roots; undeclared brief cores reject. Whole cards/disks are refused. Cartridge memories, FDS/N64DD media, multi-slot Sufami and shared cards still need separate ownership evidence. |
| State slots/compression/version compatibility or evidenced N/A | automated-only | v146 source establishes UI slots 1-9 and override naming `<Saves>/<native root name>/<game prefix>.bsN`. Caller supplies the verified native system name; manifest cores are not directory aliases. Native per-system serialization, compression and installed-version compatibility remain open; not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No native Ares/Windows/live RomM session or cross-OS build pair. |
| Fixtures/live evidence for every variant | automated-only | All 26 brief pairs checked against the hashed pin; seven undeclared core pairs reject. All actual variants exercise BML roots and overrides. State slots, nested BML, empty defaults, unsupported forms and unsafe names have fixtures. Live evidence remains open. |

Sources: [pinned manifest](../sources/es_systems-8.3.1.cfg);
[RetroBat 8.3.1 settings.bml](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/ares/settings.bml)
has an empty `Paths/Saves`, so no effective root is inferable from the template.
[Comparison Ares generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Ares.Generator.cs)
sets `Paths/Saves` to `<effective saves>/<system>/ares`, but this revision is
not proven to ship with 8.3.1 and does not prove each medium's naming/ownership.

No per-system guessed extensions or bulk card restore, no BML default fallback,
installation-wide capability promotion, migration or Linux/Decky change.

Second-pass native references are pinned to Ares v146
(`41d1b7e57ddf9b664affaebe1f6fc01c3e816e13`):
[settings path fields](https://github.com/ares-emulator/ares/blob/v146/desktop-ui/settings/settings.cpp),
[single-line BML serialization](https://github.com/ares-emulator/ares/blob/v146/nall/nall/string/markup/bml.hpp),
[path override construction](https://github.com/ares-emulator/ares/blob/v146/desktop-ui/emulator/emulator.cpp),
[basename/prefix rules](https://github.com/ares-emulator/ares/blob/v146/nall/nall/location.hpp),
[state names](https://github.com/ares-emulator/ares/blob/v146/desktop-ui/program/states.cpp)
and [slot cycling](https://github.com/ares-emulator/ares/blob/v146/desktop-ui/input/hotkeys.cpp).
Undo-save `.bsu` and undo-load `.blu` are not numbered slots and are not
included by the helper. The native root is not the short manifest core:
[Game Boy load](https://github.com/ares-emulator/ares/blob/v146/desktop-ui/emulator/game-boy.cpp)
uses `[Nintendo] Game Boy`. Only a verified native root name is accepted from
the caller; no core-to-directory table is guessed.

The effective fixture's `saves/custom/ares` root is **synthetic**. This parser
supports Ares' serialized single-line BML; attributes, multiline values and
duplicate paths refuse explicitly. Empty `Paths/Saves` would use adjacent-game
native behavior, which is not enabled here because ownership is unverified.
These sources do not establish that RetroBat ships v146, nor authorize any
automatic file restore or imply that each medium supports serialization.
