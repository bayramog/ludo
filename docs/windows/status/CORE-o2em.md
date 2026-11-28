# CORE-o2em / #107

Status: **implemented-automated, partial**. Variant: `odyssey2`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[O2EM docs](https://docs.libretro.com/library/o2em/) document library `O2EM`,
no frontend Saves feature and `<content>.state#` frontend states.
Battery discovery returns explicit unsupported rather than inventing `.srm`.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; installed hashes and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Quick/slot42/auto/PNG paths and synthetic restoration; battery refusal tested. Native state loading open. |
| Effective roots, overrides, region/member and containers | automated-only | Variant override and exact member tested; generated RetroBat roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No live runtime/core pair. |
| Native missing feature requires proof | open | Docs' no-Saves feature is evidence, but installed-version native N/A remains unverified. |
