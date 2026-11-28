# EMU-xenia-canary (#232)

**Automated shared-content refusal and configuration diagnostics only.**
Research: 2026-11-28. Dependencies: #5, #16, #13; reuse #9/#12.
Variant: `xbox360 / xenia-canary`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, config, identity and RomM mapping | automated-only | Selected effective TOML `[Storage] content_root/storage_root` resolves independently. Current generator identifies `xenia_canary.exe`; installed build/config, guest title/profile and RomM mapping open. |
| Per-game saves without unrelated content | automated-only | Shared content bulk transfer explicitly refused. Per-title/profile/container extraction and upload/restore remain open. |
| State slots/compression/version or native absence | open | Canary state support is not inferred from mainline Xenia or native absence; no version compatibility claim. |
| Windows/process-active/offline and Linux round trips | open | No Windows device or emulator-produced artifacts. |
| Variant fixtures/live evidence | automated-only | Canary manifest row and independent config/blank-root fixtures retained. Live evidence open. |

8.3.1 `xenia-canary.config.toml` leaves both storage roots blank and documents
OS-preferred storage versus executable-directory `portable.txt` mode.
Current generator uses `saves/xbox360/xenia/content` shared with other versions;
that current revision is not proof of the 8.3.1 launcher. No root, filename,
title ID, profile ID or savedata container is guessed from the ROM basename.
Missing/blank settings remain unresolved.

Sources: [8.3.1 Canary config](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/xenia-canary/xenia-canary.config.toml);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Xenia.Generator.cs).

No production sync routing, writes or migration; F3 adapters require owned
artifacts. Backup/failure recovery/rollback acceptance remains open.
## Second-pass review

Relative content uses the effective storage root, not launch CWD; if that root
is unknown, relative content stays unresolved. With explicit effective storage,
missing/blank content resolves to its documented `content` child. Automatic
storage-root defaults remain unknown.
The caller must supply session-effective settings: initialization selects the
storage root before `SetupConfig`, so a raw global config alone is not proof.
This rule was checked independently in
[Canary initialization, pinned](https://github.com/xenia-canary/xenia-canary/blob/b85977e21976534e707589614be3730886abc05c/src/xenia/app/xenia_main.cc#L483-L523);
it is not evidence for the installed 8.3.1 runtime or the managed forks.
Fixtures cover this manifest row's diagnostics and relative/unknown bases,
not only its refusal capability.

Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
