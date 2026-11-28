# EMU-pcsx2 / #205

**unknown; native config/card/state wiring remains open.**
Variant: `ps2: pcsx2`. Dependencies reviewed: #5, #16, #13.

The researched generator chooses Qt executables `pcsx2-qt.exe`/
`pcsx2-qtx64.exe` or legacy `pcsx2.exe`. Qt and 1.6 configuration differ.
Qt proposes `[Folders] MemoryCards=saves/ps2/pcsx2/memcards`, with state
storage either `saves/<system>/pcsx2/sstates` or a monitor-managed local
`sstates` repository. User memory-card mode selects a content-stem `.ps2`,
folder card `Mcdf01.ps2` or shared `Mcd001.ps2`; slot two uses `Mcd002.ps2`.

A content-named card is still a card format, not automatically exclusive game
storage. Existing PS2 game-aware merge adapters are prior art, but actual
card mode, game serial, folder entries, Qt/legacy paths and state identity
must be bound before using them. Whole-card fallback is refused.
Upstream documentation warns that states are not substitutes for memory-card
saves and explains portable mode; it does not establish this installation's
effective generator settings or cross-version compatibility.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Qt/legacy/card-mode research only; actual version/config, disc serial and server mapping needed. |
| Per-game discover/upload/restore without shared-data loss | open | Existing format-aware PS2 adapters require native identity/config binding; current resolver explicitly refuses, no whole-card copy. |
| State slots, compression, version compatibility / N/A | open | Direct/monitor repositories and native serial/CRC/slot/codec must be evidenced for actual version; no N/A claim. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No device/runtime/account or compatible version-pair evidence. |
| Per-variant fixtures and live evidence | automated-only | `ps2/pcsx2/pcsx2` unknown refusal preserves unrelated storage; existing format-aware tests do not establish native acceptance. Live open. |

Sources: [pinned inventory](../sources/README.md),
[researched generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Pcsx2.Generator.cs),
[PCSX2 documentation](https://pcsx2.net/docs/configuration/general/),
[existing save adapters](../../../engine/romm_sync_engine/save_adapters.py).
See [batch evidence](../native-save-evidence.md) for actual verification and
the opt-in seam. Shared PS2 support is not inherited automatically.
