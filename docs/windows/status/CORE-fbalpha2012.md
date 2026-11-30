# CORE-fbalpha2012 / #46

**Implemented-automated for states; custom saves open.** Variants: `cave`,
`cps1`, `cps2`, `cps3`, `fbneo`. Dependencies #5/#13; #9/#12/#16/#145 reused.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/fbalpha2012.md)
establishes library `FB Alpha 2012` and serialization. The
[source pin](core-b2-evidence.md) writes `<BurnDrv driver name>.fs` directly
under the effective SAVE_DIRECTORY and exposes no frontend save memory.
Driver identity cannot be inferred from arbitrary zip stems; high scores
and NVRAM need a driver-bound contract, not synthetic `.srm` support.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | Five system mappings and shipped DLL/runtime hashes unavailable |
| Battery, quick/numbered/auto states and thumbnails | automated-only | All five state/PNG slot fixtures; generic battery/custom `.fs` refused; live loads and driver-bound saves open |
| Roots, overrides, region/member identity and containers | automated-only | Exact member/config resolver and source library sorting; custom/shared saves refused; 8.3.1 generated roots still need capture |
| Real Windows/Linux transfers or incompatibility | open | No live pair; equal core name does not prove state compatibility |
| Authoritative native missing-feature proof | open | Null frontend SRAM is source evidence, not absence of native `.fs` saves; DLL-specific N/A not claimed |

See [shared source/fixture/recovery evidence](core-b2-evidence.md).
Live Windows round trips and actual arcade game/region identity remain open.
