# CORE-87 / #87: mednafen_pce

**Partial; implemented-automated, not Windows support.** Variants:
`pcengine`, `pcenginecd`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Pinned Beetle PCE source exports `RETRO_MEMORY_SAVE_RAM`, yielding frontend
`<loaded-stem>.srm`. CD/playlist names depend on the actually loaded member,
not an inferred disc or outer archive stem.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Actual binaries, disc/region mapping and server metadata absent. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Both variants have `.srm` transport and state/PNG slot fixtures. |
| Effective roots, overrides, region/member identity and containers | automated-only | Exact loaded member, override/session layers, shared refusal; native CD/options and 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native cartridge/CD load or compatible version pair; no PCE Fast interoperability claim. |
| Authoritative native absence before N/A | open | No native feature absence claimed. |
