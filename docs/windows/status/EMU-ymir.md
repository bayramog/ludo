# EMU-ymir (#238)

**Automated shared-backup refusal and configuration diagnostics only.**
Research: 2026-11-28. Dependencies: #5, #16, #13; reuse #9/#12.
Variant: `saturn / ymir`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, config, identity and RomM mapping | automated-only | Effective `Ymir.toml` path overrides/internal/cartridge image settings read without rewriting them. Current generator identifies `ymir-sdl3.exe`; installed version/disc identity and RomM mapping open. |
| Per-game saves without unrelated backup memory | automated-only | Shared internal/cartridge backup RAM transfer refused. `InternalBackupRAMPerGame=true` invalidates the configured shared-image diagnostic; per-game identity/extraction/upload/restore remain open. |
| State slots/compression/version or native absence | open | 8.3.1 template binds ten UI slots. Current source stores disc-hash directories with zero-based `0.savestate` through `9.savestate`, plus `N-1.savestate` undo copies, using Cereal portable binary. Installed-version disc hash/format compatibility remains unproved; no transfer enabled. |
| Windows/process-active/offline and Linux round trips | open | No device/emulator-produced artifacts; source-level portable serialization is not cross-OS runtime proof. |
| Variant fixtures/live evidence | automated-only | Saturn manifest variant, effective overrides, shared image CWD and per-game-mode refusal fixtures retained. Live evidence open. |

8.3.1's template overrides `BackupMemory` to
`..\..\saves\saturn\ymir\backup`, `PersistentState` to `...\state`,
and `SaveStates` to `...\savestates`; `InternalBackupRAMImagePath='bup-int.bin'`
and per-game mode defaults false. Source returns a nonempty configured image
path directly (relative to CWD); **do not join it to PersistentState**.
The PersistentState fallback applies only when the image setting is empty;
blank diagnostics remain unresolved because installed-version defaults are
not proved.
Second-pass research removed the guessed `default` sentinel entirely:
[settings parsing](https://github.com/StrikerX3/Ymir/blob/1526ade4ca3970002a1b6668fbd1d7f4674f62a5/apps/ymir-sdl3/src/app/settings.cpp#L1251-L1267)
passes override paths directly to
[profile selection](https://github.com/StrikerX3/Ymir/blob/1526ade4ca3970002a1b6668fbd1d7f4674f62a5/apps/ymir-sdl3/src/app/profile.cpp#L94-L103).
A path literally named `default` is not a default-selection marker. Fixtures
cover all override fields, both RAM images and literal names as well as blanks.

Current source per-game names use sanitized disc title/product number (or disc
filename fallback), under `BackupMemory/games/bup-int-<identity>.bin`; cartridge
per-game names also encode capacity. It migrates older name order. These rules
and current generator rewrites are not version-pinned to the 8.3.1 binaries,
so no basename matcher, migration or whole RAM-image restore is enabled.

Sources: [8.3.1 TOML](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/ymir/Ymir.toml);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Ymir.Generator.cs);
[Ymir storage identity source](https://github.com/StrikerX3/Ymir/blob/1526ade4ca3970002a1b6668fbd1d7f4674f62a5/apps/ymir-sdl3/src/app/shared_context.cpp);
[state naming/serialization](https://github.com/StrikerX3/Ymir/blob/1526ade4ca3970002a1b6668fbd1d7f4674f62a5/apps/ymir-sdl3/src/app/services/save_state_service.cpp);
[slot count](https://github.com/StrikerX3/Ymir/blob/1526ade4ca3970002a1b6668fbd1d7f4674f62a5/apps/ymir-sdl3/src/app/services/save_state_service.hpp).

No production sync routing or writes; use existing F3 ownership/format adapters.
Real backup/failure recovery/rollback remain open.
Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
