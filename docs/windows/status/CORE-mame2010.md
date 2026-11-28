# CORE-mame2010 / #81: mame2010

**Partial; implemented-automated refusals, not Windows support.** Variants:
`mame`, `segastv`. [Research, source pins and recovery](../core-b3-evidence.md).
Docs specify `SAVEDIR/mame2010/{nvram,memcard,image,cfg,...}`. Pinned
metadata explicitly declares `savestate=false`; resolver refuses states.
This source declaration is not proof about an unobserved installed binary.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Actual core/runtime hashes and per-driver mappings unavailable. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Both variants refuse unsupported-source states and unknown/shared NVRAM paths. Native driver save behavior remains open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Both variant config/refusal fixtures; bulk memcard/image trees refused. Exact 8.3.1 generated roots open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No live core or transfer; source serialization refusal only. |
| Authoritative native absence before N/A | open | Exact installed version must corroborate `savestate=false` before closing native states as N/A. |
