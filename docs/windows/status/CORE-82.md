# CORE-82 / #82: mame2014

**Partial; unknown native layout.** Variants: `gaelco`, `mame`, `segastv`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
RetroBat 8.3.1 inventory and options include MAME2014, but the researched
libretro-core-info revision has no `mame2014_libretro.info`. The later
launcher source mentions it but does not prove the 8.3.1 core build or saves.
MAME2015/2016 documentation is not accepted as an alias.
Second-pass public research found that GitHub redirects the old
[`libretro/mame2014-libretro`](https://api.github.com/repos/libretro/mame2014-libretro)
repository name to `libretro/mame2015-libretro`, whose description is
late-2014/early-2015 MAME 0.160. This establishes repository rename history,
not the hash/version of RetroBat's `mame2014` DLL or its effective layout.
The resolver therefore remains unknown/refused for all three variants.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Core provenance/version/library name and real server mappings unknown. |
| Battery, quick/numbered/auto states and thumbnails | open | No established save names or serialization. All artifact requests explicitly refused. |
| Effective roots, overrides, region/member identity and containers | automated-only | All three variants have config/refusal fixtures using explicitly synthetic library names; native roots and generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No runtime evidence, codec or compatible version pair. |
| Authoritative native absence before N/A | open | Missing metadata is not native absence. |
