# CORE-86 / #86: mednafen_ngp

**Partial; implemented-automated, not Windows support.** Variants: `ngp`, `ngpc`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Beetle NeoPop docs and `MDFN_MakeFName` source establish `<stem>.flash`
in the frontend save root. Monochrome/color retain separate manifest/member
identity; saves are never renamed to generic `.srm`.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Source revision is pinned, not actual Windows binary or RomM mapping. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Both variants: `.flash` versioned transport and frontend state/PNG fixtures. |
| Effective roots, overrides, region/member identity and containers | automated-only | Layered roots/session/member contract and shared refusal; actual 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native flash load or Windows/Linux binary pair. |
| Authoritative native absence before N/A | open | No native feature claimed absent. |
