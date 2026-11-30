# CORE-opera / #108

Status: **implemented-automated, partial**. Variant: `3do`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[Opera docs](https://docs.libretro.com/library/opera/) document library `Opera`,
`opera_nvram_storage` values `per game`/`shared`, per-game `<content>.srm`,
and shared `3DO.nvram` plus `3DO.nvram.tmp`. Only explicitly resolved `per game`
mode returns a save candidate. Shared or unknown mode is refused; it never
uploads the console-wide NVRAM container.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; installed hashes and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Explicit per-game `.srm`, quick/slot42/auto/PNG fixture restoration. Native NVRAM loading open. |
| Effective roots, overrides, region/member and containers | automated-only | Game override and shared/unknown NVRAM refusal tested; actual effective core option and generated roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No runtime pair tested. |
| Native missing feature requires proof | open | Shared storage is supported natively but refused by this non-format-aware adapter. |
