# CORE-genesis_plus_gx / #63

**Implemented-automated for cartridge SRAM and explicit per-game CD BRAM/states.**
Variants: `gamegear`, `mastersystem`, `megacd`, `megadrive`, `megadrive-msu`, `sg1000`.
Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/genesis_plus_gx.md)
and [source](core-b2-evidence.md) distinguish `.srm` from CD BRAM.
`genesis_plus_gx_system_bram = "per bios"` (also the missing-option default)
shares `scd_U.brm`/`scd_E.brm`/`scd_J.brm`; explicit `"per game"` uses
`<content stem>.brm`. The adapter requires a captured effective `"per game"`
option, otherwise returns unknown/unsupported before writing.
Source RAM-cart names include `128Kbit_cart.brm` through `4Mbit_cart.brm`,
or content-prefixed equivalents when configured per-game; these are not
the simplified docs' `cart.brm` and remain unimplemented, never bulk-copied.
MSU content assets are not save artifacts.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | DLL/runtime, six mappings, disc/MSU membership and options unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Every variant fixture; cartridge SRAM and opt-in CD BRAM backup/restore; slots/PNGs; native resume and cart RAM open |
| Roots, overrides, region/member identity and containers | automated-only | Config/member seam and per-game option gate; seeded shared BIOS/cart files preserved; generated 8.3.1 roots, core-option overrides and disc identity open |
| Real Windows/Linux transfers or incompatibility | open | No live pair; shared BRAM explicitly refused, not evidence of cross-OS compatibility |
| Authoritative native missing-feature proof | open | Shared/cart storage is native; missing merge/ownership evidence is not N/A |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Live Windows round trips and option/region/disc migration remain open.
