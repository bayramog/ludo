# CORE-pcsx_rearmed / #111

Status: **implemented-automated, partial**. Variant: `psx`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[PCSX ReARMed docs](https://docs.libretro.com/library/pcsx_rearmed/) document
library `PCSX-ReARMed`, `<content>.srm` card slot 0 and optional shared
`pcsx-card2.mcd` slot 1. A ROM-named card is still a multi-save container;
the resolver refuses battery/card raw replacement, even if slot 2 is enabled.
Existing F3 game-aware conversion must establish actual card/game ownership.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; installed hashes and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Quick/slot42/auto/PNG fixtures; both memory-card modes refused by the raw-file resolver. Native card merge open. |
| Effective roots, overrides, region/member and containers | automated-only | Variant override/refusal tested; disc/M3U identity, actual card roots and generated config open. |
| Windows/Linux transfer or explicit incompatibility | open | No native transfer or version-specific codec evidence. |
| Native missing feature requires proof | open | Documented cards are not native unsupported; format-aware transfer remains open. |
