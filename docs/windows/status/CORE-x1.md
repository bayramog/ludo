# CORE-x1 / #142

**Implemented-automated for state paths; disk containers refused.** Variant: `x1`.

[Pinned source](https://github.com/libretro/xmil-libretro/blob/3106aa54ffb244cca4019a6e95dacaa698781bc3/libretro/libretro.c)
names `x1` version `0.60`, implements `statsave_save_fh`/`statsave_load_fh`
serialization and exposes system RAM only. It attaches disk images through
`diskdrv_setfdd`; those are not frontend cartridge SRAM.
[Docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/x1.md)
and core metadata omit a state capability claim; the inspected source supplies
that narrower evidence, not a tested Windows DLL. `.d88` and other disk
containers require safe member-aware synchronization, not whole-file overwrite.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Source version 0.60 and manifest pinned, not installed hashes; Sharp X1 RomM/model mapping unknown. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Source-backed quick/42/auto byte fixtures and paired PNG writer; actual serialization/native loads unknown, battery/disk requests refused. |
| Effective roots, overrides, region/member identity and containers | automated-only | Exact `x1` roots and colliding core/system override filename tested; member bound explicitly, disk containers never bulk-restored. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native binary or OS/version pair tested; source serialization may contain machine-specific assumptions. |
| Native missing features have authoritative proof, not invented N/A | open | No frontend battery RAM at the source revision, but native disk writes and actual bundled capabilities remain unvalidated; no N/A closure. |

[Shared evidence](../core-save-evidence.md) records backups/rollback,
unresolved archive refusal, fixture-only scope and production runtime gaps.
