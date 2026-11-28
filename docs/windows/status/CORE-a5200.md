# CORE-a5200 / #22

**Partial: implemented-automated; live Windows acceptance open.**
Variant: `atari5200`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/a5200_libretro.info)
reports `2.0.2`, `savestate=true`; `libretro_saves` is absent, not false.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/a5200.md)
were checked; no authoritative battery file layout was established.
See [shared evidence](../retroarch-core-evidence.md) for reused adapter contracts,
effective-directory source pins, fixtures and recovery limits.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mapping | open | Source version only; installed binary and `atari5200` RomM identity unknown. |
| Battery/states/thumbnails | automated-only | Quick/zero/42/auto/PNG fixture; unknown battery explicitly refused. |
| Roots, overrides, region/member, containers | automated-only | Generated configs, exact member and shared-storage refusal; native 8.3.1 config open. |
| Windows/Linux transfers | open | No real native load/transfer/version evidence. |
| Missing native features | open | Absent metadata cannot be treated as native lack of saves. |
