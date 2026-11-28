# CORE-dosbox_pure / #42

**Partial: implemented-automated frontend states; save containers refused.**
Variant: `dos`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/dosbox_pure_libretro.info)
reports `0.9.9`, states/saves true.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/dosbox_pure.md)
document `<effective saves>/<content stem>.pure.zip` for newer ZIP mounts,
legacy `.save.zip` preserving pre-0.9 mount behavior, and direct executable/
directory modes that do not use the save root. Disks/installed OS containers
can contain multiple games. No ZIP/HDD whole-file fallback or implicit
legacy-to-new migration is added. State load compatibility depends on CPU,
video and memory settings even at equal core versions.
See [shared contracts/source/fixture evidence](../retroarch-core-evidence.md).

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mapping | open | Installed binary/runtime and DOS content/member identity unknown. |
| Battery/states/thumbnails | automated-only | Quick/zero/42/auto/PNG naming fixture; `.pure.zip`/`.save.zip`, bootable HDD and direct-content saves explicitly refused pending format/ownership evidence. |
| Roots, overrides, identity and containers | automated-only | Generated frontend config and exact member; shared/subsystem refusal. Native ZIP mount/OS ownership, direct writes and option compatibility open. |
| Windows/Linux transfers | open | No native load or compatible CPU/video/memory/core/version pair; identity envelope alone does not validate options. |
| Missing native-feature proof | open | Native saves exist; unsupported containers/direct-write mapping are not N/A. |
