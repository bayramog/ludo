# CORE-DoubleCherryGB / #21

**Partial: implemented-automated; live Windows acceptance open.**
Variants: `gb`, `gb2players`, `gbc`, `gbc2players`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/DoubleCherryGB_libretro.info)
reports `v0.17.0`, `savestate=true`, `libretro_saves=true`.
The linked-player save layout was not established: no invented player suffix,
concatenated SRAM ownership, RTC format or `.srm` fallback.
`gb2players`/`gbc2players` are now refused for all artifacts even when a caller
claims `exclusive=True` and `subsystem=False`: one synthetic filename does not
prove the linked-player member set. Ordinary `gb`/`gbc` state names remain
automated-only, never linked-session reload evidence.
[Shared evidence](../retroarch-core-evidence.md) records source/config pins,
existing #9/#12/#16/#13/#145 contracts and fixture/recovery boundaries.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Pin Windows versions and RomM mappings | open | Metadata is not the installed DLL; all four RomM mappings/member identities unverified. |
| Battery and all state classes/thumbnails | automated-only | GB/GBC test quick/zero/42/auto/PNG contracts; both linked-player variants and every battery/RTC operation are explicitly refused. |
| Effective roots, overrides, region/member, containers | automated-only | Explicit generated roots and member identity; every variant refuses unresolved subsystem/shared storage. Native linked-player layout open. |
| Real Windows/compatible Linux transfers | open | No native link-session reload or tested runtime/core/OS pair. |
| Missing native-feature proof | open | Saves are reported supported; an unknown save format is not N/A. |
