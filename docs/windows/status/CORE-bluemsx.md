# CORE-bluemsx / #32

**Partial: implemented-automated; live Windows acceptance open.**
Variants: `colecovision`, `msx1`, `msx2`, `msx2+`, `msxturbor`, `spectravideo`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/bluemsx_libretro.info)
reports `SVN`, states true, libretro saves false.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/bluemsx.md)
identify library `blueMSX` and shared system `bluemsx.ini`/`bluemsx_history.ini`.
Machine/Databases and shared configuration are not per-game saves.
Disk/cartridge/RTC layout remains unknown; see [shared evidence](../retroarch-core-evidence.md).

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Pin Windows versions and RomM mappings | open | `SVN` is not a DLL pin; all six runtime/RomM platform/member mappings open. |
| Battery/states/thumbnails | automated-only | All six variants test quick/zero/42/auto/PNG; battery/RTC/disk layout explicitly unknown/refused. |
| Roots, overrides, identity and containers | automated-only | Generated config/member resolution and shared-root/subsystem refusal for each variant; native machine/media configuration open. |
| Windows/Linux transfers | open | No native progress or compatible machine/options/version/OS evidence. |
| Native missing-feature proof | open | `libretro_saves=false` does not prove no cartridge SRAM or disk writeback. |
