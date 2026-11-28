# CORE-nekop2 / #102

Status: **implemented-automated, partial**. Variant: `pc98`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[Neko Project II libretro docs](https://docs.libretro.com/library/nekop2/)
document library `Neko Project II`, states, and no frontend battery-save
feature. PC-98 progress can live in writable floppy/HDD images; those are not
owned per-title SRAM and are explicitly refused without a format-aware adapter.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest fixture checked; installed version/hash and RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Quick/slot42/auto/PNG candidates round trip synthetic bytes; disk saves refused. Native resume open. |
| Effective roots, overrides, region/member and containers | automated-only | `pc98` override path tested; mutable media, generated roots and multi-disk identity open. |
| Windows/Linux transfer or explicit incompatibility | open | No executed runtime/version pair. |
| Native missing feature requires proof | open | Docs establish no frontend SRAM, not no game persistence or installed-version N/A. |
