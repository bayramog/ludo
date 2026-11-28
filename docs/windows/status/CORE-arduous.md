# CORE-arduous / #27

**Partial: unknown native acceptance; automated refusal implemented.**
Variant: `arduboy`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/arduous_libretro.info)
reports `0.1.0`, `savestate=false`; battery metadata absent.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/arduous.md)
also mark states unsupported. This is authoritative source evidence, not
verification of the installed Windows binary. EEPROM naming remains unknown.
[Shared evidence](../retroarch-core-evidence.md) explains the reused capability
and explicit unsupported-result contracts.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Pin Windows versions and RomM mapping | open | Installed binary/runtime and Arduboy RomM identity unverified. |
| Battery/states/thumbnails | automated-only | Variant fixture explicitly refuses state/PNG operations from `savestate=false` and unknown battery; no fake state files. |
| Roots, overrides, identity and containers | automated-only | Shared resolver exists, but no supported artifact selected; shared/subsystem rejection tested. Native EEPROM/config open. |
| Windows/Linux transfer evidence | open | No native data transfer or compatible runtime/core pair. |
| Missing native-feature proof | open | Docs and metadata agree on no states; confirm the exact installed core before closing native N/A. No battery proof. |
