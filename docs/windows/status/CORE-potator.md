# CORE-potator / #115

Status: **implemented-automated, partial**. Variant: `supervision`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[Potator docs](https://docs.libretro.com/library/potator/) document library
`Potator` and states. Second-pass
[pinned source](https://github.com/libretro/potator/blob/227c5f6f3ce74d32e9002ce24c1420288559a860/platform/libretro/libretro.c)
returns NULL/zero for all frontend memory queries, but implements state
serialization with `supervision_save_state_buf`. There is therefore no
frontend battery file for this source revision; the table explicitly refuses
that channel while retaining state candidates. Installed-version proof is
still needed; this is not issue closure as native N/A.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; installed hashes and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Quick/slot42/auto/PNG fixtures and source-backed frontend battery refusal; native state load open. |
| Effective roots, overrides, region/member and containers | automated-only | Variant override/refusal tested; actual generated roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No native runtime/core pair. |
| Native missing feature requires proof | open | Source proves absent frontend battery memory; installed-version N/A acceptance still open. |
