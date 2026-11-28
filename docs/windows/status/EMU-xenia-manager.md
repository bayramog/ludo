# EMU-xenia-manager (#234)

**Automated shared-content refusal and explicit-config diagnostics only.**
Research: 2026-11-28. Dependencies: #5, #16, #13; reuse #9/#12.
Variants: `xbox360 / xenia-manager / canary`, `/ mousehook`, `/ netplay`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, config, identity and RomM mapping | automated-only | Every manifest core is separately gated. Explicit `[Storage] content_root/storage_root` parsing requires the managed runtime's actual effective config; installed manager/runtime versions and RomM mapping open. |
| Per-game saves without unrelated content | automated-only | Shared content bulk transfer refused for all three cores. Guest title/profile/container ownership and upload/restore remain open. |
| State slots/compression/version or native absence | open | Each fork's native state behavior/version compatibility requires its own evidence. No N/A or cross-core claim. |
| Windows/process-active/offline and Linux round trips | open | No Windows device or emulator-produced artifacts. |
| Every core's fixtures/live evidence | automated-only | All three pinned variants fail closed; parser does not substitute a sibling runtime's config or default roots. Live evidence open per core. |

Current generator selects `Emulators/Xenia Canary/xenia_canary.exe`,
`Emulators/Xenia Mousehook/xenia_canary_mousehook.exe`, or
`Emulators/Xenia Netplay/xenia_canary_netplay.exe`; fork-specific config names
are derived separately. These paths and current shared-content redirection are
not established for the 8.3.1 shipped launcher/manager. Manager-level settings
are not proof of a managed executable's storage location.

Sources: [8.3.1 manifest/core list](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Xenia.Generator.cs).

No production sync routing, writes or migration. Use F3 format-aware ownership
before transfers; real backup/failure recovery/rollback remain open.
## Second-pass review

Each of canary, mousehook and netplay now exercises effective-config
diagnostics, in addition to its refusal fixture. Absolute content overrides
remain readable; relative content stays unresolved rather than using launch
CWD or inheriting standalone Canary's rule for all managed forks. The manager
core name alone does not prove the installed executable's path semantics.
No transfer, default-root inference or cross-core compatibility was enabled.

Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
