# CORE-vice_x64sc / #137

**Implemented-automated for states; shared save containers refused.** Variant: `c64`.

[VICE docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/vice.md)
and [source](https://github.com/libretro/vice-libretro/blob/1aee3768761e4dba73e794642d5bc71515618dee/libretro/libretro-core.c)
establish frontend snapshot serialization and fixed save-root work disks,
printer output and directory filesystem:
`vice_work.d64/.d71/.d81`, `vice_printer.txt`, `vice_work/`.
M3U `#SAVEDISK` uses `[M3U_FILE_NAME].save[DISK_INDEX].d64`.
[Core metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/vice_x64sc_libretro.info)
names `VICE x64sc`; the `vice_x64` core is not interchangeable.
All battery/disk requests refuse until format-aware per-game ownership exists.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Inventory/source pins only; native binaries, C64 RomM IDs and member/region identity unresolved. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Core-bound quick/42/auto byte fixtures and paired PNG writer; actual state load and disk merge not demonstrated. |
| Effective roots, overrides, region/member identity and containers | automated-only | Exact `c64` system and `VICE x64sc` override fixtures; shared container/printer bytes never overwritten. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native pair tested; version/OS differences reject before writing. |
| Native missing features have authoritative proof, not invented N/A | open | Native snapshot/disk persistence exists; unsupported synchronization is not N/A. |

[Shared evidence](../core-save-evidence.md) records paths, identity,
backup/rollback, verification and unavailable production runtime wiring.
