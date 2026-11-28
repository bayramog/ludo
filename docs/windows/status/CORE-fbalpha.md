# CORE-fbalpha / #45

**Implemented-automated for source-proven state names; native saves open.**
Variants: `cave`, `cps1`, `cps2`, `cps3`,
`fbneo`, `neogeo`. Dependencies #5/#13 and existing #9/#12/#16/#145 seams reviewed.

The [8.3.1 manifest](https://github.com/RetroBat-Official/retrobat/blob/8.3.1/system/templates/emulationstation/es_systems.cfg)
lists this core. The second pass located the [authoritative Alpha source](https://github.com/libretro/fbalpha/blob/b25b724ba2046f00f6615a6ffd4eed85a7e367a0/src/burner/libretro/libretro.cpp):
`retro_get_system_info` names the library `FB Alpha`; `retro_serialize_size`,
`retro_serialize` and `retro_unserialize` implement frontend states.
`retro_load_game_common` derives native persistence from the resolved driver:
`<frontend save directory>/fba/<driver>.fs`, not the content stem. Thus all six
ordinary manifest variants now have synthetic frontend state/PNG contracts.
No FBNeo/2012 policy is borrowed, and this source pin is not proof of the
identity or version of RetroBat's shipped DLL. Driver-owned saves remain refused.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows versions and authoritative RomM mapping | open | Need actual DLL provenance/hash and mappings for all six systems |
| Battery, quick/numbered/auto states and thumbnails | automated-only | All six variants exercise quick/1/42/auto and PNGs; driver-named `.fs` needs ownership/codec evidence |
| Roots, overrides, region/member identity and containers | automated-only | `FB Alpha` core/game overrides and all six variants covered; custom saves refused; actual generated 8.3.1 roots remain open |
| Real Windows/Linux transfers or incompatibility | open | No binary or live evidence; no format compatibility claim |
| Authoritative native missing-feature proof | open | Missing current metadata is not evidence of missing native features |

See [source/root/recovery boundaries](core-b2-evidence.md). Actual 8.3.1 generated
roots, custom NVRAM/high-score naming and live Windows round trips remain open.
