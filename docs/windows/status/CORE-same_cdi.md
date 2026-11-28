# CORE-same_cdi / #122

Status: **implemented-automated, partial**. Variant: `cdi`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[SAME_CDI docs](https://docs.libretro.com/library/same_cdi/) describe a
MAME-derived core, Saves present and States absent, but do not establish
per-game save naming/ownership (the directory section says no directory is
created). Second-pass [pinned libretro source](https://github.com/libretro/same_cdi/blob/5c1e80d85b26d0ef91ab279a290a5dd07a2dc0ef/src/osd/libretro/libretro-internal/libretro.cpp)
contradicts its stale state table: nonzero initialized serialization size and
save/load buffers are implemented. The [Mono-I driver](https://github.com/libretro/same_cdi/blob/5c1e80d85b26d0ef91ab279a290a5dd07a2dc0ef/src/mame/drivers/cdi.cpp)
has `MACHINE_SUPPORTS_SAVE`; other listed machines are not-working, so this
is not a promise of state support for every machine/configuration. Frontend
state/PNG candidates now have fixtures, without native loading claims.
[NVRAM path construction](https://github.com/libretro/same_cdi/blob/5c1e80d85b26d0ef91ab279a290a5dd07a2dc0ef/src/osd/libretro/libretro-internal/retro_init.cpp)
passes `<frontend saves>/same_cdi/nvram/<content stem>` when
`same_cdi_nvram_saves = enabled`, otherwise a shared `same_cdi/nvram` root.
MAME then adds machine/device names (the driver uses `mk48t08` timekeeper
NVRAM). This directory is not a ROM-stem `.srm`; battery remains refused
pending exact machine/device mapping and exclusive, format-aware ownership.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest fixture checked; installed version/hash and authoritative RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Quick/slot42/auto/PNG fixture round trips; battery refused; native save/state loading open. |
| Effective roots, overrides, region/member and containers | automated-only | Source-named override tested; no shared NVRAM fallback; exact machine/device ownership and generated roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No native version pair or format-aware transfer. |
| Native missing feature requires proof | open | Current Mono-I source implements states; stale docs cannot justify native N/A. |
