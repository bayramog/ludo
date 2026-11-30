# CORE-race / #121

Status: **implemented-automated, partial**. Variants: `ngp`, `ngpc`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[RACE docs](https://docs.libretro.com/library/race/) document library `RACE`,
`<content>.ngf` cartridge battery saves and frontend states. `.ngf` is preserved
as its own native artifact name, not relabelled `.srm`; native flash/save codec
compatibility with other NGP cores remains unverified.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Both manifest variants checked; installed hashes and live RomM mappings absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Both variants' `.ngf`, quick/slot42/auto/PNG fixture round trips; native flash/state loading open. |
| Effective roots, overrides, region/member and containers | automated-only | Both game overrides and exact member naming tested; generated RetroBat roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No native transfer or version-specific codec evidence. |
| Native missing feature requires proof | open | No unverified feature marked N/A. |
