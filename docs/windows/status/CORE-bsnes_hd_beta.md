# CORE-bsnes_hd_beta / #35

**Partial: implemented-automated states and single-content SNES SRAM.**
Variants: `sgb-msu1`, `snes`, `snes-msu1`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/bsnes_hd_beta_libretro.info)
reports `v112.v12`, states/saves true and subsystem support.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/bsnes_hd_beta.md)
are supplemented by this fork's own
[pinned storage source](https://github.com/libretro/bsnes-hd/blob/87173e8ec8625ee041aa93ce98130029ef6eac43/bsnes/target-libretro/program.cpp#L336-L422).
`openRomSuperFamicom("save.ram")` uses the effective frontend save directory and
the launched basename without its final extension plus `.srm`. The table admits
that file for exclusive `snes`/`snes-msu1` content only. RTC naming occurs in
`openRomGameBoy`, not the SNES handler, so SNES `.rtc` remains refused.
The [entry points](https://github.com/libretro/bsnes-hd/blob/87173e8ec8625ee041aa93ce98130029ef6eac43/bsnes/target-libretro/libretro.cpp#L925-L1015)
set `base_name` for ordinary loads, but not for the SGB subsystem path;
all `sgb-msu1` artifacts therefore remain refused as unresolved member sets.
No bsnes v115 codec or cross-fork state compatibility is inherited.
See [shared evidence](../retroarch-core-evidence.md).

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Pin Windows versions and RomM mappings | open | Installed core/runtime and all three RomM platform/member identities unknown. |
| Battery/states/thumbnails | automated-only | SNES variants test quick/zero/42/auto/PNG and `.srm` envelopes/backups; SGB member sets and SNES RTC are refused. |
| Roots, overrides, identity and containers | automated-only | Generated config/member resolver and shared/SGB subsystem refusal; native SGB/MSU member/codec/option evidence open. |
| Windows/Linux transfers | open | No native load or compatible version/options/OS pair, including no equivalence with bsnes. |
| Missing native-feature proof | open | Source proves single-content SNES SRAM naming, not installed Windows loading or SGB ownership; unresolved cases are not N/A. |
