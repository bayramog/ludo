# CORE-vice_xplus4 / #139

**Implemented-automated for states; shared save containers refused.**
Variants: `c16`, `cplus4`.

[VICE docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/vice.md)
document frontend states and effective save-root `vice_work.d64/.d71/.d81`,
`vice_work/`, `vice_printer.txt`, plus M3U-created
`[M3U_FILE_NAME].save[DISK_INDEX].d64`.
[Source](https://github.com/libretro/vice-libretro/blob/1aee3768761e4dba73e794642d5bc71515618dee/libretro/libretro-core.c)
implements snapshot serialization;
[core metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/vice_xplus4_libretro.info)
uses `VICE xplus4`. Both manifest variants retain their own system root rather
than silently normalizing C16 into Plus/4. Disk/printer containers are refused.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Both inventory rows pinned; C16/Plus4 RomM mapping/model and binaries unresolved. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Both variants exercise quick/42/auto state bytes and paired PNG writer; disk merge/native playable evidence remains open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Separate `c16`/`cplus4` generated roots, all overrides and exact members tested; shared work/printer fixtures untouched. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native core/version/OS pairing; sharing a core does not establish compatible machine-state options. |
| Native missing features have authoritative proof, not invented N/A | open | Native snapshots/disks documented; absence of format-aware synchronization is not N/A. |

[Shared evidence](../core-save-evidence.md) records directory and recovery
contracts plus the opt-in-only production runtime seam.
