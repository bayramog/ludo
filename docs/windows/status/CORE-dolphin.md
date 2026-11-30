# CORE-dolphin / #41

**Partial: implemented-automated for `gamecube`/`wii`; `triforce` unknown.**
Brief variants: `gamecube`, `triforce`, `wii`. The pinned RetroBat 8.3.1
manifest lists libretro `dolphin` only for `gamecube` and `wii`. `triforce`
must be reconciled, not silently added or equated with standalone Dolphin.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/dolphin_libretro.info)
reports `Git`, states/saves true.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/dolphin.md)
describe `<effective saves>/dolphin-emu/User` and shared GC/Wii user data,
region-specific GC BIOS/configuration and game settings. Actual selected
library sorting may change the effective root; it is not appended twice.
Raw cards, NAND and entire `User` are refused. Existing GCI/game-aware
adapters need exact region/game/card-slot identity before binding here.
See [shared source/config/fixture evidence](../retroarch-core-evidence.md).

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mappings | open | DLL/runtime and GC/Wii RomM identities unknown; `triforce` contradicts the frozen libretro manifest. |
| Battery/states/thumbnails | automated-only | GC/Wii quick/zero/42/auto/PNG fixtures; all `triforce` operations explicitly refused; shared-card/NAND saves unknown/refused. |
| Roots, overrides, region/member, containers | automated-only | Effective config/library-name roots and exact member; shared card/User/subsystem refusal for all brief variants. Region/card/GCI/Wii title mapping open. |
| Windows/Linux transfer evidence | open | No live load or tested core/version/options/OS pair. |
| Native missing-feature proof | open | Shared-save adapter gaps and absent `triforce` inventory are not proof of native N/A. |
