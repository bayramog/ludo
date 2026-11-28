# CORE-dice / #40

**Partial: unknown native acceptance; automated refusal implemented.**
Variant: `dice`.

[Pinned core-info](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/dice_libretro.info)
reports `v0.4.2`, states false, no save metadata.
[Pinned docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/dice.md)
mark saves/states unsupported and no additional directories.
This is a discrete-logic emulator, not evidence that an arbitrary unknown
file should be synchronized. See [shared contracts/evidence](../retroarch-core-evidence.md).

| Acceptance item | Status | Evidence / remaining requirement |
| --- | --- | --- |
| Windows versions and RomM mapping | open | Installed binary/runtime and authoritative DICE platform/member identity unknown. |
| Battery/states/thumbnails | automated-only | Variant refuses state/PNG from false metadata and unknown generic saves; no fabricated round-trip support. |
| Roots, overrides, member and containers | automated-only | Shared resolver retained and explicit shared/subsystem refusal tested; no admitted native artifact/config evidence. |
| Windows/Linux transfer evidence | open | No native load/transfer or compatible runtime/core/OS pair. |
| Native missing-feature proof | open | Docs/metadata support missing states, docs missing saves; pin the installed Windows binary before native N/A. |
