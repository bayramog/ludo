# EMU-applewin (#153)

**Unknown: registry/launch overrides and writable disk ownership are unverified.**
Variant: `apple2:applewin`. No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | open | Explicit manifest core retained; registry values, launch overrides, exact binary/build and disk/RomM identity remain unknown. |
| Discover/upload/restore without unrelated shared data | automated-only | Unknown root result and whole-disk/container refusal are tested; no disk-image copy is inferred from a ROM name. |
| State slots/compression/version compatibility or evidenced N/A | open | Snapshot location, complete slot/config naming and runtime compatibility are unverified. Not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No Windows registry/runtime or live RomM execution; no Linux compatibility claim. |
| Fixtures/live evidence for every variant | automated-only | apple2/applewin selection and unknown/shared-storage refusal fixture. Live evidence remains open. |

Sources: [pinned RetroBat manifest](../sources/es_systems-8.3.1.cfg);
[comparison AppleWin generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/AppleWin.Generator.cs)
reads binary ProductVersion, modifies Apple II registry settings and passes
model/disk options. This demonstrates why an assumed portable INI root is not
safe, but that launcher revision is **not verified as the 8.3.1 binary**.

No registry probing from macOS, guessed snapshot folder, shell-specific code,
automatic save wiring or legacy/Linux/Decky behavior change.
