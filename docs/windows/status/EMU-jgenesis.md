# EMU-jgenesis / #187

Status: **implemented-automated, partial acceptance**. Variants: `gamegear`,
`gb`, `gba`, `gbc`, `mastersystem`, `megacd`, `megadrive`, `nes`, `sega32x`,
`snes` (all without a core ID). Dependencies: #5, #16, #13; existing
#9/#12/#145 contracts retained. [Shared limitations](../runtime-save-evidence.md).

## Established layout

The resolver is source-gated to **jgenesis 0.11.2**. It reads effective TOML
`common.save_path` / `state_path`, including `RomFolder`, `EmulatorFolder`
and `Custom` with the corresponding `custom_*_path`. EmulatorFolder uses
executable-relative `saves`/`states`; Custom relative paths use the supplied
runtime working directory. Both add the **loaded ROM extension** namespace,
not the RetroBat system name. Sega CD uses `scd` for both CUE and CHD.
RomFolder writes beside the exact direct content without that namespace.

| Variant | Direct extension namespace | Automated saves | Automated states |
| --- | --- | --- | --- |
| gamegear | gg or sms | stem.sav | stem_0.jst through stem_9.jst |
| mastersystem | sms or gg | stem.sav | same ten slots |
| megadrive | gen, md, bin, smd | stem.sav | same ten slots |
| nes | nes | stem.sav | same ten slots |
| sega32x | 32x, bin | stem.sav | same ten slots |
| gb | gb or gbc | refused: auxiliary RTC set | same ten slots |
| gbc | gbc or gb | refused: auxiliary RTC set | same ten slots |
| gba | gba, bin | refused: auxiliary RTC set | same ten slots |
| snes | sfc, smc | refused: coprocessor sidecars unresolved | same ten slots |
| megacd | scd | refused: backup RAM and ramc need owned-set handling | same ten slots |

Archive/playlist selection and disc changes are refused, not silently resolved.
The state source uses a `jgenstate` header, core-specific version string and
zstd-compressed bincode payload. The file adapter preserves bytes; it does not
decode that header or establish a compatible native version pair.
The 8.3.1 TOML template defaults to EmulatorFolder, whereas comparison launcher
code sets custom saves per system. Neither replaces effective configuration.

## Acceptance items

| Item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | automated-only | Explicit installation/member/executable/config and source gate required; native executable detection, hash and server mapping open. |
| Discover, upload and restore saves without unrelated storage | automated-only | Five single-file save variants select existing F3 adapter; four auxiliary-file variants and Sega CD saves explicitly refused. Native round trips and application RPC wiring open. |
| State slots, compression, version compatibility or native N/A | automated-only | Every listed variant gets native state path fixtures; slots 0-9 accepted, others refused. Exact envelope versions required. Native zstd/header/load validation open; no N/A claim. |
| Windows round trips, active process, offline recovery, Linux transfer | open | Existing F3 recovery/ownership callbacks reused, not a live Windows/Linux test. Cross-OS restore remains refused. |
| Fixtures and live evidence for every variant | automated-only | All ten variants, all 21 accepted system/extension pairs, all three path modes and all ten slots covered (630 state-path selections), plus saves, collisions and changed-config/link refusals. Live Windows evidence open for every row. |

## Authoritative sources

- [8.3.1 TOML template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/jgenesis/jgenesis-config.toml).
- [0.11.2 path and save-extension implementation](https://github.com/jsgroth/jgenesis/blob/v0.11.2/frontend/jgenesis-native-driver/src/mainloop/save.rs).
- [0.11.2 slot/header/zstd implementation](https://github.com/jsgroth/jgenesis/blob/v0.11.2/frontend/jgenesis-native-driver/src/mainloop/state.rs).
- [0.11.2 supported loaded extensions](https://github.com/jsgroth/jgenesis/blob/v0.11.2/frontend/jgenesis-native-driver/src/extensions.rs).
- [Sega CD fixed scd namespace](https://github.com/jsgroth/jgenesis/blob/v0.11.2/frontend/jgenesis-native-driver/src/mainloop/genesis.rs).
- [GBA SAV/RTC ownership](https://github.com/jsgroth/jgenesis/blob/v0.11.2/backend/gba-core/src/api.rs), [SNES auxiliary files](https://github.com/jsgroth/jgenesis/blob/v0.11.2/backend/snes-core/src/api.rs), [Sega CD SAV/RAMC](https://github.com/jsgroth/jgenesis/blob/v0.11.2/backend/segacd-core/src/api.rs).
- [Comparison launcher generation](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Jgenesis.Generator.cs).
