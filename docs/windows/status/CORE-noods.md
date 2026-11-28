# CORE-noods / #105

Status: **implemented-automated, partial**. Variant: `nds`.
Dependencies: #5, #13. See [shared evidence](core-b4-evidence.md).

[NooDS docs](https://docs.libretro.com/library/noods/) document frontend states.
[Source](https://github.com/jonian/libretro-noods/blob/master/src/libretro/libretro.cpp)
sets library `NooDS`; `createCore` creates save descriptors under the frontend
save directory with `getNameFromPath(ndsRom) + ".sav"`, removing the extension.
`Settings::basePath` also uses a `noods` directory: firmware/global settings
and GBA subsystem members are not included as title saves.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM metadata | open | Manifest checked; actual NooDS binary/hash and live RomM mapping absent. |
| Battery, numbered/auto/quick states and thumbnails | automated-only | `.sav` and quick/slot42/auto/PNG candidates round trip synthetic bytes. Native serialization/load open. |
| Effective roots, overrides, region/member and containers | automated-only | NDS override and exact member tested; secondary GBA saves, global firmware persistence and generated roots open. |
| Windows/Linux transfer or explicit incompatibility | open | No native core pair or transfer. |
| Native missing feature requires proof | open | Missing global/subsystem support is not N/A. |
