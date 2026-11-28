# CORE-sameduck / #124

**Implemented-automated; live acceptance remains open.** Variant: `megaduck`.

[Documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/sameduck.md)
names `SameDuck` and supports states but lists Saves as supported without a
battery filename. The stronger
[source observation](https://github.com/libretro/SameDuck/blob/040e19c379f00dae10afe0eb0c1b2b019b985bbe/libretro/libretro.c)
returns NULL/zero for SRAM and RTC, including linked device IDs. The table
refuses frontend battery files rather than inventing `Game.srm`. That is a
revision-specific observation, not universal native absence in the bundled core.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Manifest is pinned; installed binaries and Mega Duck RomM ID are unknown. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | `megaduck` quick/42/auto byte fixtures and existing paired PNG recovery. Battery refuses explicitly; source/doc contradiction requires installed-version evidence. |
| Effective roots, overrides, region/member identity and containers | automated-only | Actual generated roots and all RA override layers tested; exact member required, unresolved archive refused. Other native persistence remains unknown. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native state load/resume or cross-OS core pair; envelope versions/OS are conservatively gated. |
| Native missing features have authoritative proof, not invented N/A | open | No frontend SRAM in the cited source; conflicting docs and unknown bundled revision prevent closing battery acceptance as N/A. |

[Shared evidence](../core-save-evidence.md) records paths, fixtures,
backup/rollback and the unavailable production installation-runtime seam.
