# CORE-ardens / #26

**Partial: implemented-automated; live Windows acceptance open.** Variant: `arduboy`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/ardens_libretro.info)
reports `Git`, `savestate=true`; save metadata absent.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/ardens.md)
were checked; EEPROM/FX flash naming/ownership remains unknown.
State serialization does not prove EEPROM transfer or firmware/flash isolation.
[Shared evidence](../retroarch-core-evidence.md) contains source/config pins,
existing adapter contracts and fixture/recovery limits.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mapping | open | `Git` is not a binary pin; native DLL/runtime and Arduboy RomM identity unknown. |
| Battery/states/thumbnails | automated-only | Quick/zero/42/auto/PNG contract; battery/EEPROM/flash explicitly unknown/refused. |
| Roots, overrides, identity and containers | automated-only | Effective generated config and exact member; shared/subsystem refusal. Native EEPROM/FX paths open. |
| Windows/Linux transfer evidence | open | No emulator-produced data, native load or evidenced OS/version pair. |
| Missing native-feature proof | open | Missing save metadata cannot establish no EEPROM/native save feature. |
