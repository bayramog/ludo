# CORE-stella2014 / #128

**Implemented-automated for Atari 2600; Atari 5200 remains unknown.**
Variants: `atari2600`, `atari5200`.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/stella2014.md)
and [core metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/stella2014_libretro.info)
establish `Stella 2014`, Atari 2600 content and state support; docs mark Saves
unsupported. The RetroBat manifest also lists Atari 5200, which these sources
do not establish. The table refuses **both** save and state operations for
that anomalous row; inventory is never interpreted as native compatibility.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Both manifest rows pinned; Atari 5200 discrepancy, binaries and RomM IDs unresolved. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Atari 2600 state quick/42/auto fixtures; Atari 5200 no-write refusal. Battery unavailable in docs, installed/native persistence still open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Atari 2600 generated roots and override layers; explicit unsupported/unknown outcomes rather than `.srm` invention. Atari 5200 effective runtime unknown. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native runtime or transfer; no automatic state conversion from newer Stella. |
| Native missing features have authoritative proof, not invented N/A | open | Current docs' battery limitation is revision-scoped. Unknown Atari 5200 support cannot be closed as N/A. |

[Shared evidence](../core-save-evidence.md) supplies recovery and fixture
boundaries; live Windows acceptance remains open for both rows.
