# CORE-ardens / #26

**Partial: implemented-automated; live Windows acceptance open.** Variant: `arduboy`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/ardens_libretro.info)
reports `Git`, `savestate=true`; save metadata absent.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/ardens.md)
are supplemented by
[pinned core source](https://github.com/tiberiusbrown/Ardens/blob/0af7b20e99fc98352c3f2eab8d76a50cbf6613d2/src/libretro_core/libretro_impl.cpp).
Native savedata uses the frontend save directory captured by `retro_init` and
`ardens_<16 lowercase hex digits of program_state.game_hash>.save`, not the
launched filename stem. It calls the emulator's savedata loader/writer.
The SAVE_RAM export separately copies EEPROM plus FX flash into a buffer;
this is not evidence that restoring a frontend `.srm` reloads the native
container. Runtime hash binding and EEPROM/FX ownership remain unproven.
The explicit source-specific refusal fixture seeds a native hash-named
container and verifies that it is untouched and no guessed `.srm` is created.
[Shared evidence](../retroarch-core-evidence.md) contains source/config pins,
existing adapter contracts and fixture/recovery limits.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mapping | open | `Git` is not a binary pin; native DLL/runtime and Arduboy RomM identity unknown. |
| Battery/states/thumbnails | automated-only | Quick/zero/42/auto/PNG contract; hash-named EEPROM/FX native container refused until runtime hash and ownership are bound. |
| Roots, overrides, identity and containers | automated-only | Effective generated state config and exact member; native savedata root/naming source settled, but hash/container mapping remains open. |
| Windows/Linux transfer evidence | open | No emulator-produced data, native load or evidenced OS/version pair. |
| Missing native-feature proof | open | Missing save metadata cannot establish no EEPROM/native save feature. |
