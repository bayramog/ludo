# CORE-mgba / #100

Status: **implemented-automated, partial**. Variants: `gba`, `sgb`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[mGBA libretro docs](https://docs.libretro.com/library/mgba/) document library
`mGBA`, `<content>.srm`, frontend states and optional SGB BIOS.
Second-pass [pinned wrapper](https://github.com/mgba-emu/mgba/blob/c4fe856f2b33d116b8f54267359d4c81653759f6/src/platform/libretro/libretro.c)
exposes `RETRO_MEMORY_RTC` for Game Boy MBC3 RTC cartridges, with a
`GBMBCRTCSaveBuffer`; GBA returns no frontend RTC memory. RetroArch
[v1.22.2 save.c](https://github.com/libretro/RetroArch/blob/v1.22.2/save.c)
derives `.rtc` from the save-RAM filename. The SGB variant now includes an
optional `.rtc` candidate; its existence depends on the actual cartridge.
State serialization explicitly includes `SAVESTATE_RTC`. No standalone
GBA RTC file is invented; native clock behavior and installed versions remain open.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Both manifest variants checked, not installed hashes or live RomM mappings. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | Both variants' `.srm`, SGB optional `.rtc`, quick/slot42/auto/PNG candidates and synthetic byte restoration; native clock/load behavior open. |
| Effective roots, overrides, region/member and containers | automated-only | `mGBA` game overrides and exact member validation; actual generated roots and SGB behavior open. |
| Windows/Linux transfer or explicit incompatibility | open | No tested runtime/core pair. |
| Native missing feature requires proof | open | No unsupported native feature inferred from missing fixtures. |
