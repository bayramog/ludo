# CORE-virtualjaguar / #141

**Implemented-automated; Jaguar CD battery format remains unknown.**
Variants: `jaguar`, `jaguarcd`.

[Pinned documentation](https://github.com/libretro/docs/blob/f25e7dda983271162e4bbb8ca247129d361f8f77/docs/library/virtual_jaguar.md)
and [metadata](https://github.com/libretro/libretro-core-info/blob/eac3a2784d428444aa2bd472039b5c5540141af1/virtualjaguar_libretro.info)
establish `Virtual Jaguar`, state serialization and current frontend `.srm`.
Current docs describe two EEPROM banks and, for CD content, a 128 KB Memory
Track bank appended to that file. This is not evidence that RetroBat 8.3.1's
bundled DLL has the same CD layout. Cartridge `.srm` paths have fixtures; CD
battery requests are explicitly unknown/refused until revision/ownership is
established. System BIOS/network configuration is not synchronized as saves.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Two inventory rows pinned; installed core hash, CD layout and Jaguar/Jaguar CD RomM identities unknown. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Cartridge `.srm`, both variants' quick/42/auto state bytes, paired PNG writer and CD-battery no-write refusal. Actual native progress/resume open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Separate `jaguar`/`jaguarcd` roots, exact members and all overrides tested; uncertain Memory Track container is not wholesale restored. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native core/version pair or binary-produced state/save; generic byte equality proves no compatibility. |
| Native missing features have authoritative proof, not invented N/A | open | Current docs explicitly describe CD saves; bundled-version uncertainty and unimplemented format checks are not native N/A. |

[Shared evidence](../core-save-evidence.md) records configured-state-root
requirements, fixtures, backup/rollback and open production runtime integration.
