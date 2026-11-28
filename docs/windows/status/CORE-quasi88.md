# CORE-quasi88 / #120

Status: **implemented-automated, partial**. Variant: `pc88`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[QUASI88 docs](https://docs.libretro.com/library/quasi88/) document library
`QUASI88`, frontend states and `.srm` as a differential of loaded disk changes
by default. Because that is disk-dependent data and the effective disk-write
option/member layout was not established, the battery path is refused instead
of pretending this is ordinary cartridge SRAM or replacing a disk image.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; installed hashes and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Quick/slot42/auto/PNG fixtures; differential disk-save layout/codec and native loading open. |
| Effective roots, overrides, region/member and containers | automated-only | Variant override and disk refusal tested; effective disk-write option, disk identity and generated roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No native version pair or disk-diff transfer. |
| Native missing feature requires proof | open | Documented native saves are unimplemented here, not N/A. |
