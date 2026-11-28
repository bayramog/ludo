# CORE-pokemini / #114

Status: **implemented-automated, partial**. Variant: `pokemini`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[PokeMini docs](https://docs.libretro.com/library/pokemini/) document library
`PokeMini`, `<content>.eep` and frontend states.
[Source](https://github.com/libretro/PokeMini/blob/master/libretro/libretro.c)
disables shared EEPROM and constructs its EEPROM filename from frontend save
directory plus content basename. It does not justify treating `.eep` as `.srm`.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; installed hashes and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | `.eep`, quick/slot42/auto/PNG fixture round trips; native EEPROM/state loading open. |
| Effective roots, overrides, region/member and containers | automated-only | Exact member/game override tested; actual generated RetroBat roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No native runtime pair. |
| Native missing feature requires proof | open | No unverified feature marked N/A. |
