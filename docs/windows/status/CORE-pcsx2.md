# CORE-pcsx2 / #110

Status: **implemented-automated, partial**. Variant: `ps2`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[PCSX2 libretro docs](https://docs.libretro.com/library/pcsx2/) redirect to
[LRPS2](https://docs.libretro.com/library/lrps2/), which documents library
`pcsx2`, states and legacy cards under `<system>/pcsx2/memcards`.
The manifest alias does not pin the shipped binary or prove its current
library name. Memory-card discovery is refused; an existing F3 game-aware
card adapter requires exact game/member and native format evidence, not raw
replacement of shared cards.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; PCSX2/LRPS2 binary alias, hashes and live RomM mapping unverified. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Historical documented `pcsx2` quick/slot42/auto/PNG naming fixtures only; card and installed-version state support open. |
| Effective roots, overrides, region/member and containers | automated-only | Candidate override/refusal tested; actual library name, memory-card mode/location and generated roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No core pair or native transfer; no compatibility inferred from PCSX2 branding. |
| Native missing feature requires proof | open | Cards are adapter-unsupported here, not native N/A. |
