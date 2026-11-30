# EMU-vita3k (#227)

**Automated metadata-selected savedata-path diagnostics; transfers unknown.** Research: 2026-11-28.
Dependencies: #5, #16, #13; reuse #9/#12. Variant: `psvita / vita3k`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Generator identifies `Vita3K.exe` and `config.yml`; installed version, effective filesystem root, selected user, SFO metadata and server mapping are unverified. |
| Per-game saves without unrelated userdata | automated-only | Metadata-selected savedata path is fixture-tested. **Savedata ID is not necessarily title ID** and can be shared by apps; ownership, filesystem-root selection, metadata extraction and transfer remain open. No full `ux0` copy. |
| State slots/compression/version or evidenced native absence | open | No versioned native absence evidence established; no N/A claim. |
| Windows, active-process/offline recovery and Linux round trips | open | No device or emulator-produced round trip; compatible version pairs unknown. |
| Every variant's fixtures/live evidence | automated-only | Pinned psvita fixture returns unknown transfers; explicit filesystem/user/savedata path diagnostics reject unsafe IDs without writes. Unproven YAML config resolution raises explicitly. Live evidence remains open. |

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

## Second-pass source findings

Rechecked `init_device_paths`/`init_savedata_app_path` in the pinned IO source:
the executable expression uses `io.savedata`, even though a nearby redirect
comment says title ID. `vita_savedata_location` now diagnoses
`<effective-filesystem>/ux0/user/<user-id>/savedata/<savedata-id>` from those
three explicit inputs. It validates single portable path components using the
existing F3 helper and has no title-ID or ROM-basename fallback.

The pinned ownership checks compare other installed apps' savedata IDs
case-insensitively and preserve data when metadata cannot be verified.
This diagnostic intentionally does **not** establish exclusive ownership,
scan apps, parse SFO metadata, choose a user, resolve YAML/portable precedence,
or construct a `DirectorySaveAdapter`. The synthetic `SHARED_SAVE` fixture
demonstrates that naming alone cannot justify a per-title transfer. Native
state support and installed-version compatibility remain unknown.

Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
