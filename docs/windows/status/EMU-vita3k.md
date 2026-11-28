# EMU-vita3k (#227)

**Unknown; no Windows save/state support claim.** Research: 2026-11-28.
Dependencies: #5, #16, #13; reuse #9/#12. Variant: `psvita / vita3k`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Generator identifies `Vita3K.exe` and `config.yml`; installed version, effective filesystem root, selected user, SFO metadata and server mapping are unverified. |
| Per-game saves without unrelated userdata | open | Source uses `<filesystem>/ux0/user/<user_id>/savedata/<savedata_id>`. **Savedata ID is not necessarily title ID** and may be shared by installed apps; cannot safely infer it from a ROM filename or copy all `ux0`. |
| State slots/compression/version or evidenced native absence | open | No versioned native absence evidence established; no N/A claim. |
| Windows, active-process/offline recovery and Linux round trips | open | No device or emulator-produced round trip; compatible version pairs unknown. |
| Every variant's fixtures/live evidence | automated-only | Pinned `psvita` fixture returns unknown; unproven config resolution raises explicitly. Live evidence remains open. |

The current generator uses `saves/psvita/vita3k` by default, supports
`vita3k_pref_path`, and gives a populated `portable` directory precedence
(`portable/fs`). Source configuration merges command-line settings and overrides
the filesystem root in portable mode. These current rules are **not established
for the launcher/emulator binaries shipped with 8.3.1**, so no YAML parser/default
or directory transfer was enabled. Title-specific configuration also exists.

Reuse F3's `DirectorySaveAdapter` only after exclusive savedata ownership,
user/metadata identity and effective configuration are proved. No production
sync routing, data writes or migration was added; backup/failure recovery and
rollback acceptance remain open.

Sources: [8.3.1 user template](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/vita3k/ux0/user/00/user.xml);
[generator, current pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/vita3k.Generator.cs);
[Vita3K IO](https://github.com/Vita3K/Vita3K/blob/6f8e4e23799bd6200b4ffe9076e8db92862f14b3/vita3k/io/src/io.cpp);
[ownership checks](https://github.com/Vita3K/Vita3K/blob/6f8e4e23799bd6200b4ffe9076e8db92862f14b3/vita3k/app/src/apps_list.cpp);
[configuration precedence](https://github.com/Vita3K/Vita3K/blob/6f8e4e23799bd6200b4ffe9076e8db92862f14b3/vita3k/config/src/config.cpp).
Current source pins are not 8.3.1 runtime compatibility evidence.

Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
