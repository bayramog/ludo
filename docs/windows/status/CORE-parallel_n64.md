# CORE-parallel_n64 / #109

Status: **implemented-automated, partial**. Variants: `n64`, `n64dd`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[ParaLLEl N64 docs](https://docs.libretro.com/library/parallel_n64/) document
library `ParaLLEl N64` and states. Second-pass
[pinned wrapper](https://github.com/libretro/parallel-n64/blob/19a2d58ad4b5c806c5374673cb111eeeccaf21fb/libretro/libretro.c)
exports `saved_memory` as `RETRO_MEMORY_SAVE_RAM`; without DD, its size excludes
the disk member. [Layout](https://github.com/libretro/parallel-n64/blob/19a2d58ad4b5c806c5374673cb111eeeccaf21fb/libretro/libretro_memory.h)
contains EEPROM, four mempaks, SRAM and flash RAM, plus the optional DD buffer.
RetroArch [v1.22.2 runloop](https://github.com/libretro/RetroArch/blob/v1.22.2/runloop.c)
names frontend save RAM `<content stem>.srm`. N64 now resolves that per-content
file, without extracting/converting its embedded mempaks or claiming compatibility
with other N64 cores. N64DD disk writes and Transfer Pak ROM/RAM sidecars remain
outside this adapter; no shared-card/disk replacement fallback is introduced.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Both manifest variants checked; installed hashes and live RomM mappings absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | N64 `.srm` and both variants' quick/slot42/auto/PNG fixtures; native state/save loading and DD persistence open. |
| Effective roots, overrides, region/member and containers | automated-only | Both override folders/refusals tested; generated roots, disk/Transfer Pak storage open. |
| Windows/Linux transfer or explicit incompatibility | open | No native transfer or compatible version pair. |
| Native missing feature requires proof | open | Source establishes frontend battery memory; DD/Transfer Pak refusal is not native N/A. |
