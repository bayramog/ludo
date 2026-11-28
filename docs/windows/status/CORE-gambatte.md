# CORE-gambatte / #59

**Implemented-automated; live Windows acceptance open.** Variants: `gb`, `gbc`.
Dependencies reviewed: #5/#13; #9/#12/#16/#145 contracts reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/gambatte.md)
documents `.srm` and states. The [source pin](core-b2-evidence.md) additionally
exposes RTC memory: the table preserves distinct `<content stem>.srm` and
`<content stem>.rtc`, rather than dropping the clock or combining bytes.
Whether a particular cartridge produces either component is content-dependent.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM mapping | open | Installed DLL/runtime hashes and `gb`/`gbc` metadata unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Both variants round-trip synthetic SRAM/RTC, backup files and slot/PNG paths; live RTC progression and resume open |
| Effective roots, overrides, region/member identity and containers | automated-only | Exact member and core-library sorting; game override fixtures; card/HDD/NAND/container refusal; real generated config still required |
| Real Windows/Linux transfers or explicit incompatibility | open | Unproven cross-OS pairs and unequal versions refused; no live compatibility claim |
| Authoritative proof for native missing features | open | No missing feature claimed N/A; installed content/core capability remains unverified |

See [shared source, root, fixture and recovery evidence](core-b2-evidence.md).
No settings or content migration; Linux/Decky paths unchanged.
