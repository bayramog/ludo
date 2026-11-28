# CORE-85 / #85: mednafen_lynx

**Partial; implemented-automated, not Windows support.** Variant: `lynx`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Beetle Lynx docs establish state suffixes, not a battery save filename.
The resolver therefore admits frontend state paths only, not assumed SRAM.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Installed core/runtime hashes and server mapping absent. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Slots 0/1/42/auto and PNG fixtures; battery layout unknown/refused. |
| Effective roots, overrides, region/member identity and containers | automated-only | Variant layered-root and exact-member contract; unknown saves refused, actual 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native data or playable state transfer. |
| Authoritative native absence before N/A | open | Unestablished battery naming is not proof of native absence. |
