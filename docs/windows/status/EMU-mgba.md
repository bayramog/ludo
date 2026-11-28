# EMU-mgba / #200

**implemented-automated, partial; no Windows support claim.**
Dependencies reviewed: F0-04 #5, F2-03 #16, F3-01 #13; shared RetroArch
contracts from #145 are not inherited by this standalone runtime.

| Variant | Save / state fixture evidence |
| --- | --- |
| gb: mgba | `.sav`; `.ss0` through `.ss9` |
| gba: mgba | `.sav`; `.ss0` through `.ss9` |
| gbc: mgba | `.sav`; `.ss0` through `.ss9` |
| sgb: mgba | `.sav`; `.ss0` through `.ss9` |

All four select their own effective roots from `[ports.qt] savegamePath` and
`savestatePath` in `config.ini`; stems retain region and punctuation.
The researched generator proposes `saves/<system>` and
`saves/<system>/mgba/sstates`, based on its configured `saves` root.
Those defaults are not assumed by the resolver. mGBA 0.10.5 source uses
`<baseName>.sav` and `<baseName>.ss<slot>`. Multiplayer can use `.saN`;
multiplayer ownership is explicitly refused, not mapped to player one's save.
The second pass checks global `savePlayerId` as well as `[ports.qt]`, with Qt
precedence from `_lookupValue`; it rejects Python-only `[DEFAULT]` inheritance.
Unconfigured/runtime multiplayer still requires caller-established ownership;
the config alone is not evidence that no second window is running.
Slot zero is a filename mapping, not a claim about automatic-save UI semantics.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, config, identity, RomM mapping per variant | automated-only | Source layout pinned to 0.10.5, explicit config/member/version required. Generator names `mgba.exe`/`mGBA.exe`. Installed binary, live generated config and RomM mapping open. |
| Per-game discover/upload/restore; preserve unrelated storage | automated-only | Four variant save/state envelope round trips, backups and unrelated-card sentinel; exact-member and same-stem refusal. Real RomM upload and production wiring open. |
| Slots, compression and version compatibility / native N/A proof | automated-only | Slots 0-9, unknown-version/slot rejection and byte preservation. PNG/raw native serialization is source-documented, not fixture-decoded or live loaded. Cross-version compatibility and any complete extra-save inventory remain open; no N/A claim. |
| Windows round trips, process-active refusal, offline recovery, Linux transfer | open | Writer callback and envelope recovery are automated safeguards only. No device, real account or evidenced cross-OS pair. |
| Fixtures and live evidence per variant; unknown behavior open | automated-only | `NativeRetroBatTests` exercises all four variants. Live/runtime integration remains open. |

Sources: [mGBA 0.10.5 core naming](https://github.com/mgba-emu/mgba/blob/0.10.5/src/core/core.c),
[directory mapping](https://github.com/mgba-emu/mgba/blob/0.10.5/src/core/directories.c),
[state serialization](https://github.com/mgba-emu/mgba/blob/0.10.5/src/core/serialize.c),
[Qt slots](https://github.com/mgba-emu/mgba/blob/0.10.5/src/platform/qt/Window.cpp),
[multiplayer ownership](https://github.com/mgba-emu/mgba/blob/0.10.5/src/platform/qt/CoreController.cpp),
[global/Qt config precedence](https://github.com/mgba-emu/mgba/blob/0.10.5/src/core/config.c),
[researched generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/mGBA.Generator.cs).

See [shared evidence and verification](../native-save-evidence.md) for the
8.3.1 pin, unverified launcher-release correspondence, opt-in contract,
backup/rollback and current second-pass verification.
