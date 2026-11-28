# CORE-mgba / #100

Status: **implemented-automated, partial**. Variants: `gba`, `sgb`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[mGBA libretro docs](https://docs.libretro.com/library/mgba/) document library
`mGBA`, `<content>.srm`, frontend states and optional SGB BIOS. Native RTC
serialization and additional persistence members are not established by that
directory table; no extra `.rtc` file is guessed.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Both manifest variants checked, not installed hashes or live RomM mappings. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Both variants' `.srm`, quick/slot42/auto/PNG candidates and synthetic byte restoration; native RTC/load behavior open. |
| Effective roots, overrides, region/member and containers | automated-only | `mGBA` game overrides and exact member validation; actual generated roots and SGB behavior open. |
| Windows/Linux transfer or explicit incompatibility | open | No tested runtime/core pair. |
| Native missing feature requires proof | open | No unsupported native feature inferred from missing fixtures. |
