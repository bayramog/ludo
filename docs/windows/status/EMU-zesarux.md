# EMU-zesarux (#240)

**Automated explicit snapshot-path diagnostics; transfers unknown.** Research: 2026-11-28.
Dependencies: #5, #16, #13; reuse #9/#12.
Variant: `zxspectrum / zesarux`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Current generator identifies `zesarux.exe` and `.zesaruxrc`; installed version, effective media/config/session overrides and server mapping unverified. |
| Per-game saves without unrelated media/storage | open | No authoritative 8.3.1 save path/ownership rule established. Do not treat selected tape/disk media or an emulator directory as an owned save. |
| State slots/compression/version or native absence | automated-only | Pinned source establishes ZSF, global exit-autosave naming and timestamped quicksaves. Explicit paths/fixed autosave name fixture-tested; ownership and installed-version compatibility remain open. No numbered-slot or N/A claim. |
| Windows/process-active/offline and Linux round trips | open | No device or emulator-produced artifacts. |
| Variant fixtures/live evidence | automated-only | Spectrum variant yields unknown transfers; decoded quicksave/autosave path overrides and missing/invalid settings are fixture-tested without writes. Live evidence open. |

The launcher generator alone is insufficient to prove writable-media
ownership or snapshot compatibility. No inferred `saves/zxspectrum`, production
sync routing, writes or migration. Existing F3 adapters need exact identity and
exclusive/format-aware ownership; backup/recovery/rollback remain open.

Sources: [8.3.1 manifest](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/ZEsarUX.Generator.cs).
Current generator is not proof of the shipped 8.3.1 launcher/runtime version.

## Second-pass source findings

[Native option parsing](https://github.com/chernandezba/zesarux/blob/2ebbbfc214fa76879e8ae06fa13c3a381c0c8e59/src/start.c#L4913-L4916)
accepts `--quicksavepath`; [exit-autosave options](https://github.com/chernandezba/zesarux/blob/2ebbbfc214fa76879e8ae06fa13c3a381c0c8e59/src/start.c#L5207-L5218)
separately accept `--autosnappath` and `--autosavesnap`.
`effective_option_locations` diagnoses decoded, session-effective paths only;
it does not parse `.zesaruxrc`/argv precedence or infer that saving is enabled.
Without an explicit directory it leaves the location unknown.

[Exit autosave](https://github.com/chernandezba/zesarux/blob/2ebbbfc214fa76879e8ae06fa13c3a381c0c8e59/src/snap/snap.c#L171-L190)
uses the global fixed name
[`zesarux_autosave.zsf`](https://github.com/chernandezba/zesarux/blob/2ebbbfc214fa76879e8ae06fa13c3a381c0c8e59/src/snap/snap.h#L70).
This is not a ROM-stem save or exclusively owned game state; no restore is
enabled. [Quicksave creation](https://github.com/chernandezba/zesarux/blob/2ebbbfc214fa76879e8ae06fa13c3a381c0c8e59/src/snap/snap.c#L5435-L5445)
uses `<prefix>-<timestamp>.zsf`, not numbered slots; the initial prefix is
`autosnap`, but it is not treated as an effective session identity.

[ZSF format source](https://github.com/chernandezba/zesarux/blob/2ebbbfc214fa76879e8ae06fa13c3a381c0c8e59/src/snap/snap_zsf.c)
specifies the `ZSF ZEsarUX Snapshot File.` magic and block-level repeated-byte
compression. The native `--zsf-uncompressed` flag exists; this is not ZIP
or a generic compressed-state envelope. No binary parser, dependency-free
transfer or cross-version compatibility is claimed. These source facts are
not a version pin for the installed RetroBat 8.3.1 emulator.

Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
