# CORE-azahar / #29

**Partial: implemented-automated states; shared 3DS saves unknown/refused.**
Variant: `3ds`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/azahar_libretro.info)
reports `Git`, states and saves true.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/azahar.md)
place user data in `<effective saves>/Azahar/{sysdata,nand,sdmc}` for
`citra_use_libretro_save_path=LibRetro Default`; absent save root falls back to
system directory, while `Azahar Default` uses the standalone user directory.
These are shared roots, never a generic `.srm` or whole-user-directory transfer.
Existing 3DS format helpers require title/account/region evidence before
binding here. [Shared evidence](../retroarch-core-evidence.md) details the gate.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Pin Windows versions and RomM mapping | open | `Git` is not a DLL pin; installed runtime/core and 3DS RomM identity unknown. |
| Battery/states/thumbnails | automated-only | Quick/zero/42/auto/PNG fixture; shared NAND/SDMC saves explicitly refused pending title/account codec binding. |
| Roots, overrides, identity and containers | automated-only | State generated-config/member resolver and shared-root refusal; save-location option/standalone fallback and native title identity open. |
| Windows/Linux transfer evidence | open | No native save reload or compatible version/options/OS pair. |
| Missing native-feature proof | open | Native saves exist; unsupported adapter is not native N/A. |
