# EMU-groovymame / #182

Status: **unknown; support remains open**. Variant: `mame`, no core.
Dependencies: #5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

Comparison Mame64 generator selects the Groovy fork and BIOS INI root, but
ordinary non-HBMAME save argv uses `<saves>/mame/nvram` and `mame/states`.
MAME documents `nvram_directory`, `state_directory` and `statename` templates.
Actual fork version, driver/clone name, effective command-line/INI precedence
and machine/media ownership must be known before selecting a game subtree.
Generic MAME paths are not proof of a shipped GroovyMAME layout or state support.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Exact mame/groovymame variant recorded; fork binary/hash, driver and server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Explicit save refusal; whole NVRAM/HDD directories are not copied. Driver-owned subtree/media isolation open. |
| State slots/compression/version compatibility or native N/A | open | Driver state support and custom statename/slot/codec version need native evidence; no global N/A claim. |
| Windows round trips/process rejection/offline/Linux transfer | open | No native Windows or compatible pair. |
| Fixtures and live evidence per variant | automated-only | Pinned variant and save/state refusals tested; native driver/layout and Windows evidence open. |

Sources: [pinned inventory](../sources/es_systems-8.3.1.cfg),
[comparison shared generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Mame64.Generator.cs),
[MAME directory/statename documentation](https://docs.mamedev.org/commandline/commandline-all.html).
