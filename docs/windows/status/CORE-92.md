# CORE-92 / #92: mednafen_snes

**Partial; implemented-automated, not Windows support.** Variant: `snes`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Beetle bsnes docs establish `.srm` and `.rtc`; source reports actual library
name `Mednafen bSNES`, unlike `.info` display/corename `Beetle bsnes`.
Runtime library identity must be supplied, not guessed from metadata.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Source revision pinned; actual installed hash/version and RomM mapping absent. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Independent SRAM/RTC suffix transport and state/PNG slot fixtures. |
| Effective roots, overrides, region/member identity and containers | automated-only | Correct runtime-name fixture, existing layers/member/session and shared refusal; actual 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native SRAM/RTC/state load or compatible version pair. |
| Authoritative native absence before N/A | open | No native capability closed as absent. |
