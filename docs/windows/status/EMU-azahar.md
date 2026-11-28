# EMU-azahar (#156)

**Implemented-automated: NAND/SDMC roots; title/extdata attribution remains open.**
Variant: `3ds` (no manifest core). No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | automated-only | Reads generated `Data%20Storage` NAND/SDMC paths, honors final overrides and rejects Qt default flags rather than guessing. Installed version, verified title/extdata IDs and RomM mapping remain open. |
| Discover/upload/restore without unrelated shared data | automated-only | Explicit whole-NAND/SDMC refusal. Existing `folder_saves` 3DS formats are not automatically connected: title category, SD identity and extdata ownership need verified metadata. |
| State slots/compression/version compatibility or evidenced N/A | open | Native state filenames, compression and compatible builds are not established for the installed 8.3.1 package; not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No Windows or live RomM session; no cross-OS permission is inferred from 3DS format reuse. |
| Fixtures/live evidence for every variant | automated-only | 3ds fixture checks both roots and explicit refusal; defaults, drive/UNC paths, config overrides and malformed configs are covered. Live proof remains open. |

Source: [pinned RetroBat 8.3.1 qt-config.ini](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/azahar/user/config/qt-config.ini)
sets `../../saves/3ds/azahar/nand/` and `../../saves/3ds/azahar/sdmc/`
with both `\default=false`. The resolver requires the actual emulator working
directory and effective generated config, not the template's file directory.
[Comparison generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Azahar.Generator.cs)
rewrites these paths and adds a state monitor, but its association with the
8.3.1 launcher binary is unverified.

Opt-in shared engine seam only; installation-wide capabilities stay unknown.
Legacy desktop/Decky behavior, settings and save payloads are unchanged.

Second-pass correction: the pinned template also enables `use_custom_storage`.
Paths are ignored by the emulator when that switch is false, missing (default
false), or reset by `use_custom_storage\default=true`; all three now refuse
resolution rather than reporting unused roots. See [Azahar 2123.1
QtConfig::ReadDataStorageValues/ReadSetting](https://github.com/azahar-emu/azahar/blob/2123.1/src/citra_qt/configuration/config.cpp)
and [the default setting](https://github.com/azahar-emu/azahar/blob/2123.1/src/common/settings.h).
The resolver decodes quoted single paths and doubled backslashes per
[Qt 6.8.3 QSettings](https://github.com/qt/qtbase/blob/v6.8.3/src/corelib/io/qsettings.cpp);
lists, typed values and unimplemented escapes refuse explicitly. These are
source references, not installed-version claims.
