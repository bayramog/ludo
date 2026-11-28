# EMU-amigaforever (#152)

**Unknown: RP9/container ownership and effective configuration are unverified.**
Variants: `amiga1200`, `amiga4000`, `amiga500`, `amigacd32`, `amigacdtv`.
No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | open | Installed build, selected emulation configuration, package identity and RomM mapping remain unknown. |
| Discover/upload/restore without unrelated shared data | automated-only | All variants explicitly remain unknown; shared disks/containers require a format-aware owned save adapter, not a package/directory copy. |
| State slots/compression/version compatibility or evidenced N/A | open | Exact state locations, package mutation, slots and build compatibility were not established. No native absence claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No installed commercial runtime or Windows/live RomM evidence. |
| Fixtures/live evidence for every variant | automated-only | All five selections and unknown/shared-storage refusals are covered by `test_retrobat_saves.py`. Live evidence remains open. |

Sources: [pinned RetroBat manifest](../sources/es_systems-8.3.1.cfg);
[comparison AmigaForever generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/AmigaForever.Generator.cs)
launches `AmigaForever.exe /f <rom>` and can fall back to Cloanto under
Program Files (x86), but does not establish a save/state root.
The comparison launcher revision is not proven to ship with RetroBat 8.3.1.
No Program Files/user profile fallback was added to Ludo.

No generic RP9/HDD restore, automatic capability promotion, shell branching,
legacy data migration or background policy change.
