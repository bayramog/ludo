# CORE-85 / #85: mednafen_lynx

**Partial; implemented-automated, not Windows support.** Variant: `lynx`.
[Research, source pins, shared contracts and recovery](../core-b3-evidence.md).
Beetle Lynx source at `fcdefcfb3c11d6d2e71be076a5d3df2e88ab73ed`
exports only system RAM; battery/RTC memory callbacks return null/zero.
The resolver admits frontend states and explicitly refuses frontend SRAM.
This is not proof of hardware EEPROM absence.
[Source details](../core-b3-evidence.md#second-pass-source-findings).

| Acceptance item | Status | Evidence / remaining reason |
| --- | --- | --- |
| Pin Windows core/RetroArch and authoritative RomM metadata | open | Installed core/runtime hashes and server mapping absent. |
| Battery, quick/numbered/auto states and thumbnails | automated-only | Slots 0/1/42/auto and PNG fixtures; source-specific frontend battery-memory refusal. |
| Effective roots, overrides, region/member identity and containers | automated-only | Variant layered-root and exact-member contract; unknown saves refused, actual 8.3.1 generator open. |
| Real Windows and compatible Linux transfer/incompatibility | open | No native data or playable state transfer. |
| Authoritative native absence before N/A | done-with-evidence | Source proves no frontend battery/RTC export at the pin, not hardware/native persistence absence or the installed binary's behavior. No N/A closure. |
