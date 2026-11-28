# EMU-duckstation / #175

Status: **unknown; support remains open**. Variant: `psx`, no core.
Dependencies: #5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

8.3.1 `settings.ini` contains `[MemoryCards]` card type/directory and
`[Folders] SaveStates`, with ZstDefault state compression. Comparison generator
uses `<saves>/psx/duckstation/memcards`, configurable card type, shared-card
filenames and playlist-title behavior. Legacy states use `sstates`, whereas
frontend monitoring uses native `savestates` and an external repository.
Serial, title and playlist-based cards cannot be replaced based on ROM stem.
Existing PS1 format helpers are not a proof of DuckStation card ownership.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Variant/template established; generated card mode, serial/playlist identity, version/hash and server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Save refusal; shared cards never whole-file replaced. Per-game naming and format-aware card merge open. |
| State slots/compression/version compatibility or native N/A | open | Template compression and comparison monitoring are evidence of settings only; native header/version/slot layout unresolved. |
| Windows round trips/process rejection/offline/Linux transfer | open | No native Windows or compatible Linux pair tested. |
| Fixtures and live evidence per variant | automated-only | Pinned variant plus save/state refusals tested; native card/state and Windows fixtures open. |

Sources: [8.3.1 settings](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/duckstation/settings.ini),
[comparison generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Duckstation.Generator.cs),
[comparison header monitor](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/DuckStation.SaveStatesMonitor.cs).
