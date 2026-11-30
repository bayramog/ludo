# CORE-np2kai / #106

Status: **implemented-automated, partial**. Variant: `pc98`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[Neko Project II Kai docs](https://docs.libretro.com/library/neko_project_ii_kai/)
document folder `Neko Project II kai`, frontend states, no frontend battery
saves, and writable floppy/HDD content types. Disk/HDD images are explicitly
refused without an ownership- and format-aware adapter.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; installed library name/version/hash and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Quick/slot42/auto/PNG fixture round trips; disk writes refused. Native resume completeness open. |
| Effective roots, overrides, region/member and containers | automated-only | `pc98` override and refusal tested; actual generated roots, mutable disks and multi-member identity open. |
| Windows/Linux transfer or explicit incompatibility | open | No executed core/version pair. |
| Native missing feature requires proof | open | No frontend SRAM does not establish no persistence or installed-version N/A. |
