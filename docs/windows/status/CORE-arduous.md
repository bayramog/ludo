# CORE-arduous / #27

**Partial: implemented-automated source state and EEPROM naming.**
Variant: `arduboy`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/arduous_libretro.info)
reports `0.1.0`, `savestate=false`; battery metadata absent.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/arduous.md)
also mark states unsupported, but the
[pinned libretro entry points](https://github.com/libretro/arduous/blob/831b83e67ad46e8c86b8165649ff81bc6fc6c157/src/libretro/libretro.cpp)
delegate to implemented serialization and expose EEPROM as
`RETRO_MEMORY_SAVE_RAM`. The
[pinned implementation](https://github.com/libretro/arduous/blob/831b83e67ad46e8c86b8165649ff81bc6fc6c157/src/arduous/arduous.cpp)
defines EEPROM size as `0x400`; `getSaveSize`, `save` and `load` include the
EEPROM alongside CPU/display fields. Cycle timers and interrupt serialization
have TODOs: source existence is not evidence of complete/native reload fidelity.
[RetroArch v1.22.2](https://github.com/libretro/RetroArch/blob/v1.22.2/runloop.c)
names single-content SAVE_RAM `<stem>.srm` in the effective frontend save root.
The table records the conflicting raw metadata separately; it does not coerce
an absent flag or infer Ardens compatibility.
[Shared evidence](../retroarch-core-evidence.md) explains the reused capability
and explicit unsupported-result contracts.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Pin Windows versions and RomM mapping | open | Installed binary/runtime and Arduboy RomM identity unverified. |
| Battery/states/thumbnails | automated-only | Source-gated frontend state/PNG naming and synthetic 1024-byte EEPROM envelope/backup round trip; native fidelity remains open. |
| Roots, overrides, identity and containers | automated-only | Explicit effective frontend save/state roots, exact member, collision/symlink and shared/subsystem refusal fixtures. No guessed RetroBat root. |
| Windows/Linux transfer evidence | open | No native data transfer or compatible runtime/core pair. |
| Missing native-feature proof | open | Source implements state serialization and EEPROM SAVE_RAM despite stale docs/metadata; installed DLL and actual reload fidelity remain open. |
