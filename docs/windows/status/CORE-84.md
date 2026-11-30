# CORE-84 / #84: mednafen_gba

**Partial; implemented-automated, not Windows support.** Variant: `gba`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Pinned RetroBat selects `gba_use_mednafen_save_method=mednafen`:
`<stem>.<core-ROM-MD5>.sav`/`.eep`. Source confirms `libretro` mode exports
frontend SRAM as `.srm`. Effective mode is required; missing mode, wrong format
or missing core-computed MD5 is refused. Archive hash is not a substitute.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Source pins only; installed binaries and real server mappings absent. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Both save modes, EEPROM/SRAM suffixes, state/PNG slots and byte transport fixtures. |
| Effective roots, overrides, region/member identity and containers | automated-only | Config/session layers and explicit save-method guard; actual ROM hash derivation, generated 8.3.1 config and game identity open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native GBA save/load or live compatible binary pair. |
| Authoritative native absence before N/A | open | No native absence claimed; docs warn SRAM autosave interval is unsupported, not all saving. |
