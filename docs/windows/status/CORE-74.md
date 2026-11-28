# CORE-74 / #74: kronos

**Partial; implemented-automated, not Windows support.** Variants: `saturn`,
`segastv`. [Research, source pins and recovery](../core-b3-evidence.md).
Kronos docs give default save subtrees `kronos/saturn` and `kronos/stv`, but
RetroBat's pinned template enables `kronos_use_beetle_saves`. Exact effective
names/shared-card ownership are open; neither default is blindly selected.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Installed core/runtime hashes and server mappings absent. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Both variants have state/PNG fixtures; backup RAM/card saves refused pending format-aware ownership. |
| Effective roots, overrides, region/member identity and containers | automated-only | Shared layers and explicit member; share-with-Beetle option researched, exact save layout and 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | Docs warn states can be unstable; no playable state or transfer evidence. |
| Authoritative native absence before N/A | open | Documented saves are not N/A merely because their adapter is refused. |
