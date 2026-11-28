# CORE-theodore / #132

**Implemented-automated for state paths; native media writes explicitly refused.** Variant: `thomson`.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/theodore.md)
and [core metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/theodore_libretro.info)
establish library `theodore` and state support. The second pass inspected
[`libretro.c` at `4d469ce`](https://github.com/Zlika/theodore/blob/4d469ce0f71ee046ceb78cdbf8e9f18364aaa918/src/libretro.c):
its memory API exposes only system RAM, not frontend battery RAM.
[`devices.c`](https://github.com/Zlika/theodore/blob/4d469ce0f71ee046ceb78cdbf8e9f18364aaa918/src/devices.c)
opens the selected `.fd`, `.sap` and `.k7` media for writes in place when
protection is disabled, and appends printer output to the fixed launch-CWD
`thomson-printer.txt`. These are not `.srm` files or save-directory copies.
`theodore.cfg` is system configuration. Media/printer containers are refused
without format-aware ownership; fixtures preserve both loaded media and output.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Manifest pinned; actual binaries and Thomson model/region RomM identity unknown. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | State quick/42/auto fixtures and paired PNG recovery; source-backed frontend battery refusal. Actual core loads and bundled-revision persistence remain open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Generated roots/override layers/exact member tested. In-place media, CWD printer and `.srm` requests refuse without writes; system config excluded. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No executable runtime pair or native progress evidence; version/OS gate remains conservative. |
| Native missing features have authoritative proof, not invented N/A | open | Source establishes no frontend battery RAM at its revision, but native disk/tape/printer writes exist. Unknown bundled revision and unsupported media synchronization are not N/A. |

[Shared evidence](../core-save-evidence.md) supplies fixture and
backup/rollback boundaries. Production installation-runtime integration remains open.
