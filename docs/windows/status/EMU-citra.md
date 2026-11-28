# EMU-citra (#164)

**Implemented-automated: effective NAND/SDMC roots; per-title adapter remains open.**
Variant: `3ds:citra-qt`. No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | automated-only | Explicit manifest core selection; generated `Data%20Storage` values and default flags are read without installation fallback. Exact installed version, 3DS title/extdata/SD identity and RomM mapping remain open. |
| Discover/upload/restore without unrelated shared data | automated-only | Whole NAND/SDMC refusal. Existing 3DS `folder_saves` routines are not sufficient to infer ownership, so no bulk copy or guessed per-title restore is enabled. |
| State slots/compression/version compatibility or evidenced N/A | open | Template contains state warning settings, not exact names/slots/compression/build compatibility. No claim of native absence. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live Windows/Citra/RomM session or compatible Linux pair. |
| Fixtures/live evidence for every variant | automated-only | 3ds/citra-qt checks backslash-relative roots, default refusal and exact variant selection. Live evidence remains open. |

Source: [RetroBat 8.3.1 qt-config.ini](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/citra/user/config/qt-config.ini)
sets `..\..\saves\3ds\Citra\nand` and `..\..\saves\3ds\Citra\sdmc`
(doubled backslashes in the source) with `\default=false`. Paths are evaluated
against the caller-supplied emulator working directory.
[Comparison generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Citra.Generator.cs)
rewrites NAND/SDMC; this launcher revision is not verified as the 8.3.1 binary.

Fixtures: `test_retrobat_saves.py`; shared engine opt-in only. No legacy,
installation-wide capability, shell, settings or payload migration change.
