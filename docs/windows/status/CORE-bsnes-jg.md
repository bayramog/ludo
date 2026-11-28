# CORE-bsnes-jg / #34

**Partial: implemented-automated states; battery format remains unknown.**
Variant: `snes`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/bsnes-jg_libretro.info)
reports `2.0.0`, states/saves true and subsystem support.
Its description identifies a rewritten bsnes v115 fork. This does not
establish byte/RTC/state compatibility or justify inheriting another core's
save codec/filename table. No inferred `.srm` fallback was added.
See [shared source/config/fixture evidence](../retroarch-core-evidence.md).

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mapping | open | Installed DLL/runtime and authoritative SNES RomM member identity unknown. |
| Battery/states/thumbnails | automated-only | Quick/zero/42/auto/PNG fixture; battery/RTC format explicitly unknown/refused. |
| Roots, overrides, member and containers | automated-only | Generated config and exact member; shared/subsystem storage refused. Native library/config/codec verification open. |
| Windows/Linux transfer evidence | open | No native load or compatible version/OS pair; no cross-core equivalence inferred. |
| Missing native-feature proof | open | Save support reported true; unknown format is not native N/A. |
