# CORE-potator / #115

Status: **implemented-automated, partial**. Variant: `supervision`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[Potator docs](https://docs.libretro.com/library/potator/) document library
`Potator` and states, but do not establish a battery-save directory/format.
Battery discovery is unknown and explicitly refused; absence from a partial
feature table is not authoritative proof of native non-support.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; installed hashes and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Quick/slot42/auto/PNG fixtures; battery format and native state load open. |
| Effective roots, overrides, region/member and containers | automated-only | Variant override/refusal tested; actual generated roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No native runtime/core pair. |
| Native missing feature requires proof | open | Battery uncertainty is not N/A. |
