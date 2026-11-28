# CORE-theodore / #132

**Implemented-automated for state paths; battery layout unknown.** Variant: `thomson`.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/theodore.md)
and [core metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/theodore_libretro.info)
establish library `theodore` and state support. Docs' Saves flag supplies no
battery filename; `theodore.cfg` belongs to the system directory, not game
saves. Writable floppy/tape images (`.fd`, `.sap`, `.k7`) may contain multiple
programs and are not whole-file synchronized without a format-aware adapter.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Manifest pinned; actual binaries and Thomson model/region RomM identity unknown. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | State quick/42/auto fixtures and paired PNG recovery; actual core loads and battery path unknown. |
| Effective roots, overrides, region/member identity and containers | automated-only | Generated roots/override layers/exact member tested. Container and unknown `.srm` requests explicitly refused without writes; system config excluded. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No executable runtime pair or native progress evidence; version/OS gate remains conservative. |
| Native missing features have authoritative proof, not invented N/A | open | Documentation does not establish battery absence; unknown naming is not N/A. |

[Shared evidence](../core-save-evidence.md) supplies fixture and
backup/rollback boundaries. Production installation-runtime integration remains open.
