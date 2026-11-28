# CORE-stella / #127

**Implemented-automated; live acceptance remains open.** Variant: `atari2600`.

[Pinned libretro documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/stella.md)
names `Stella`, supports states and labels Saves unsupported, yet lists
SaveKey/AtariVox controllers. This does not prove absence of native EEPROM
storage or per-game ownership. The second pass inspected source at
[`ba52c43`](https://github.com/libretro/stella/tree/ba52c43b9eda950eb0c0eec69cda9b17dee8c39b).
`src/os/libretro/libretro.cxx` exposes only system RAM. `OSystemLIBRETRO.hxx`
sets the base directory to the launch CWD; `src/emucore/OSystem.cxx` appends
`nvram`, and `Console.cxx` assigns fixed `savekey_eeprom.dat` and
`atarivox_eeprom.dat` names there. `MT24LC256.cxx` persists EEPROM to those
files. They are shared controller storage, not content SRAM or the RetroArch
save root. Explicit unsupported results and exact-file preservation fixtures
prevent whole-EEPROM restoration. Other cartridge NVRAM and the bundled core
revision remain open; no fabricated `.srm` is used.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Inventory pin only; native binary versions and Atari 2600 RomM ID unresolved. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Quick/42/auto fixture round trips and paired-thumbnail recovery. Battery refuses; actual states and SaveKey/AtariVox storage remain open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Generated roots/all RA override layers tested; exact content required, source-backed CWD/nvram EEPROM fixtures never whole-file restored. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native runtime pair or playable evidence; envelope rejects unknown OS/version compatibility. |
| Native missing features have authoritative proof, not invented N/A | open | Source settles native SaveKey/AtariVox persistence; missing safe EEPROM synchronization and bundled-version evidence are not N/A. |

[Shared evidence](../core-save-evidence.md) records fixture, backup/rollback,
configuration and open production-runtime boundaries.
