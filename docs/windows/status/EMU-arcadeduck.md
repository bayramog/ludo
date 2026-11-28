# EMU-arcadeduck (#154)

**Implemented-automated: effective state root only; per-game support remains open.**
Variant: `zinc` (no manifest core). No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | automated-only | `retrobat_saves.effective_roots` reads the explicitly selected generated INI and resolves `Folders/SaveStates` against the supplied emulator working directory. Exact executable/version and RomM file/platform selection remain open. |
| Discover/upload/restore without unrelated shared data | automated-only | Roots are read-only evidence, not ownership. `storage_capability(shared=True)` explicitly refuses whole containers; per-set save naming and transport wiring remain open. |
| State slots/compression/version compatibility or evidenced N/A | open | Pinned template selects `DeflateDefault` and state backups. No emulator-produced state, complete slot mapping, or compatible version pair was verified; not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No native execution or live RomM session; generic adapter tests are not ArcadeDuck evidence. |
| Fixtures/live evidence for every variant | automated-only | `test_retrobat_saves.py` covers zinc root resolution, overrides and explicit refusal. Live evidence remains open. |

Sources: [RetroBat 8.3.1 settings.ini](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/arcadeduck/settings.ini)
(`SaveStates=savestates`, `SaveStateCompression=DeflateDefault`), and the
[pinned manifest](../sources/es_systems-8.3.1.cfg).
[Comparison generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/ArcadeDuck.Generator.cs)
documents native `<set>_<slot>.sav` / `<set>_resume.sav` and frontend copies.
That launcher revision is **not established as the 8.3.1 binary**; these naming
rules are not enabled in Ludo.

All code is opt-in shared engine code. F2 discovery/launcher selection and F3
identities are retained; no automatic save RPC routing, legacy behavior,
settings migration or shell/background policy changes were made.
