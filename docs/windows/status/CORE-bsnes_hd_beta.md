# CORE-bsnes_hd_beta / #35

**Partial: implemented-automated states; battery/RTC layout unknown.**
Variants: `sgb-msu1`, `snes`, `snes-msu1`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/bsnes_hd_beta_libretro.info)
reports `v112.v12`, states/saves true and subsystem support.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/bsnes_hd_beta.md)
were checked, but a specific exclusive save layout was not established.
Neither bsnes v115 filename/codec evidence nor state compatibility is inherited
by a differently versioned fork. See [shared evidence](../retroarch-core-evidence.md).

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Pin Windows versions and RomM mappings | open | Installed core/runtime and all three RomM platform/member identities unknown. |
| Battery/states/thumbnails | automated-only | Each variant tests quick/zero/42/auto/PNG naming for exclusive single-content sessions; battery/RTC explicitly unknown/refused. |
| Roots, overrides, identity and containers | automated-only | Generated config/member resolver and shared/SGB subsystem refusal; native SGB/MSU member/codec/option evidence open. |
| Windows/Linux transfers | open | No native load or compatible version/options/OS pair, including no equivalence with bsnes. |
| Missing native-feature proof | open | Native saves reported supported; unverified layout is not N/A. |
