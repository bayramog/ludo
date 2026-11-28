# CORE-same_cdi / #122

Status: **unknown, safely refused**. Variant: `cdi`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[SAME_CDI docs](https://docs.libretro.com/library/same_cdi/) describe a
MAME-derived core, Saves present and States absent, but do not establish
per-game save naming/ownership (the directory section says no directory is
created). CD-i machine NVRAM/container layout remains unknown; no generic
MAME or `.srm` guess is made. State and battery candidates are refused.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest fixture checked; installed version/hash and authoritative RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Every candidate explicitly refused in the CDI fixture; native save format remains open. |
| Effective roots, overrides, region/member and containers | automated-only | No guessed shared NVRAM/directory fallback; exact native save roots/ownership open. |
| Windows/Linux transfer or explicit incompatibility | open | No native version pair or format-aware transfer. |
| Native missing feature requires proof | open | Docs report absent states; installed-version proof required before native N/A closure. |
