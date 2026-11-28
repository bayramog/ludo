# CORE-fbalpha2012_neogeo / #50

**Implemented-automated for states; custom saves/cards open.**
Variants: `fbneo`, `neogeo`. Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned Neo Geo documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/fbalpha2012_neogeo.md)
and core information establish `FB Alpha 2012 Neo Geo` and serialization.
Parent-family driver `.fs` evidence does not prove the shipped Neo Geo core's
card ownership or complete persistent-file set. Cards and custom saves are
refused by the generic file seam, not relabelled as cartridge SRAM.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | Actual DLL/runtime and both RomM system mappings unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Both variant state/PNG fixtures; NVRAM/card progress and live resume open |
| Roots, overrides, region/member identity and containers | automated-only | Config/member binding and source library name; custom/shared cards refused; real generated 8.3.1 roots/options open |
| Real Windows/Linux transfers or incompatibility | open | No live pair; BIOS/AES/MVS options also need compatibility evidence |
| Authoritative native missing-feature proof | open | No N/A claim for custom saves or memory cards |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows transfers, unrelated-card preservation and recovery remain open.
