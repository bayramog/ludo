# CORE-atari800 / #28

**Partial: implemented-automated; live Windows acceptance open.**
Variants: `atari5200`, `atari800`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/atari800_libretro.info)
reports `7.0.0`, `savestate=true`, `libretro_saves=false`.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/atari800.md)
describe `.atari800.cfg` under the legacy configuration option and model
selection via core options. It is configuration, not a per-game battery save.
Writable media and model-dependent compatibility remain open.
See [shared source/config/fixture evidence](../retroarch-core-evidence.md).

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mappings | open | Installed core/runtime and both authoritative platform/file mappings unknown. |
| Battery/states/thumbnails | automated-only | Both variants cover quick/zero/42/auto/PNG; unsupported generic battery explicitly refused. |
| Roots, overrides, identity and containers | automated-only | Effective config/member and shared disk refusal for both variants; legacy `.atari800.cfg`, media writes/model options require native capture. |
| Windows/Linux transfer evidence | open | No live load or compatible core/model/version/OS pair. |
| Native missing-feature proof | open | `libretro_saves=false` is not proof that disk/tape changes cannot persist. |
