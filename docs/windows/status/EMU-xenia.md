# EMU-xenia (#231)

**Automated shared-content refusal and configuration diagnostics only.**
Research: 2026-11-28. Dependencies: #5, #16, #13; reuse #9/#12.
Variant: `xbox360 / xenia`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, config, identity and RomM mapping | automated-only | Read `[Storage] content_root/storage_root` from selected effective TOML. Current generator identifies `xenia.exe` and portable mode; installed version, title/profile identity and server mapping open. |
| Per-game saves without unrelated content | automated-only | Explicit Ludo refusal of bulk content storage, which includes saves/profiles/DLC. Title/profile/container-aware extraction/upload/restore remains open. |
| State slots/compression/version or native absence | open | No versioned native state absence/compatibility proof established; no N/A assertion. |
| Windows/process-active/offline and Linux round trips | open | No device or emulator-produced round trip. |
| Variant fixtures/live evidence | automated-only | Manifest variant and explicit/blank/missing storage keys exercised; no filesystem writes. Live evidence open. |

The 8.3.1 template leaves both roots empty. Its comments specify `content`
under the storage root, and OS-preferred storage unless `portable.txt` selects
the executable directory. There is no safe unconditional `saves/xbox360`
default. Empty settings remain unresolved rather than inferring a user's
Documents directory or copying a sibling runtime's content.
The current generator redirects shared content to
`saves/xbox360/xenia/content`, but its revision is **not established as the
8.3.1 shipped launcher**. Only explicit effective settings are resolved.

Sources: [8.3.1 config](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/xenia/xenia.config.toml);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Xenia.Generator.cs).

No production sync routing or migration. Existing F3 shared-format refusal
remains authoritative; real backups/failure recovery/rollback remain open.
## Second-pass review

Corrected relative `content_root`: it is relative to the effective storage
root, **not launch CWD**. An explicit relative `storage_root` uses launch CWD;
without an evidenced storage root, relative content remains unresolved.
When storage is explicit, a missing/blank content root resolves to its
documented `content` child. Automatic storage-root selection remains open.
Inputs must describe the effective
session settings, not merely a pre-launch global config: source calls
`SetupConfig` after initial storage-root selection.

Source: [mainline initialization, pinned](https://github.com/xenia-project/xenia/blob/95a5c3ee250f80c3b9d139658649d9ffb6db3eec/src/xenia/app/xenia_main.cc#L410-L447).
This source pin is not installed-version or cross-fork compatibility evidence.
Fixtures now exercise path diagnostics for this literal manifest row, relative
content with/without a storage base, whitespace, malformed sections and
unchanged config bytes.

Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
