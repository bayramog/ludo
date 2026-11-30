# EMU-bizhawk (#158)

**Unknown: system-path precedence, game names and five core discrepancies.**
No Windows device was used.

Brief variants (54 system/core pairs):
`3ds:Encore`, `apple2:AppleII`, `atari2600:Atari2600Hawk`, `atari7800:A78`,
`channelf:ChannelFHawk`, `colecovision:Coleco`, `gamegear:SMSHawk`,
`gb:Gambatte,GBHawk,SameBoy`, `gba:mGBA`, `gbc:Gambatte,GBHawk,SameBoy`,
`intellivision:IntelliHawk`, `jaguar:Jaguar`, `jaguarcd:Jaguar`, `lynx:Handy`,
`mastersystem:SMSHawk`, `megadrive:Genplus-gx`, `n64:Ares64,Mupen64Plus`,
`nds:melonDS`, `nes:NesHawk,quickerNES`, `ngp:NeoPop`, `ngpc:NeoPop`,
`odyssey2:O2Hawk`, `pcengine:HyperNyma,PCEHawk,TurboNyma`,
`pcenginecd:HyperNyma,PCEHawk,TurboNyma`, `pcfx:PCFX`,
`psx:Nymashock,Octoshock`, `saturn:Saturnus`, `sega32x:PicoDrive`,
`sg1000:SMSHawk`, `sgb:BSNES,Gambatte`, `snes:BSNES,Faust,Snes9x`,
`supergrafx:HyperNyma,PCEHawk,TurboNyma`, `uzebox:Uzem`, `vectrex:VectrexHawk`,
`virtualboy:VirtualBoyee`, `wswan:Cygne`, `wswanc:Cygne`, `zxspectrum:ZXHawk`.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | open | Pinned manifest omits cores for mastersystem, megadrive, saturn, sega32x, sg1000. Exact brief selections reject; no silent core aliases. Effective system/base JSON paths, game-database naming, build and RomM mapping remain unknown. |
| Discover/upload/restore without unrelated shared data | automated-only | All 54 pairs exercise unknown or invalid-selection refusal; whole shared cards/disks/User directories are refused. SaveRAM is not assumed interchangeable across cores, nor named from a ROM stem. |
| State slots/compression/version compatibility or evidenced N/A | open | Exact native names, state container/core compatibility and slot translation are not established. No N/A claim for any core. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live BizHawk/Windows/RomM session or compatible cross-OS core/build pair. |
| Fixtures/live evidence for every variant | automated-only | All 54 brief pairs independently transcribed in `test_retrobat_saves.py`; five absent core pairs explicitly reject. Live evidence remains open. |

Sources: [pinned manifest](../sources/es_systems-8.3.1.cfg);
[RetroBat 8.3.1 config.ini](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/bizhawk/config.ini)
is **JSON**, with Global_NULL and system-specific Base/Savestates/Save RAM/User
path entries; not an INI and not one universal save root.
[Comparison generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Bizhawk.Generator.cs)
rewrites Save RAM to `<effective saves>/<system>/bizhawk` and states to
executable-relative `sstates/<system>`; its revision is **not established as
the 8.3.1 binary**. These paths are not enabled defaults.

The pinned manifest also lists `tic80:TIC-80`: it is outside the approved
hardware/brief scope and is not added to this adapter batch.
No JSON path fallback, generic userdata copy, automatic capability promotion,
new parallel abstractions or legacy/Linux/Decky changes.

Second-pass review closes a fixture gap: in addition to rejecting the five
undeclared brief core pairs, the actual pinned no-core variants for those
systems now explicitly exercise unknown/shared-storage refusal. No omitted
core is silently treated as the corresponding brief label.
