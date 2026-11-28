# CORE-fbalpha / #45

**Unknown; not supported or N/A.** Variants: `cave`, `cps1`, `cps2`, `cps3`,
`fbneo`, `neogeo`. Dependencies #5/#13 and existing #9/#12/#16/#145 seams reviewed.

The [8.3.1 manifest](https://github.com/RetroBat-Official/retrobat/blob/8.3.1/system/templates/emulationstation/es_systems.cfg)
lists this core, but the [reviewed core-info revision](https://github.com/libretro/libretro-core-info/tree/eac3a2784d428444aa2bd472039b5c5540141af1)
has no `fbalpha_libretro.info`. The project was superseded by FBNeo, but that
does not establish the identity, version, library name or storage layout of
RetroBat's `fbalpha` DLL. No FBNeo/2012 filename policy is borrowed.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | Need actual DLL provenance/hash and mappings for all six systems |
| Battery, quick/numbered/auto states and thumbnails | open | All six fixtures explicitly return unknown; no native absence inferred |
| Roots, overrides, region/member identity and containers | automated-only | Existing resolver remains usable with captured config; all generic fbalpha artifacts refused pending a researched layout |
| Real Windows/Linux transfers or incompatibility | open | No binary or live evidence; no format compatibility claim |
| Authoritative native missing-feature proof | open | Missing current metadata is not evidence of missing native features |

See [source/root/recovery boundaries](core-b2-evidence.md). Actual 8.3.1 generated
roots, custom NVRAM/high-score naming and live Windows round trips remain open.
