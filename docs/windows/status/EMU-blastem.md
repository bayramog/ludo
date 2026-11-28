# EMU-blastem (#159)

**Implemented-automated: explicit game root and source-backed device/slot names.**
Variants: `gamegear`, `mastersystem`, `megacd`, `megadrive`, `megadrive-msu`,
`sega32x` (no manifest cores). No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | automated-only | Reads explicit generated `ui.save_path` with the native brace grammar. Unexpanded variables and malformed/ambiguous config refuse. Exact build, automatic config selection, native game identity and RomM mapping remain open. |
| Discover/upload/restore without unrelated shared data | automated-only | All six variants resolve explicit roots; verified device types map to `save.sram`, `save.eeprom`, `save.nor`. Save/lock-on roots must be independently verified. No whole-root restore or file adapter is automatically enabled. |
| State slots/compression/version compatibility or evidenced N/A | automated-only | Native source proves `slot_0`...`slot_9` and `quicksave`; Genesis uses explicit native `.state` or `.gst`, SMS always `.state`. Helpers require the verified native system rather than inferring it from manifest labels. Installed build, compression/serialization and per-system capability remain open; not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live native execution/RomM or compatible Linux build pair. |
| Fixtures/live evidence for every variant | automated-only | All six variants exercise effective-root and final-override/refusal fixtures. All numbered/quick names, format rules, device names, separate lock-on root and invalid inputs are covered. Live proof remains open. |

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

Second-pass authoritative naming evidence, pinned standalone source mirrored
in libretro/blastem at `ef8917cf581954fe19ced558a0fa4f7dc17665d6`:
[config grammar and config selection](https://github.com/libretro/blastem/blob/ef8917cf581954fe19ced558a0fa4f7dc17665d6/config.c),
[native `get_save_dir` / `setup_saves`](https://github.com/libretro/blastem/blob/ef8917cf581954fe19ced558a0fa4f7dc17665d6/blastem.c),
[slot names](https://github.com/libretro/blastem/blob/ef8917cf581954fe19ced558a0fa4f7dc17665d6/saves.c),
and [system allocation](https://github.com/libretro/blastem/blob/ef8917cf581954fe19ced558a0fa4f7dc17665d6/system.c).
These settle field/device/slot naming, **not the RetroBat shipped version**.
The source separates lock-on save-device roots from primary-ROM state roots;
helpers keep them separate. The fixture's explicit
`saves/custom/blastem/verified-game` root is synthetic. Native defaults and
`$USERDATA`/`$ROMNAME`/environment expansion are not guessed. The caller must
identify which config was actually loaded; `config.c` gives user config
precedence over bundled config. No unsupported Sega CD/32X/MSU capability is
inferred from manifest presence or from source for a different binary.
