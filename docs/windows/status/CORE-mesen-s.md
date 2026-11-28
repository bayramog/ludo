# CORE-mesen-s / #99

Status: **implemented-automated, partial**. Variants: `gb`, `satellaview`,
`sgb`, `snes`, `snes-msu1`. Dependencies: #5, #13.
See [shared evidence](core-b4-evidence.md) for reused contracts, verification and recovery.

[Mesen-S libretro docs](https://docs.libretro.com/library/mesen-s/) document
library `Mesen-S`, `<content>.srm` cartridge saves and frontend states.
These filename rules do not establish Satellaview clock/flash persistence,
SGB subsystem member identity or MSU1 multi-file ownership.
Second-pass [pinned wrapper](https://github.com/libretro/Mesen-S/blob/9e4fdeb9b336470bc96beb8765b2e79c86a2da1e/Libretro/libretro.cpp)
confirms GB/SGB cartridge RAM and SNES save RAM use frontend save memory.
[BaseCartridge](https://github.com/libretro/Mesen-S/blob/9e4fdeb9b336470bc96beb8765b2e79c86a2da1e/Core/BaseCartridge.cpp)
constructs Satellaview memory packs with `persistFlash = false`, including
direct `.bs` loading; its BIOS setup changes the native battery base to
`BsxBios`. [BsxMemoryPack](https://github.com/libretro/Mesen-S/blob/9e4fdeb9b336470bc96beb8765b2e79c86a2da1e/Core/BsxMemoryPack.cpp)
only writes `.bs` when persistence is enabled. Therefore no per-title `.bs`
flash save or shared `BsxBios` artifact is invented for this source revision.
Frontend `.srm` candidates remain separate from those native machine artifacts.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Five manifest variants checked; no installed binary/hash or live RomM mapping. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | All five variants exercise `.srm`, quick/slot42/auto/PNG candidates and opaque fixture round trips. Native subsystem behavior open. |
| Effective roots, overrides, region/member and containers | automated-only | Per-variant game overrides and exact region-bearing member tested; subsystem/flash/container ownership and generated RetroBat roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No emulator executed or version pair measured. |
| Native missing feature requires proof | open | No unverified persistence feature marked N/A. |
