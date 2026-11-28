# CORE-stella / #127

**Implemented-automated; live acceptance remains open.** Variant: `atari2600`.

[Pinned libretro documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/stella.md)
names `Stella`, supports states and labels Saves unsupported, yet lists
SaveKey/AtariVox controllers. This does not prove absence of native EEPROM
storage or per-game ownership. Battery/container synchronization is explicitly
unsupported until its effective layout and safe merge are evidenced; no
fabricated `.srm` or whole shared EEPROM copy is used.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Inventory pin only; native binary versions and Atari 2600 RomM ID unresolved. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Quick/42/auto fixture round trips and paired-thumbnail recovery. Battery refuses; actual states and SaveKey/AtariVox storage remain open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Generated roots/all RA override layers tested; exact content required, shared EEPROM never whole-file restored. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native runtime pair or playable evidence; envelope rejects unknown OS/version compatibility. |
| Native missing features have authoritative proof, not invented N/A | open | Docs' Saves flag does not settle SaveKey/AtariVox persistence; battery is not closed as N/A. |

[Shared evidence](../core-save-evidence.md) records fixture, backup/rollback,
configuration and open production-runtime boundaries.
