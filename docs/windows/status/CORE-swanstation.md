# CORE-swanstation / #130

**Implemented-automated for state paths; cards explicitly refused.** Variant: `psx`.

[Inspected core source](https://github.com/libretro/swanstation/blob/631f0fb31b809e0f889d7c551fe695788e39c1d3/src/libretro/libretro_host_interface.cpp)
names `SwanStation`, implements serialization and resolves cards under the
frontend save directory. Shared names are `duckstation_shared_card_1.mcd` and
`duckstation_shared_card_2.mcd`; game code/title names are `<game_code>_1.mcd`
and `_2.mcd`. Memory-card settings choose the mode; these are not ordinary
basename `.srm` saves. Existing game-aware PS1 conversion exists in the engine,
but this seam does not pretend its RomM identity is a proven native card merge.
All card operations return explicit unsupported pending that integration.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Pin Windows core/RetroArch versions and authoritative RomM metadata | open | Inventory plus pinned source observed; installed hashes, PSX RomM IDs/serials and region mapping unknown. |
| Battery, numbered/auto/quick states and thumbnails round trip | automated-only | Content-named quick/42/auto states and paired PNG writer; card merge and actual core resume remain open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Generated roots/all RA overrides and exact member tested. Shared `.mcd` fixtures remain untouched; serial/title and playlist card routing require format-aware integration. |
| Real Windows and compatible Linux transfer or exact incompatibility | open | No native binaries run; source version and serializable data do not prove Windows/Linux compatibility. |
| Native missing features have authoritative proof, not invented N/A | open | Native cards/states exist; unsupported card synchronization is not native absence. |

[Shared evidence](../core-save-evidence.md) records backups/rollback and
version/OS gates. No whole-card or shared userdata fallback was introduced.
