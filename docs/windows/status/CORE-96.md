# CORE-96 / #96: melonds

**Partial; implemented-automated, not Windows support.** Variant: `nds`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Legacy melonDS docs place `.sav` under a cache heading, but pinned core source
uses `RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY` for `<stem>.sav`. Source wins.
Slot-2 saves and DSi/NAND ownership remain open, not whole-directory restored.

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Installed legacy core/runtime hashes and server mapping absent. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | `.sav` versioned transport, explicit member override and state/PNG slots. Slot-2 ownership open. |
| Effective roots, overrides, region/member identity and containers | automated-only | Save-vs-cache contradiction resolved from source, two-installation/session fixtures; shared NAND/SD refused, 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native cartridge load/transfer; melonDS DS state migration explicitly incompatible in DS docs. |
| Authoritative native absence before N/A | open | Unknown Slot-2/container layout is not native absence. |
