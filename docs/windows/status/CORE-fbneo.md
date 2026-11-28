# CORE-fbneo / #51

**Implemented-automated for ordinary arcade state names; subsystem/custom saves open.**
Variants: `cave`, `colecovision`, `cps1`, `cps2`, `cps3`, `fbneo`, `gamegear`,
`mastersystem`, `megadrive`, `msx1`, `msx2`, `msx2+`, `msxturbor`, `neogeo`,
`neogeocd`, `pcengine`, `pcenginecd`, `supergrafx`, `zx81`, `zxspectrum`.
Dependencies #5/#13; #9/#12/#16/#145 contracts reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/fbneo.md)
documents saves in `SAVEFILES_DIRECTORY/fbneo` and warns that updates can break
states. [Pinned source](core-b2-evidence.md) places EEPROM there, writes
driver/CD-prefix `.fs`, and uses `<driver>.memcard` or `shared.memcard`.
These names require resolved driver/CD identity and card policy, not ROM-stem
heuristics. Console/subsystem state basenames and multi-member identity are
not established here and explicitly remain unknown.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | Actual DLL/runtime hashes and all 20 mappings unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | All 20 fixtures: six ordinary arcade variants exercise slots/PNGs; 14 subsystem variants return unknown; custom saves refused |
| Roots, overrides, region/member identity and containers | automated-only | Config/member binding and `FinalBurn Neo` library name; shared/custom storage refused; driver/CD/subsystem resolution and generated 8.3.1 roots open |
| Real Windows/Linux transfers or incompatibility | open | Core-update incompatibility documented, not a tested live pair; no cross-version/OS support |
| Authoritative native missing-feature proof | open | Unknown subsystem/codec work is not native absence or N/A |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Actual Windows loads, card preservation, driver-bound saves and recovery remain open.
