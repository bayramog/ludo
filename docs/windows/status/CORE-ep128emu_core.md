# CORE-ep128emu_core / #44

**Partial: implemented-automated states; writable media/file-I/O saves unknown.**
Variant: `enterprise`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/ep128emu_core_libretro.info)
reports `v1.2.10`, states/saves true.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/ep128emu.md)
identify library `ep128emu`, BIOS in `<system>/ep128emu/rom` and shared
configuration in `<system>/ep128emu/config`. These are not per-game saves.
Enterprise disk/file-I/O storage and core-option/config-dependent writeback
remain unknown; no `.srm` or whole-config/media fallback.
See [shared source/config/fixture evidence](../retroarch-core-evidence.md).

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mapping | open | Installed DLL/runtime and authoritative Enterprise platform/member identity unknown. |
| Battery/states/thumbnails | automated-only | Quick/zero/42/auto/PNG fixture; writable media/file-I/O save layout explicitly unknown/refused. |
| Roots, overrides, member and containers | automated-only | Effective generated frontend directory/member resolver; shared disks/config/subsystem refusal. Native core configuration/writeback open. |
| Windows/Linux transfer evidence | open | No native progress/load or compatible core/config/version/OS pair. |
| Missing native-feature proof | open | Saves reported supported; unverified media layout is not N/A. |
