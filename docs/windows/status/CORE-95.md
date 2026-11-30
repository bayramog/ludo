# CORE-95 / #95: mednafen_wswan

**Partial; implemented-automated, not Windows support.** Variants: `wswan`,
`wswanc`. [Research, source pins and recovery](../core-b3-evidence.md).
Beetle Cygne/WonderSwan docs establish `.srm` and frontend states. Both
monochrome/color variants are covered without merging their content identity.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Installed binaries and server-local variant mappings unavailable. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Both variants: `.srm` byte transport and state/PNG fixtures. |
| Effective roots, overrides, region/member identity and containers | automated-only | Per-variant layered roots, explicit member and shared refusal; actual 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native save/state loads or evidenced cross-OS version pair. |
| Authoritative native absence before N/A | open | No native absence claimed. |
