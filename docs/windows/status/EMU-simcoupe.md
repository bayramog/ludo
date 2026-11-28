# EMU-simcoupe / #217

Status: **unknown, acceptance open**. Variant: `samcoupe: simcoupe`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/SimCoupe.Generator.cs)
selects `simcoupe.exe`, passes content and `-drive1 1 -drive2 0 -autoload yes`,
and uses the emulator directory as CWD. It does not establish an effective
save/state root or prove that modified disk contents are a per-game save.
No ROM/disk image is copied as a save by default.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Launch drive arguments established; native config/storage/version/hash and content mapping unknown. |
| Owned save discovery/upload/restore | open | Modified disk/unit ownership unknown; whole-image fallback refused. |
| States, slots, compression, compatibility or native N/A | open | Native state capability unverified; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | Named core pair save/state refusal retains unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
