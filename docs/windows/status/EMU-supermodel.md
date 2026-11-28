# EMU-supermodel / #224

Status: **unknown, acceptance open**. Variant: `model3`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 Model3 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Model3.Generator.cs)
(not the newer `Supermodel.Generator.cs`) selects `supermodel.exe`, edits
`Config/Supermodel.ini`, and uses the configured emulator directory as CWD.
The generator does not establish per-title NVRAM/state directory overrides or
native short-name ownership. No default `NVRAM`/`Saves` path is guessed.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Release-specific generator identified; actual native config/version/hash and short-name mapping absent. |
| Owned save discovery/upload/restore | open | Native per-driver NVRAM ownership unverified; shared whole-tree fallback refused. |
| States, slots, compression, compatibility or native N/A | open | Native roots/slots/codecs and version pairs unverified; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | Model3 pair save/state refusal retains unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
