# CORE-genesis_plus_gx_wide / #65

**Implemented-automated for cartridge SRAM and explicit per-game CD BRAM/states.**
Variants: `megacd`, `megadrive`, `megadrive-msu`.
Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned Wide source](https://github.com/libretro/Genesis-Plus-GX-Wide/blob/b7ad005431f5f0b55e559f6d598d1ed2479bf13b/libretro/libretro.c)
and core information establish `Genesis Plus GX Wide`, save memory,
serialization and fork-prefixed `genesis_plus_gx_wide_system_bram`.
Explicit `"per game"` uses `<content stem>.brm`; absent/`"per bios"` shares
regional `scd_U.brm`/`scd_E.brm`/`scd_J.brm` and is refused.
Size-specific RAM-cart `.brm` files remain unsupported pending their own
ownership/option contract. No parent option key or state compatibility is borrowed.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | DLL/runtime, three mappings and MSU/disc membership unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | All variant fixtures; cartridge SRAM and opt-in CD BRAM backup/restore; slots/PNGs; live loads and cart RAM open |
| Roots, overrides, region/member identity and containers | automated-only | Library/config/member seam, fork option gate, shared BIOS/cart preservation; generated 8.3.1 config/option overrides open |
| Real Windows/Linux transfers or incompatibility | open | Parent/Wide states are not treated as compatible; no live Wide version pair |
| Authoritative native missing-feature proof | open | Unimplemented shared/cart codec is not native absence or N/A |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows round trips and MSU/region/disc compatibility remain open.
