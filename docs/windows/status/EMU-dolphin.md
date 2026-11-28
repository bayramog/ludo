# EMU-dolphin / #170

Status: **unknown; support remains open**. Variants: `gamecube`, `triforce`,
`wii`, emulator `dolphin`, no manifest core. Dependencies: #5, #16, #13;
existing #9/#12/#145 contracts retained. [Shared evidence](../runtime-save-evidence.md).

The pinned template includes NAND, WFS, load paths, region-specific GCI folders
and raw memory-card paths. Comparison generator overrides these per system,
allows GC region and Wii SD-path overrides, and mirrors native `User/StateSaves`
through frontend storage. Therefore copying `User`, `GC`, `Wii`, WFS or SD
images is not a per-game operation. The template's `saves/dolphin/User` paths
must not override actual generated configuration.

## Versioned native findings (second pass)

Ordinary Dolphin **5.0** uses its effective `D_STATESAVES_IDX` user path and
`<GetUniqueID()>.s01` through `.s10` for ten numbered slots (not ROM stems).
`StateHeader` records a six-byte game ID. Uncompressed states have header size
zero; compressed states use LZO blocks. The serialized state carries state
version **54** plus the creating Dolphin revision string. Movie-active states
also use a `.dtm` sidecar; blindly restoring only the state can leave a stale
movie sidecar, and restoring a whole directory could overwrite other titles.

These facts settle the 5.0 native naming/slot/codec question but **do not**
identify the binary/user root shipped in 8.3.1, prove runtime game-ID ownership
or establish a compatible later Dolphin/Triforce pair. Selection therefore
remains explicitly unknown for all three manifest variants. A future adapter
needs evidenced runtime identity, effective user root, duplicate-ID refusal
and owned movie-sidecar handling before using F3's paired replacement.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Inventory variants established; shipped executable/version/hash, GCI/Wii title IDs and server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | All three variants explicitly refuse save selection; GCI header ownership/raw-card merging and NAND title subtree adapters remain open. |
| State slots/compression/version compatibility or native N/A | open | Comparison frontend repository names are not native game-code identity. No tested binary/codec/slot pair; no N/A claim. |
| Windows round trips/process rejection/offline/Linux transfer | open | No live Windows device or runtime; F3 callbacks are not Dolphin process evidence. |
| Fixtures and live evidence per variant | automated-only | All three pinned variants and save/state refusals covered by `test_retrobat_runtime_saves.py`; native fixtures and live evidence open. |

Sources: [8.3.1 Dolphin.ini](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/dolphin-emu/User/Config/Dolphin.ini),
[comparison generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Dolphin.Generator.cs),
[pinned inventory](../sources/es_systems-8.3.1.cfg).

Versioned native sources:
[5.0 native naming, LZO/raw, version checks and movie sidecars](https://github.com/dolphin-emu/dolphin/blob/5.0/Source/Core/Core/State.cpp),
[ten slots and native header](https://github.com/dolphin-emu/dolphin/blob/5.0/Source/Core/Core/State.h).
