# EMU-hatari / #184

Status: **unknown; support remains open**. Variant: `atarist`, no core.
Dependencies: #5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

8.3.1 `hatari.cfg` contains Memory autosave and writable floppy/HDD directory
settings. Comparison generator creates per-game memory captures
`<saves>/atarist/hatari/<rom-name>.sav` and `.auto.sav`, writes Memory filename
fields, and notes autosave restore depends on command-line disk/machine options.
Correspondence to the launcher shipped in 8.3.1 is unknown; therefore neither
path is installed as a default. Guest game saves may modify floppy/HDD images
or mounted directories, requiring filesystem-aware ownership.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | atarist variant/template recorded; actual launcher/version, generated snapshots, media and server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Save refusal; whole floppy/HDD/mounted trees not copied. Per-game guest extraction open. |
| State slots/compression/version compatibility or native N/A | open | Comparison snapshot filenames do not prove versioned native slots/codec/compatibility; no N/A claim. |
| Windows round trips/process rejection/offline/Linux transfer | open | No real Windows runtime or compatible transfer pair. |
| Fixtures and live evidence per variant | automated-only | Pinned variant and save/state refusals tested; generated/native snapshot and Windows evidence open. |

Sources: [8.3.1 Hatari config](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/hatari/hatari.cfg),
[comparison snapshot/media generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Hatari.Generator.cs),
[pinned inventory](../sources/es_systems-8.3.1.cfg).
