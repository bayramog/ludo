# CORE-gearcoleco / #60

**Implemented-automated for cartridge SRAM/states; ADAM media saves open.**
Variants: `adam`, `colecovision`. Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/gearcoleco.md)
documents `.srm`, states and ADAM writable working copies:
`*.gearcoleco.ddp`/`*.gearcoleco.dsk` include content name, original checksum
and drive slot. `gearcoleco_adam_writable_media` selects working copies;
original media is not overwritten. The exact working-copy filename algorithm
and multi-drive ownership are unimplemented, so ADAM media is refused.
ADAM states require the same firmware, cartridge and mounted media set.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | DLL/runtime, both mappings and ADAM media/firmware set unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | ColecoVision SRAM backup/restore; both state/PNG variants; ADAM media saves and live resume open |
| Roots, overrides, region/member identity and containers | automated-only | Exact-member config seam; ADAM working copies refused rather than whole-disk copying; real 8.3.1 options/paths open |
| Real Windows/Linux transfers or incompatibility | open | No live pair; ADAM media/firmware matching not represented by fixture bytes |
| Authoritative native missing-feature proof | open | Native ADAM persistence exists at research revision; missing codec is not N/A |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows saves, multi-drive preservation and recovery remain open.
