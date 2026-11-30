# CORE-72 / #72: holani

**Partial; implemented-automated, not Windows support.** Variant: `lynx`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Holani docs declare Saves supported, but source at
`d0d79b4928e3d32695294142784c033ce7aeda9b` returns zero/None for
SaveRam and RTC; it does not export frontend battery data. The fixture
uses that source's actual lowercase runtime name `holani`. EEPROM exists
inside the serializable cartridge model; this is not hardware/native
save absence. [Source details](../core-b3-evidence.md#second-pass-source-findings).

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Actual installed binary hashes/versions and RomM mappings absent. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | State/PNG slots 0/1/42/auto fixtures; explicit source-specific refusal of frontend battery memory. |
| Effective roots, overrides, region/member identity and containers | automated-only | Shared resolver layers and explicit member; unknown saves refused. Actual 8.3.1 generated roots open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No emulator-produced data or live transfer. |
| Authoritative native absence before N/A | done-with-evidence | Source proves no frontend SaveRam/RTC export at this revision, not native EEPROM absence or the installed binary's capability. No N/A closure. |
