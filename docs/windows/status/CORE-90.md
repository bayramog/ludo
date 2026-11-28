# CORE-90 / #90: mednafen_psx_hw

**Partial; implemented-automated, not Windows support.** Variant: `psx`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Beetle PSX HW docs place cards under frontend saves. Pinned RetroBat disables
shared cards and selects libretro card-0 handling, but that is not codec/merge
evidence. Card restores stay refused by this seam; existing game-aware adapter
requires separately evidenced native format/identity.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Actual renderer/core/runtime hashes and disc/region mapping absent. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | State/PNG fixture paths; card restore explicitly refused, not raw `.srm` fallback. |
| Effective roots, overrides, region/member identity and containers | automated-only | Layered/member contract and failed paired-write fixture preserves unrelated card. Card naming/merge and 8.3.1 generator remain open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native card/state round trips or renderer/version compatibility evidence. |
| Authoritative native absence before N/A | open | Cards are documented; unsupported generic adapter is not native N/A. |
