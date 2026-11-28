# CORE-vecx / #134

**Implemented-automated; live acceptance remains open.** Variant: `vectrex`.

[Inspected source](https://github.com/libretro/libretro-vecx/blob/dccff5402a16d1ea7c112095a8e42632bf149506/libretro.c)
names `VecX`, implements serialization and exposes only system RAM through
the memory API, not frontend battery RAM. Generic `.srm` requests are refused.
[Docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/vecx.md)
list Saves as supported, and
[metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/vecx_libretro.info)
uses `vecx` casing. The actual binary library name is required for overrides;
neither contradictory label is guessed into an installation directory.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Inventory and source pins; installed hash/library casing and Vectrex RomM ID unknown. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Quick/42/auto fixtures and paired PNG writer. Frontend battery refuses at the inspected revision; actual loads and native persistence unknown. |
| Effective roots, overrides, region/member identity and containers | automated-only | Generated roots/all override layers and exact member tested, including the source library casing; no unrelated `.srm` copied. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native binary or OS/version pair exercised. |
| Native missing features have authoritative proof, not invented N/A | open | Source has no frontend battery RAM, but docs conflict and bundled revision is unknown; not closed as native N/A. |

[Shared evidence](../core-save-evidence.md) records byte-only fixtures,
backup/rollback and production runtime/thumbnail gaps.
