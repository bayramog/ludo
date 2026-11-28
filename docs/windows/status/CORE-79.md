# CORE-79 / #79: mame2003_midway

**Partial; implemented-automated, not Windows support.** Variant: `mame`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Midway's own source at `fb5fb047d0efd9fdc9d56e50fa377f5e47569d35`
implements frontend serialization and uses `SAVEDIR/mame2003/nvram/<driver>.nv`,
not a guessed `mame2003_midway` directory. This intentionally shares the
`mame2003` namespace, so NVRAM/cards/diff trees remain refused. Frontend
state paths now resolve; each driver's playable behavior remains open.
[Source details](../core-b3-evidence.md#second-pass-source-findings).

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Installed Midway-specific core hash/version and server mapping unavailable. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Source-backed frontend state/PNG slots 0/1/42/auto; native driver NVRAM and shared MAME2003 storage refused. |
| Effective roots, overrides, region/member identity and containers | automated-only | Pinned variant root-layer/refusal fixture; native ownership and actual 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native binary pair or transfer. |
| Authoritative native absence before N/A | open | Basic serialization declaration is neither per-driver proof nor native absence evidence. |
