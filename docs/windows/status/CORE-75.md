# CORE-75 / #75: m2000

**Partial; implemented-automated, not Windows support.** Variant: `p2000t`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
M2000 docs specify save-root `Default.cas` when launched without content.
A writable cassette can contain multiple programs; it is not a ROM-specific
SRAM file and must not be whole-file restored for one game.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Installed versions/hashes and actual RomM mapping absent. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | State/PNG fixture paths; cassette save codec/ownership remains open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Layered roots and container refusal; no-content cassette/native launch and effective 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native cassette/state round trips or Linux transfer. |
| Authoritative native absence before N/A | open | Cassette saving is documented; lack of adapter is not N/A. |
