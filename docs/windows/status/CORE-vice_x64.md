# CORE-vice_x64 / #136

**Implemented-automated for states; shared save containers refused.** Variant: `c64`.

[VICE docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/vice.md)
document frontend states, shared save-root `vice_printer.txt`,
`vice_work.d64/.d71/.d81`, `vice_work/`, and M3U-created
`[M3U_FILE_NAME].save[DISK_INDEX].d64`. None becomes a guessed `.srm`.
[Source](https://github.com/libretro/vice-libretro/blob/1aee3768761e4dba73e794642d5bc71515618dee/libretro/libretro-core.c)
implements snapshot serialization; the actual
[library name](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/vice_x64_libretro.info)
is recorded as `VICE x64`; the installed DLL name remains unverified.
It is distinct from `VICE x64sc`; states are never relabelled
between those cores.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | `c64` inventory/source pinned; native hashes and RomM C64/member identity unknown. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Quick/42/auto byte fixtures and paired PNG recovery; actual native snapshots and safe disk saves remain open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Exact `c64` roots/library overrides/member tested; shared work disks/printer and unknown `.srm` refuse without writes. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native core pair or transferable snapshot evidence; source serialization does not prove compatibility. |
| Native missing features have authoritative proof, not invented N/A | open | Native disks/snapshots documented; no container adapter is not native absence. |

[Shared evidence](../core-save-evidence.md) supplies effective directories,
fixtures, backups/rollback and production runtime limitations.
