# CORE-uzem / #133

**Implemented-automated; live acceptance remains open.** Variant: `uzebox`.

[Inspected source](https://github.com/libretro/libretro-uzem/blob/d991ee94547c8294abc1c4cb73d63116aa58b5bc/uzem_libretro.cpp)
names the library `Uzem`, exposes `uzebox.eeprom`/`eepromSize` as
`RETRO_MEMORY_SAVE_RAM`, and implements serialization. The frontend therefore
owns a per-content `.srm`; raw EEPROM and state bytes are not converted.
[Docs](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/uzem.md)
instead report Saves unsupported and library `UZEM`. The table uses the source
observation, requires the actual library name from the selected binary, and
does not close that version discrepancy or claim native absence.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Inventory/source pinned; installed hashes, library name and Uzebox RomM ID unresolved. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | EEPROM `.srm` and quick/42/auto byte fixtures; paired PNG failure/running-writer tests. Native EEPROM/state load and source/doc version gap remain open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Generated roots, source-cased library override directory and exact member tested; no guessed standalone EEPROM path. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | Source serialization is not ABI/OS compatibility evidence; envelope rejects unproven pairs. |
| Native missing features have authoritative proof, not invented N/A | open | Source proves EEPROM exposure at its revision, contradicting docs; battery cannot be declared native-not-applicable. |

[Shared evidence](../core-save-evidence.md) records location requirements,
version gates, backups/rollback and the opt-in-only production boundary.
