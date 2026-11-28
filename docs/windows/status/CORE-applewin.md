# CORE-applewin / #25

**Partial: implemented-automated; live Windows acceptance open.** Variant: `apple2`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/applewin_libretro.info)
reports `1.30.21.0`, states and libretro saves true.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/applewin.md)
identify library `AppleWin`, but no exclusive battery/disk layout was established.
The manifest has standalone and libretro `applewin` entries: this issue only
admits `emulator=libretro`, never standalone YAML/state conventions.
See [shared evidence](../retroarch-core-evidence.md) for reused contracts and sources.

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Pin Windows versions and RomM mapping | open | DLL/runtime and authoritative `apple2` RomM file/platform identity unverified. |
| Battery/states/thumbnails | automated-only | Quick/zero/42/auto/PNG fixture; unknown disk/battery layout explicitly refused. |
| Roots, overrides, identity and containers | automated-only | Generated-config/member resolver and shared disk/subsystem refusal; native disk writeback and 8.3.1 config open. |
| Windows/Linux transfers | open | No native progress/load or compatible version/OS pair. |
| Native missing-feature proof | open | Save support is reported; lack of an implemented disk codec is not N/A. |
