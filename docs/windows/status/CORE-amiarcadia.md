# CORE-amiarcadia / #23

**Partial: implemented-automated; live Windows acceptance open.**
Variants: `arcadia`, `vc4000`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/amiarcadia_libretro.info)
reports `4.42`, `savestate=true`; save metadata is absent.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/amiarcadia.md)
identify library `AmiArcadia`; no battery format established.
Both variants reuse [shared evidence/contracts](../retroarch-core-evidence.md),
not standalone AmiArcadia behavior.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mappings | open | Installed DLL/runtime and both RomM platform/member mappings unknown. |
| Battery/states/thumbnails | automated-only | Both variants exercise quick/zero/42/auto/PNG; unknown battery explicitly refused. |
| Roots, overrides, identity and containers | automated-only | Explicit generated config/library-name resolution and shared-storage refusal for each variant; native config open. |
| Windows/Linux transfer evidence | open | No emulator-produced saves/states or compatible version/OS pair. |
| Native missing-feature proof | open | Missing save metadata does not establish native N/A. |
