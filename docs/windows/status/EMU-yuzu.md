# EMU-yuzu (#239)

**Automated shared-NAND refusal; effective title/account transfers unknown.**
Research: 2026-11-28. Dependencies: #5, #16, #13; reuse #9/#12.
Variant: `switch / yuzu`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, config, identity and RomM mapping | open | `user/config/qt-config.ini` template exists; current generator identifies `yuzu.exe` and portable user paths. Installed fork/build, effective Qt/per-game override precedence, title/account identity and RomM mapping unverified. |
| Per-game saves without unrelated NAND/userdata | automated-only | Ludo explicitly refuses whole-NAND/userdata copying. Existing Switch/Eden helpers are not automatically routed to Yuzu; evidenced account/title extraction and upload/restore remain open. |
| State slots/compression/version or native absence | open | No authoritative versioned native absence proof established for the installed build; no N/A claim or guessed slot convention. |
| Windows/process-active/offline and Linux round trips | open | No device or emulator-produced artifacts; no compatible fork/version pair. |
| Variant fixtures/live evidence | automated-only | Switch/Yuzu manifest fixture returns shared-save refusal and unknown states. Unproved config resolution raises explicitly. Live evidence open. |

The 8.3.1 Qt template leaves NAND/SDMC directory fields empty with their
`\default=true` flags. Current generator configures `<emulator>/user/nand`
and `user/sdmc` and disables the corresponding defaults; that revision is not
tied to the shipped 8.3.1 launcher. Treating blank Qt settings as a resolved root
or treating title/account directories as ROM-basename saves would be unsafe.
No current generator root was silently installed as a default.

Sources: [8.3.1 Qt config](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/yuzu/user/config/qt-config.ini);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Yuzu.Generator.cs).

No production sync routing, data writes or migration; F3 identity/format
contracts remain authoritative. Backup/failure recovery/rollback remain open.
Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
