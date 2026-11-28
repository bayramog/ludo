# CORE-desmume / #38

**Partial: implemented-automated; live Windows acceptance open.** Variant: `nds`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/desmume_libretro.info)
reports `SVN`, states/saves true.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/desmume.md)
document `<effective saves>/<content stem>.dsv`, shared `firmware.dfc`,
library `DeSmuME`, and frontend states.
[Source](https://github.com/libretro/desmume/blob/95b4d798731caa809125b6c3c11d17cc332ff6ef/desmume/src/path.cpp)
requests the frontend save directory with system-directory fallback;
[libretro memory API](https://github.com/libretro/desmume/blob/95b4d798731caa809125b6c3c11d17cc332ff6ef/desmume/src/frontend/libretro/libretro.cpp)
exposes system RAM, not cartridge SRAM. No `.srm` fallback or whole-firmware
sync is admitted. See [shared evidence](../retroarch-core-evidence.md).

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mapping | open | `SVN` is not the installed DLL; runtime/core/RomM file identity unverified. |
| Battery/states/thumbnails | automated-only | `.dsv` filename/envelope backup round trip and quick/zero/42/auto/PNG fixture; native DSV load and firmware behavior open. |
| Roots, overrides, member and containers | automated-only | Effective generated directory/member resolution; no absent-root/system fallback guessing; shared `firmware.dfc`/subsystem saves refused. |
| Windows/Linux transfers | open | No native DSV/state load or evidenced compatible version/OS pair. |
| Missing native-feature proof | open | Cartridge saves are supported; firmware exclusion is an ownership refusal, not native N/A. |
