# CORE-yabasanshiro / #143

**Implemented-automated for states; shared Saturn backup explicitly refused.**
Variant: `saturn`.

[Pinned libretro source](https://github.com/libretro/yabause/blob/10f50efbbfed745757ce20d34ced7c80f06c68dd/yabause/src/libretro/libretro.c)
names `YabaSanshiro`, resolves frontend-save-root `yabasanshiro/backup.bin`,
passes it as `yinit.buppath`, and exposes no frontend save RAM. This is shared
Saturn backup storage, not `Game.srm`. It implements state serialization only
after rendering starts; fixture bytes do not prove that runtime condition.
[Docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/yabasanshiro.md)
identify the Yabause fork and required graphics API, but no safe per-game backup
merge. Standalone YabaSanshiro paths are not substituted for the libretro core.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Source/manifest pins only; installed binaries, Saturn serial/member/region and RomM mapping unknown. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Quick/42/auto byte fixtures and paired PNG writer; shared `backup.bin` and fake `.srm` requests refuse. Rendering-ready/native state loads remain open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Generated roots/all override layers/exact content tested; backup container is never whole-file synchronized. Format-aware per-game backup merge unimplemented. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native core/version/renderer/OS pair tested; no cross-fork state compatibility inferred. |
| Native missing features have authoritative proof, not invented N/A | open | Shared native backup and conditional states exist; lack of merge/runtime evidence is not native absence. |

[Shared evidence](../core-save-evidence.md) records recovery, version/OS gates,
fixture-only scope and the unavailable production installation adapter.
