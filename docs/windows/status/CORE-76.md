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
Source at `5f5a07748ce5c239c4118463ce8e6473743d4859` implements libretro
serialization; all 48 variants now cover possible frontend state/PNG paths.
Native paths use lowercase `mame/{cfg,diff,nvram,input,states,snaps}` unless
MAME-path options bypass frontend roots. Native NVRAM names depend on system,
BIOS, software and device tags, not just ROM stems. Native `.sta`/autosaves,
NVRAM and shared trees remain refused; frontend paths are not a claim that
every driver can serialize. [Source details](../core-b3-evidence.md#second-pass-source-findings).

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Per-driver/content mappings and installed binaries absent. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | All 48 variants cover frontend slots 0/1/42/auto and PNGs. Native driver NVRAM/.sta containers refused; playable per-driver serialization remains open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Every listed variant fixture checks layered roots and refusal; shared disks/cards/diff ownership and actual 8.3.1 generator remain open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native driver/version pair, playable data or transfer. |
| Authoritative native absence before N/A | open | Source proves the frontend API exists, not that every driver supports it. No native N/A claim. |
