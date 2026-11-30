# CORE-97 / #97: melondsds

**Partial; implemented-automated, not Windows support.** Variant: `nds`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
melonDS DS docs specify cartridge `.srm`, frontend states, SD images/indexes
and DSiWare `.public.sav`/`.private.sav`/`.banner.sav`. Only cartridge saves
are admitted. NAND, SD and DSiWare title/MAC ownership stay open and refused.
Docs explicitly prohibit migrating legacy melonDS states; no automatic rename.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Installed DS core/runtime hashes, title IDs and actual mappings unavailable. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Cartridge `.srm` byte transport and state/PNG slots; all special containers explicitly refused. |
| Effective roots, overrides, region/member identity and containers | automated-only | Existing layers/member/session fixtures and every SD/NAND/DSiWare refusal; native title/MAC and 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | Legacy state incompatibility documented, not live-tested; no Windows/Linux compatible binary pair. |
| Authoritative native absence before N/A | open | DSiWare saving exists; unimplemented format-aware adapter is not N/A. |
