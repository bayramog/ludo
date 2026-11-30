# CORE-supermodel / #129

**Implemented-automated; live acceptance remains open.** Variant: `model3`.

[Pinned libretro documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/supermodel.md)
establishes `Supermodel`, frontend per-game `.srm` NVRAM (0x22000 bytes) and
states. System `supermodel/Config/Games.xml` and `Supermodel.ini` are database/
configuration, not game saves. The table uses the frontend content basename;
archive members are unresolved and refused rather than extracting an identity
from a ROM ZIP. Native ZIP-launch identity is an explicit remaining requirement.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | `model3/libretro/supermodel` inventory pinned; actual DLL/RA versions and RomM mapping unknown. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Single-content NVRAM and state quick/42/auto byte fixtures; ZIP/native NVRAM behavior and playable loads unverified. |
| Effective roots, overrides, region/member identity and containers | automated-only | Generated roots and exact member/override layers; system config excluded and unresolved archives refused. Per-game ZIP identity remains open. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No binaries run or format/version pair loaded. Generic raw bytes are not standalone Supermodel compatibility evidence. |
| Native missing features have authoritative proof, not invented N/A | open | Native NVRAM/states documented; unsupported archive attribution is an adapter gap, not N/A. |

[Shared evidence](../core-save-evidence.md) records paths, byte-only fixtures,
backup/rollback and unconnected production runtime/thumbnail transport.
