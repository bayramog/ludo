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
The second-pass [source pin](https://github.com/drhelius/Gearsystem/blob/bcf7408f1b6872016d1492536ec9c9cab7ce7b10/platforms/libretro/libretro.cpp)
confirms `gearsystem_link_enable` and the `gg_link_2p` subsystem, which enables
linking regardless of the option. Both SRAM and states now require captured
`gearsystem_link_enable = "Disabled"` **and** an explicitly empty subsystem.
Missing launch facts return unknown; linked/nonempty subsystem facts return
unsupported before construction. A single ROM path is not evidence of a
single-machine session. Live subsystem/options capture is still unwired.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | DLL/runtime, all four mappings and linked mode identity unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | All four captured-single-session SRAM/slot/PNG fixtures; unknown/linked sessions refused; live cartridge support open |
| Roots, overrides, region/member identity and containers | automated-only | Exact member, explicit empty subsystem and disabled-link gate; `.srm2`/shared containers refused; generated 8.3.1 roots open |
| Real Windows/Linux transfers or incompatibility | open | No live single/linked version pair; distinct linked format documented, not validated |
| Authoritative native missing-feature proof | open | Linked persistence exists; missing multi-ROM identity is not native N/A |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows round trips remain open; no legacy linked behavior changed.
