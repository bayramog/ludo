# EMU-rpcs3 / #214

Status: **unknown, acceptance open**. Variant: `ps3`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Rpcs3.Generator.cs)
selects `rpcs3.exe`. `SetupVFSConfiguration` redirects `/dev_hdd0/` to
`<effective saves>/ps3/rpcs3/dev_hdd0` only if that saves parent exists;
otherwise it uses the emulator directory. PSN squashfs can use the mounted
content's `dev_hdd0` instead. The VFS root is shared storage, not a title save.
The generator assigns a savestate shortcut, which is not compatibility proof.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Conditional VFS roots established; actual vfs.yml, user/title/content identity and binary version/hash absent. |
| Owned save discovery/upload/restore | open | User/title extraction and mount ownership unresolved; never restore whole dev_hdd0. |
| States, slots, compression, compatibility or native N/A | open | Shortcut alone does not establish native state format or supported titles; no N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | PS3 pair save/state refusal preserves unrelated bytes; live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
