# CORE-px68k / #119

Status: **unknown, safely refused**. Variant: `x68000`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[PX68k docs](https://docs.libretro.com/library/px68k/) report no frontend
Saves/States and document `<system>/keropi/config` and `keropi/sram.dat`.
That SRAM is machine-level storage, not a ROM-stem save. The resolver refuses
both battery and states; it does not copy global SRAM or mutable disks.
Current installed-version state support must be independently verified.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest fixture checked; installed version/hash and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | All artifact classes explicitly refused; no native round trip claimed. |
| Effective roots, overrides, region/member and containers | automated-only | Global SRAM/disk fallback prohibited; refusal fixture covers the variant. Native actual roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No native version pair or format-aware disk transfer. |
| Native missing feature requires proof | open | Docs' feature table alone does not close the installed-version issue as N/A. |
