# EMU-mesen / #199

**implemented-automated, partial; no Windows support claim.**
Dependencies reviewed: #5, #16, #13; no libretro capability inheritance.

| Manifest variant | Automated native mapping / open boundary |
| --- | --- |
| nes | `.sav`, `.chr.sav`, `.ips`, `.chr.ips` components; states 1-7 |
| fds | Same explicit components; states 1-7; complete disk-save inventory open |
| gb | States 1-7; battery/RTC inventory open |
| gbc | States 1-7; battery/RTC inventory open |
| sgb | States 1-7; battery/RTC inventory open |
| gba | States 1-7; complete battery inventory open |
| mastersystem | States 1-7; complete battery inventory open |
| pcengine | States 1-7; complete battery inventory open |
| pcenginecd | Direct `.cue` states 1-7; playlists and shared backup ownership open |
| supergrafx | Direct `.pce` states 1-7; complete battery inventory open |
| snes | States 1-7; battery/coprocessor inventory open |
| snes-msu1 | Explicit unknown refusal; researched generator returns no system config for this alias |
| colecovision | Explicit unknown refusal; variant/runtime mapping not established for source version 2.1.1 |

Mesen 2.1.1 names states `<content stem>_<slot>.mss`. The resolver uses
`Preferences.OverrideSaveDataFolder/SaveDataFolder` and
`OverrideSaveStateFolder/SaveStateFolder` in `settings.json`; both overrides
must be explicit. The researched generator proposes `saves/<system>` and
`saves/<system>/mesen/SaveStates`. Its `GetMesenSystem` lacks `snes-msu1`
and newer Coleco behavior cannot be inferred for the pinned 2.1.1 template.
No stale paths from a prior system launch are treated as proof of alias support.
The second pass refuses cross-component output collisions in both ownership
directions, including `Game.nes`'s `.chr.sav` versus `Game.chr.nes`'s `.sav`
and corresponding IPS components. Same-stem checks alone were insufficient.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, config, identity, RomM mapping per variant | automated-only | Pinned template says 2.1.1; source/generator names `Mesen.exe`, explicit member/version/config required. Actual binary, server mapping and alias resolution open. |
| Per-game discover/upload/restore; preserve unrelated storage | automated-only | NES/FDS component envelopes use source-defined filenames, preserve unrelated sentinel and back up changes. Other batteries explicitly refused. Complete-game bundles, real upload and production wiring open. |
| Slots, compression and version compatibility / native N/A proof | automated-only | Eleven variant state fixtures, slots 1-7, opaque exact-byte preservation and envelope version refusal. Source format version 4/minimum 3 and compression are not live codec validation. Recent-game ZIPs, autosaves, arbitrary user-named states and cross-version loading open; no N/A claim. |
| Windows round trips, process-active refusal, offline recovery, Linux transfer | open | Generic safeguards are automated, not a device/RomM or cross-OS acceptance result. |
| Fixtures and live evidence per variant; unknown behavior open | automated-only | All 13 variants exercised: eleven state mappings, two explicit unknown refusals. Live evidence and unsupported components remain open. |

Sources: [pinned 8.3.1 template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/mesen/settings.json),
[2.1.1 states](https://github.com/SourMesen/Mesen2/blob/2.1.1/Core/Shared/SaveStateManager.cpp),
[state header versions](https://github.com/SourMesen/Mesen2/blob/2.1.1/Core/Shared/SaveStateManager.h),
[battery filenames](https://github.com/SourMesen/Mesen2/blob/2.1.1/Core/Shared/BatteryManager.cpp),
[content-stem battery initialization](https://github.com/SourMesen/Mesen2/blob/2.1.1/Core/Shared/Emulator.cpp),
[NES components](https://github.com/SourMesen/Mesen2/blob/2.1.1/Core/NES/BaseMapper.cpp),
[folder override flags and slots](https://github.com/SourMesen/Mesen2/blob/2.1.1/UI/Config/PreferencesConfig.cs),
[researched generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Mesen.Generator.cs).

See [shared evidence and verification](../native-save-evidence.md) for fixture
commands, current second-pass verification, source-release uncertainty and recovery limits.
