# EMU-fbneo / #179

Status: **unknown; support remains open**. Variant: `fbneo`, core `arcade`.
Dependencies: #5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

The pinned standalone `fbneo64.ini` includes `szAppEEPROMPath`, a support HDD
path and driver save settings. Comparison generator redirects EEPROM storage
to `<saves>/fbneo/fbneo`. A driver shortname and ROM-set/clone identity, not the
friendly title, must establish ownership. `bDrvSaveAll` is a setting, not
proof of slot naming, compression or safe compatibility. Standalone FBNeo is
not the separate libretro core contract.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Exact fbneo/arcade manifest variant established; binary/hash, effective EEPROM root, driver/set and server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Explicit refusal; support HDDs and broad EEPROM directories are not copied. Driver-owned filename/format adapter remains open. |
| State slots/compression/version compatibility or native N/A | open | Driver-specific support and shipped native codec/slot/version remain unknown; no N/A claim. |
| Windows round trips/process rejection/offline/Linux transfer | open | No native Windows or compatible pair tested. |
| Fixtures and live evidence per variant | automated-only | Exact explicit core selection and both refusals tested; native EEPROM/state and live fixtures open. |

Sources: [8.3.1 standalone INI](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/fbneo/config/fbneo64.ini),
[comparison generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Fbneo.Generator.cs),
[pinned inventory](../sources/es_systems-8.3.1.cfg).
