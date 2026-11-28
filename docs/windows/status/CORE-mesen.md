# CORE-mesen / #98

Status: **implemented-automated, partial**. Variants: `fds`, `nes`.
Dependencies: #5, #13; reuse #9/#12/#16/#145 as described in
[shared evidence](core-b4-evidence.md), including verification and recovery boundaries.

[Mesen libretro docs](https://docs.libretro.com/library/mesen/) document library
`Mesen`, cartridge `<content>.srm` and frontend states.
Second-pass [FDS source](https://github.com/libretro/Mesen/blob/db07fcfce64cb09e95b4c61bff39d94c457eeddb/Core/FDS.cpp)
loads and saves an IPS difference, not the original disk.
[BatteryManager](https://github.com/libretro/Mesen/blob/db07fcfce64cb09e95b4c61bff39d94c457eeddb/Core/BatteryManager.cpp)
appends `.ips` to the save-directory/content stem;
[Console](https://github.com/libretro/Mesen/blob/db07fcfce64cb09e95b4c61bff39d94c457eeddb/Core/Console.cpp)
initializes that stem from the ROM filename, and the
[libretro wrapper](https://github.com/libretro/Mesen/blob/db07fcfce64cb09e95b4c61bff39d94c457eeddb/Libretro/libretro.cpp)
supplies the frontend save directory. FDS `.ips` candidates now have fixture
round trips; original disks are not replaced. Source pins are not installed binaries.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest variants are fixture-checked; no binary/hash or live RomM platform/file mapping. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | NES `.srm`, FDS `.ips`; both variants' state/PNG candidates and synthetic round trips. Native patch loading remains open. |
| Effective roots, overrides, region/member and containers | automated-only | Exact member and game overrides tested for both variants; actual RetroBat-generated roots and disk compatibility open. |
| Windows/Linux transfer or explicit incompatibility | open | Neither runtime executed; no compatible version pair. |
| Native missing feature requires proof | open | Source establishes FDS persistence, not installed-version acceptance or migration. |
