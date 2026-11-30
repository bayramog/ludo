# CORE-vice_xpet / #138

**Implemented-automated for states; shared save containers refused.** Variant: `pet`.

[VICE docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/vice.md)
document frontend states and work disk/printer names beneath the effective save
root: `vice_work.d64/.d71/.d81`, `vice_work/`, `vice_printer.txt`, and M3U
`[M3U_FILE_NAME].save[DISK_INDEX].d64`.
[Source](https://github.com/libretro/vice-libretro/blob/1aee3768761e4dba73e794642d5bc71515618dee/libretro/libretro-core.c)
serializes snapshots; [metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/vice_xpet_libretro.info)
names `VICE xpet`. PET disks/directory filesystems are not blanket copied into
a title-attributed save. No fictional cartridge SRAM filename is introduced.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Manifest/source pinned; installed binaries and PET model/RomM identity unknown. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Quick/42/auto byte fixtures and paired PNG recovery; actual native snapshot/disk progress unverified. |
| Effective roots, overrides, region/member identity and containers | automated-only | Exact `pet` system roots/all overrides/member fixtures; shared work disks/printer and unknown battery requests explicitly refused. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native transfer or state load pair; source support is not cross-version evidence. |
| Native missing features have authoritative proof, not invented N/A | open | Native disk persistence cannot be marked absent because its per-game adapter is unavailable. |

[Shared evidence](../core-save-evidence.md) supplies fixture paths,
backup/rollback and open production synchronization boundaries.
