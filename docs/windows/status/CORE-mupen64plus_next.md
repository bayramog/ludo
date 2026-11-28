# CORE-mupen64plus_next / #101

Status: **implemented-automated, partial**. Variants: `n64`, `n64dd`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[Mupen64Plus-Next libretro docs](https://docs.libretro.com/library/mupen64plus/)
document library `Mupen64Plus-Next`, cartridge `<content>.srm` and frontend states.
64DD writable disks and Transfer Pak companion saves are not covered by the
cartridge rule; N64DD battery discovery is explicitly refused.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Both manifest variants checked; exact RetroBat core binary/version and RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | N64 `.srm`; both variants' quick/slot42/auto/PNG paths and synthetic restoration. N64DD persistence open. |
| Effective roots, overrides, region/member and containers | automated-only | Per-variant overrides tested; disk/Transfer Pak ownership, generated roots and native state completeness open. |
| Windows/Linux transfer or explicit incompatibility | open | No native transfer or compatible version pair. |
| Native missing feature requires proof | open | Disk refusal is adapter incompleteness, not native N/A. |
