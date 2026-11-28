# EMU-blastem (#159)

**Unknown: generated config and native per-system capability need release proof.**
Variants: `gamegear`, `mastersystem`, `megacd`, `megadrive`, `megadrive-msu`,
`sega32x` (no manifest cores). No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | open | Exact build and generated `ui.save_path`, expanded native game identity and RomM mapping remain unverified for each system. Manifest listing is not native implementation proof. |
| Discover/upload/restore without unrelated shared data | automated-only | Every variant returns explicit unknown; shared EEPROM/disk/container storage is refused. No guessed SRAM extension or whole native userdata restore is enabled. |
| State slots/compression/version compatibility or evidenced N/A | open | Comparison monitor documents numbered slots 0-9 and quicksave in native .state or .gst format. The 8.3.1 package/format and per-system native support are unverified, so no state support or N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live native execution/RomM or compatible Linux build pair. |
| Fixtures/live evidence for every variant | automated-only | All six manifest variants have unknown/shared-storage refusal fixtures in `test_retrobat_saves.py`. Live proof remains open. |

Sources: [pinned manifest](../sources/es_systems-8.3.1.cfg);
[comparison generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Blastem.Generator.cs)
sets `ui.save_path` to `<effective saves>/<system>/blastem/<rom stem>`,
explicitly avoiding native `$ROMNAME` expansion discrepancies.
[Comparison state monitor](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Blastem.SaveStatesMonitor.cs)
documents `slot_0`...`slot_9`, `quicksave`, and `.state` versus `.gst`.
**This launcher revision is not proven to ship with 8.3.1**; those are research
leads, not enabled filename mappings or native format/version guarantees.

No unsupported manifest system is silently promoted, no ROM-stem ownership
heuristic, automatic save routing, migration or legacy/Linux/Decky change.
