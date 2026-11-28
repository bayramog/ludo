# CORE-genesis_plus_gx_expanded / #64

**Unknown; not supported or N/A.** Variant: `megadrive-msu`.
Dependencies #5/#13; #9/#12/#16/#145 seams reviewed and preserved.

The [8.3.1 manifest](https://github.com/RetroBat-Official/retrobat/blob/8.3.1/system/templates/emulationstation/es_systems.cfg)
lists this fork, but the [reviewed core-info revision](https://github.com/libretro/libretro-core-info/tree/eac3a2784d428444aa2bd472039b5c5540141af1)
has no `genesis_plus_gx_expanded_libretro.info`. Core DLL provenance, source
revision, library name and expanded/MSU-specific serialization are not
established. Parent/Wide policies are not silently reused.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | Need actual expanded DLL/hash/source and MSU member/metadata identity |
| Battery, quick/numbered/auto states and thumbnails | open | Variant fixture explicitly returns unknown; no filenames guessed |
| Roots, overrides, region/member identity and containers | automated-only | Existing resolver remains available with captured facts; every generic expanded artifact refused |
| Real Windows/Linux transfers or incompatibility | open | No established version/format pair |
| Authoritative native missing-feature proof | open | Missing metadata is not absence of native save/state functionality |

See [shared source/root/fixture/recovery evidence](core-b2-evidence.md).
Exact 8.3.1 generated roots and live Windows round trips remain open.
