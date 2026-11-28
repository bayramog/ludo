# CORE-88 / #88: mednafen_pce_fast

**Partial; implemented-automated, not Windows support.** Variants:
`pcengine`, `pcenginecd`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Beetle PCE Fast docs specify `.srm` and frontend states. The core is not
treated as state-compatible with non-fast Beetle PCE.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Installed binaries and real cartridge/CD mappings absent. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Both variants have `.srm` byte transport and state/PNG fixtures. |
| Effective roots, overrides, region/member identity and containers | automated-only | Existing layers/session/member selection; shared storage refused. Native CD/options and 8.3.1 generated roots open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native load/transfer or binary pair; generic version/core mismatch fixtures are not native compatibility. |
| Authoritative native absence before N/A | open | No native absence claimed. |
