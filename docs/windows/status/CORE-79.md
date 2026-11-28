# CORE-79 / #79: mame2003_midway

**Partial; implemented-automated refusals, not Windows support.** Variant: `mame`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Pinned Midway metadata declares basic serialization, but does not establish
NVRAM names/ownership or driver-specific state behavior. No MAME2003 or
MAME2003-plus save layout is silently reused.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Installed Midway-specific core hash/version and server mapping unavailable. |
| Battery, quick/numbered/auto states and thumbnails | open | NVRAM and driver serialization unknown; explicit save/state refusal. |
| Effective roots, overrides, region/member identity and containers | automated-only | Pinned variant root-layer/refusal fixture; native ownership and actual 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native binary pair or transfer. |
| Authoritative native absence before N/A | open | Basic serialization declaration is neither per-driver proof nor native absence evidence. |
