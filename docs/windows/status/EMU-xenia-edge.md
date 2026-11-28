# EMU-xenia-edge (#233)

**Automated shared-content refusal and configuration diagnostics only.**
Research: 2026-11-28. Dependencies: #5, #16, #13; reuse #9/#12.
Variant: `xbox360 / xenia-edge`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, config, identity and RomM mapping | automated-only | Explicit effective TOML `[Storage] content_root/storage_root` is read without another runtime fallback. Current generator identifies `xenia_edge.exe`; installed build, effective per-game overrides, guest identity and server mapping open. |
| Per-game saves without unrelated content | automated-only | Bulk content storage explicitly refused; title/profile/container-aware discovery/upload/restore remains open. |
| State slots/compression/version or native absence | open | Edge state availability/format/compatibility cannot be inferred from Canary or mainline. No native N/A claim. |
| Windows/process-active/offline and Linux round trips | open | No Windows device or emulator-produced artifacts. |
| Variant fixtures/live evidence | automated-only | Edge manifest variant and independent effective/blank-path fixtures exercised. Live evidence open. |

8.3.1 `xenia-edge.config.toml` leaves roots blank with documented storage-root
and `portable.txt` behavior. Current generator shares
`saves/xbox360/xenia/content` and handles Edge game configs, but is not tied to
the shipped 8.3.1 launcher revision. The caller must supply the actual selected
effective configuration and launch CWD. Blank settings stay unresolved; no
content directory is copied and no cross-fork state compatibility is asserted.

Sources: [8.3.1 Edge config](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/xenia-edge/xenia-edge.config.toml);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Xenia.Generator.cs).

No production sync routing, writes or migration. F3 ownership and
backup/recovery/rollback acceptance remain open.
## Second-pass review

An explicit absolute content root is diagnosed, but a relative content root
now remains unresolved: neither CWD nor mainline/Canary storage-base behavior
is established for this fork by the cited template. This fixes the previous
unsupported CWD assumption without borrowing another runtime's rule. The Edge
manifest row now exercises its own effective-config diagnostic fixture and
unknown-relative-root behavior; no transfer or compatibility was enabled.

Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
