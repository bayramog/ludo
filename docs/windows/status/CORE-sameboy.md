# CORE-sameboy / #123

**Implemented-automated; live acceptance remains open.**
Variants: `gb`, `gb2players`, `gbc`, `gbc2players`.

[Pinned libretro documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/sameboy.md)
establishes `SameBoy`, per-content `.srm`/`.rtc`, serialized states,
`sameboy_dual`, a second same-cart save named `.srm.2`, and the `gb_link_2p`
subsystem. The
[inspected source](https://github.com/libretro/SameBoy/blob/aa158a889a48b538a0302873704a34577c8eb67d/libretro/libretro.c)
exposes separate SRAM/RTC IDs for linked carts. A single-member identity cannot
represent that pair. Both 2-player variants and unknown/enabled dual mode are
explicitly refused, not partially restored as one `.srm`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata for every system | open | 8.3.1 inventory pinned; no installed core/RA hashes or RomM IDs. GB/GBC database labels are not RomM mappings. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Single-cart SRAM/RTC and state 42/quick/auto fixtures; paired PNG writer tested. Linked native saves/resume and production PNG transport remain open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Every listed variant exercises the shared resolver or no-write refusal; single-cart option must be explicitly disabled. Multi-cart member binding and `.srm.2` routing remain open. |
| Real Windows and compatible Linux transfers or exact incompatibility | open | No core executed. Version mismatch and unproven cross-OS envelope restores are refused. |
| Native missing features have authoritative proof, not invented N/A | open | Native linked saves are documented, not absent. Refusal means unimplemented identity support, never N/A. |

See [shared evidence](../core-save-evidence.md) for effective RetroBat roots,
fixtures, source/runtime boundaries, backup/rollback and verification. No live
Windows data writes or migration have been demonstrated.
