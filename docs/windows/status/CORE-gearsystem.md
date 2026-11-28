# CORE-gearsystem / #62

**Implemented-automated for single-ROM SRAM/states; linked-mode contract open.**
Variants: `gamegear`, `mastersystem`, `multivision`, `sg1000`.
Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/gearsystem.md)
documents `.srm` and linked-mode `.srm2`. Screen 2's save name/location depends
on single-ROM versus two-ROM subsystem launch, and linked states have a distinct
format. The single resolved member seam covers ordinary SRAM/state files only;
`.srm2` and subsystem compatibility remain explicitly unsupported/unknown.
Multivision inventory does not establish content compatibility or RomM mapping.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | DLL/runtime, all four mappings and linked mode identity unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | All four SRAM/slot/PNG fixtures; linked SRAM/state round trips and actual cartridge support open |
| Roots, overrides, region/member identity and containers | automated-only | Exact member and library/config resolver; `.srm2`/shared containers refused; generated 8.3.1 roots open |
| Real Windows/Linux transfers or incompatibility | open | No live single/linked version pair; distinct linked format documented, not validated |
| Authoritative native missing-feature proof | open | Linked persistence exists; missing multi-ROM identity is not native N/A |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows round trips remain open; no legacy linked behavior changed.
