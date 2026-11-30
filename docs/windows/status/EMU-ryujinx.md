# EMU-ryujinx / #215

Status: **unknown, acceptance open**. Variant: `switch`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Ryujinx.Generator.cs)
selects `Ryujinx.exe`. If `<effective saves>/switch/ryujinx/portable`
exists, it uses that setup root and supplies `-r`; otherwise setup uses
`<emulator directory>/portable`. It configures `Config.json`. These are shared
data roots, not proof that a NAND save container belongs exclusively to a title.
No Eden/Yuzu directory heuristic is reused for Ryujinx.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Conditional portable root established; actual config/native fork/version/hash and title/user mappings absent. |
| Owned save discovery/upload/restore | open | Account/title-aware NAND/container extraction unknown; whole portable/NAND restore refused. |
| States, slots, compression, compatibility or native N/A | open | Native version-specific state capability unknown; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | Switch pair save/state refusal retains unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
