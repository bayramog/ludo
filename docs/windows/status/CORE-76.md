# CORE-76 / #76: mame

**Partial; implemented-automated refusals, not Windows support.**
Variants: `adam`, `advision`, `apfm1000`, `apple2`, `apple2gs`, `aquarius`,
`arcadia`, `archimedes`, `astrocade`, `atom`, `bbcmicro`, `camplynx`,
`casloopy`, `cave`, `cdi`, `coco`, `crvision`, `electron`, `fm7`, `fmtowns`,
`gaelco`, `gamate`, `gamecom`, `gamepock`, `gmaster`, `gp32`, `gw`, `hbmame`,
`lcdgames`, `mame`, `megaduck`, `model2`, `neogeo64`, `odyssey2`, `oricatmos`,
`pegasus`, `pv1000`, `scv`, `segastv`, `supracan`, `ti99`, `tutor`, `tvgames`,
`vc4000`, `vg5k`, `vsmile`, `xegs`, `zinc`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Metadata lists STATES/NVRAM/INPUT/SNAPS/CFG/MEMCARD/DIFF under `SAVEDIR/mame`;
exact native names/casing remain open.
All 48 variants get layered-root and explicit save/state-refusal fixtures.
No whole-tree copy or cross-variant driver identity is inferred.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Per-driver/content mappings and installed binaries absent. |
| Battery, quick/numbered/auto states and thumbnails | open | Driver-specific serialization, NVRAM, native states and frontend states cannot be inferred from global metadata. Resolver refuses unknown paths. |
| Effective roots, overrides, region/member identity and containers | automated-only | Every listed variant fixture checks layered roots and refusal; shared disks/cards/diff ownership and actual 8.3.1 generator remain open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native driver/version pair, playable data or transfer. |
| Authoritative native absence before N/A | open | Global serialization declaration does not prove every driver supports states; no native N/A claim. |
