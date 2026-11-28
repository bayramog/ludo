# EMU-hbmame / #185

Status: **unknown; support remains open**. Variant: `hbmame`, no core.
Dependencies: #5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

Comparison Mame64 generator selects HBMAME's executable/BIOS INI root and
passes `<saves>/hbmame/nvram` and `hbmame/states`. MAME's directory and statename
documentation explains why driver/clone name, effective INIs/argv, mounted
media and state support are required. A homebrew clone may use different
identity/version rules; upstream MAME behavior cannot establish compatibility
for the shipped HBMAME fork.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | hbmame variant recorded; fork binary/hash, effective config/driver and server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Explicit save refusal; no complete NVRAM/HDD or shared media copy. Driver-owned adapter remains open. |
| State slots/compression/version compatibility or native N/A | open | Driver-specific state capability and native slot/statename/codec/version unverified; no N/A claim. |
| Windows round trips/process rejection/offline/Linux transfer | open | No native Windows or compatible pair tested. |
| Fixtures and live evidence per variant | automated-only | Exact pinned variant and both refusals tested; native driver/layout and Windows evidence open. |

Sources: [pinned 8.3.1 manifest](../sources/es_systems-8.3.1.cfg),
[comparison shared generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Mame64.Generator.cs),
[MAME directory/statename documentation](https://docs.mamedev.org/commandline/commandline-all.html).
