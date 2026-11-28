# CORE-vice_xvic / #140

**Implemented-automated for states; save containers refused.** Variant: `c20`.

[VICE docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/vice.md)
document VIC-20 Mega-Cart `<content>.nvr`, shared effective-save-root
`vice_work.d64/.d71/.d81`, `vice_work/`, `vice_printer.txt`, and M3U-generated
`[M3U_FILE_NAME].save[DISK_INDEX].d64`. `.nvr` is not silently substituted with
`.srm`; ownership/format-aware handling remains unimplemented.
[Source](https://github.com/libretro/vice-libretro/blob/1aee3768761e4dba73e794642d5bc71515618dee/libretro/libretro-core.c)
implements snapshot serialization and
[metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/vice_xvic_libretro.info)
names `VICE xvic`. The RetroBat system is exactly `c20`, not a guessed `vic20`
directory or inferred RomM ID.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | `c20` inventory/source pin only; actual binaries, VIC-20 RomM/member identity unresolved. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Quick/42/auto state byte fixtures and paired PNG recovery; `.nvr`/disk/printer requests explicitly refused. |
| Effective roots, overrides, region/member identity and containers | automated-only | Exact `c20` root and all override layers/member tested; unrelated shared files unchanged. Mega-Cart and save-disk ownership remain open. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native core pair or actual progress restored; version/OS envelope gates remain conservative. |
| Native missing features have authoritative proof, not invented N/A | open | Native Mega-Cart/disk saves exist; unimplemented `.nvr` handling is not native absence. |

[Shared evidence](../core-save-evidence.md) supplies locations,
backup/rollback and open production-runtime acceptance.
