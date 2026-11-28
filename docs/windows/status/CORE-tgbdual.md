# CORE-tgbdual / #131

**Implemented-automated; live acceptance remains open.**
Variants: `gb`, `gb2players`, `gbc`, `gbc2players`.

[Documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/tgb_dual.md)
establishes `TGB Dual`, `.srm`, `.rtc`, states and
`tgbdual_gblink_enable`. The
[source](https://github.com/libretro/tgbdual-libretro/blob/0392c9c469e653205e471114c7949c07c83bfce9/libretro/libretro.cpp)
distinguishes single/dual modes and Game Boy-specific memory IDs.
Single-cart sync requires explicit disabled link mode. Both linked variants,
enabled/unknown mode and subsystem launches refuse single-member restoration.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | All four inventory rows pinned; native versions and GB/GBC RomM IDs unresolved. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Single-cart `.srm`/`.rtc` and quick/42/auto fixture round trips; paired PNG writer tested. Linked saves and actual progress remain open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Every variant is tested, including no-write linked refusal and exact member/option checks. No second-cart filename is guessed. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native Windows/Linux pairing; versioned adapters reject unproven transfers. |
| Native missing features have authoritative proof, not invented N/A | open | Native linked capabilities are documented; lack of multi-member routing is not native absence. |

[Shared evidence](../core-save-evidence.md) covers RetroBat roots, override
semantics, backups/rollback and open production installation wiring.
