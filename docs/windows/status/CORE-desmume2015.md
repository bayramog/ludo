# CORE-desmume2015 / #39

**Partial: implemented-automated states; Windows battery root remains unknown.**
Variant: `nds`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/desmume2015_libretro.info)
reports `SVN`, states/saves true.
[Backup source](https://github.com/libretro/desmume2015/blob/422b688009ccb9f2917c086a8fe79c8cecb030ae/desmume/src/mc.cpp)
constructs `path.BATTERY/<stem>.dsv` and can import legacy `.sav`.
[Path source](https://github.com/libretro/desmume2015/blob/422b688009ccb9f2917c086a8fe79c8cecb030ae/desmume/src/path.h)
requests the frontend save root but contains compile-dependent Windows
path-setting branches. The installed Windows build flags/effective Battery
settings were not established, so the newer core's directory table is not
silently inherited. No `.sav` migration or `.srm` guess.
The second pass traced the
[libretro Makefile](https://github.com/libretro/desmume2015/blob/422b688009ccb9f2917c086a8fe79c8cecb030ae/desmume/Makefile.libretro):
its Windows targets define `WIN32`, so `PathInfo::init` skips
`ReadPathSettings`. The
[load entry point](https://github.com/libretro/desmume2015/blob/422b688009ccb9f2917c086a8fe79c8cecb030ae/desmume/src/libretro/libretro.cpp#L1702-L1740)
calls `NDS_LoadROM`, whose
[path initialization](https://github.com/libretro/desmume2015/blob/422b688009ccb9f2917c086a8fe79c8cecb030ae/desmume/src/NDSSystem.cpp#L552)
reaches that branch. This does not establish a captured, installed Windows
Battery path, so the conservative refusal remains; source differences are not
hidden behind a claim that both DeSmuME cores share one root.
See [shared evidence](../retroarch-core-evidence.md).

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Pin Windows versions and RomM mapping | open | DLL/build flags/runtime and authoritative NDS file identity unknown. |
| Battery/states/thumbnails | automated-only | Quick/zero/42/auto/PNG fixture; known `.dsv` extension but unproven Windows Battery root explicitly refused. |
| Roots, overrides, member and containers | automated-only | Frontend state config/member resolver and shared/subsystem refusal; native Battery settings, firmware and `.sav` migration open. |
| Windows/Linux transfer evidence | open | No native reload or compatible version/OS pair; no cross-version DeSmuME equivalence. |
| Missing native-feature proof | open | Native battery support exists; unknown Windows root cannot be closed as N/A. |
