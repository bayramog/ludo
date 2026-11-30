# CORE-93 / #93: mednafen_supergrafx

**Partial; implemented-automated, not Windows support.** Variant: `supergrafx`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Beetle SuperGrafx docs establish `.srm` and frontend states, and explicitly
warn that Force SuperGrafx modes have incompatible states. Resolving a path
does not authorize a mode conversion; native option identity remains open.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Actual binary hashes/options and server mapping unavailable. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | `.srm` transport and state/PNG fixtures, not mode-compatible state loads. |
| Effective roots, overrides, region/member identity and containers | automated-only | Shared layers/member/session and container refusal; mode compatibility and effective 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | Source mode incompatibility documented; no actual rejected native version/mode or transfer. |
| Authoritative native absence before N/A | open | Incompatible modes are not native feature absence. |
