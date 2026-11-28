# CORE-neocd / #103

Status: **implemented-automated, partial**. Variant: `neogeocd`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[NeoCD libretro docs](https://docs.libretro.com/library/neocd/) expose
`neocd_per_content_saves`, default Off, and library `NeoCD`.
[Core source](https://github.com/libretro/neocd_libretro/blob/master/src/libretro.cpp)
uses `Libretro::BackupRam::save()` and serialization. Exact backup-RAM filename
and per-content option handling were not established; both shared and per-game
battery modes are refused, including when the caller requests per-game saves.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; installed core/hash and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Quick/slot42/auto/PNG fixture round trips; backup-RAM discovery/codec open. |
| Effective roots, overrides, region/member and containers | automated-only | Override and explicit battery refusal tested; exact native backup-RAM roots/names and generated launch config open. |
| Windows/Linux transfer or explicit incompatibility | open | No native transfer or measured compatible version pair. |
| Native missing feature requires proof | open | Per-game backup RAM is unimplemented here, not native unsupported. |
