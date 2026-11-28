# CORE-quasi88 / #120

Status: **implemented-automated, partial**. Variant: `pc88`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[QUASI88 docs](https://docs.libretro.com/library/quasi88/) document library
`QUASI88`, frontend states and `.srm` as a differential of loaded disk changes
by default. Second-pass [pinned file I/O](https://github.com/libretro/quasi88-libretro/blob/94ff9bbd03090699749e2098bb0d1c281ac4ea06/src/LIBRETRO/file-op.c)
settles the naming: `<save directory>/<individual disk stem>.srm`, NOT
the playlist stem. [Option handling](https://github.com/libretro/quasi88-libretro/blob/94ff9bbd03090699749e2098bb0d1c281ac4ea06/src/LIBRETRO/libretro.c)
uses `q88_save_to_disk_image`; `enabled` writes original images instead.
Only an exact single `.d88`/`.u88` member and captured `disabled` now resolve
a differential candidate. Playlist/subsystem identities, unknown/changed
modes and direct disk writes remain refused. No generic SRAM conversion or
disk replacement is performed; the disk image/version must remain compatible.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; installed hashes and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Single-disk `.srm` differences and quick/slot42/auto/PNG fixtures; native diff/state loading open. |
| Effective roots, overrides, region/member and containers | automated-only | Exact disk and captured diff mode tested; playlists/direct-image writes refused; generated roots and multi-disk mapping open. |
| Windows/Linux transfer or explicit incompatibility | open | No native version pair or disk-diff transfer. |
| Native missing feature requires proof | open | Documented native saves are unimplemented here, not N/A. |
