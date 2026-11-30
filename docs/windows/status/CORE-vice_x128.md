# CORE-vice_x128 / #135

**Implemented-automated for states; shared save containers refused.** Variant: `c128`.

[VICE docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/vice.md)
document frontend states and fixed save-root `vice_printer.txt`,
`vice_work.d64/.d71/.d81`, `vice_work/`, and M3U-generated
`[M3U_FILE_NAME].save[DISK_INDEX].d64`. These are not cartridge `.srm`.
[Source](https://github.com/libretro/vice-libretro/blob/1aee3768761e4dba73e794642d5bc71515618dee/libretro/libretro-core.c)
implements VICE snapshot serialization and exposes system RAM only.
[Metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/vice_x128_libretro.info)
uses library `VICE x128`, unlike the older docs' `vice_x128` label.
Actual library name/config must be supplied; no title-case guess.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | `c128` inventory/source pins only; installed versions and RomM C128 identity unknown. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Quick/42/auto byte fixtures and paired PNG writer; save disks/printer persistence explicitly unsupported pending ownership/merge. |
| Effective roots, overrides, region/member identity and containers | automated-only | Exact `c128` generated roots and RA override layers tested; shared disk/printer fixtures remain unchanged. M3U save-disk formats are not whole-file copied. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native snapshots loaded or OS/version pair tested; conservative envelope checks apply. |
| Native missing features have authoritative proof, not invented N/A | open | Native snapshots/disk writes exist; lack of safe disk synchronization is unimplemented, not N/A. |

[Shared evidence](../core-save-evidence.md) records backup/rollback, all
fixture boundaries and the opt-in-only production installation seam.
