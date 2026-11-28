# EMU-xm6pro (#235)

**Unknown; no Windows save/state support claim.** Research: 2026-11-28.
Dependencies: #5, #16, #13; reuse #9/#12. Variant: `x68000 / xm6pro`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Current generator identifies `XM6.exe`/`XM6.ini`; installed version, selected writable media/config and RomM mapping remain unverified. |
| Per-game saves without unrelated disks/userdata | open | Generator explicitly notes games write to their disks and retention of extracted media. Ownership, disk filesystem and effective paths unproved; no whole-disk fallback. |
| State slots/compression/version or native absence | open | No authoritative installed-version state filename/slot/format or absence proof established; no N/A. |
| Windows/process-active/offline and Linux round trips | open | No device or emulator-produced artifact; backup/recovery/compatibility unverified. |
| Variant fixtures/live evidence | automated-only | Pinned x68000 variant returns explicit unknown for saves/states. Live evidence remains open. |

Use F3's existing format-aware or exclusive-artifact contracts only after media
ownership is proved. No inferred `saves/x68000`, basename matching, production
sync routing, writes or migration. Rollback acceptance remains open.

Sources: [8.3.1 manifest](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Xm6pro.Generator.cs).
Current generator is not proof of the shipped 8.3.1 launcher or runtime version.

Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
