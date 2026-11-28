# EMU-applewin (#153)

**Unknown: registry/launch overrides and writable disk ownership are unverified.**
Variant: `apple2:applewin`. No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | open | Explicit manifest core retained; registry values, launch overrides, exact binary/build and disk/RomM identity remain unknown. |
| Discover/upload/restore without unrelated shared data | automated-only | Unknown root result and whole-disk/container refusal are tested; no disk-image copy is inferred from a ROM name. |
| State slots/compression/version compatibility or evidenced N/A | open | Upstream v1.30.21.0 proves YAML v2 snapshots and a fallback name, but effective mounted-media/registry paths, complete slot selection and installed-build compatibility remain unverified. Not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No Windows registry/runtime or live RomM execution; no Linux compatibility claim. |
| Fixtures/live evidence for every variant | automated-only | apple2/applewin selection and unknown/shared-storage refusal fixture. Live evidence remains open. |

Sources: [pinned RetroBat manifest](../sources/es_systems-8.3.1.cfg);
[comparison AppleWin generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/AppleWin.Generator.cs)
reads binary ProductVersion, modifies Apple II registry settings and passes
model/disk options. This demonstrates why an assumed portable INI root is not
safe, but that launcher revision is **not verified as the 8.3.1 binary**.

No registry probing from macOS, guessed snapshot folder, shell-specific code,
automatic save wiring or legacy/Linux/Decky behavior change.

Second-pass authoritative evidence:
[AppleWin v1.30.21.0 SaveState.cpp](https://github.com/AppleWin/AppleWin/blob/v1.30.21.0/source/SaveState.cpp)
defines fallback `SaveState.aws.yaml`, YAML snapshot header version 2 and
`Snapshot_UpdatePath`'s `.aws.yaml` suffix. Default filename/path selection
prioritizes an inserted hard disk over floppy media, and updates on media
insertion/ejection. Consequently a ROM filename alone cannot establish which
mounted image owns the snapshot. The same source rejects old `.aws` v1 states
and directs conversion through AppleWin 1.27; no automatic migration or
byte-compatibility assumption is enabled here. These settle native naming/
format facts for that source version, **not the effective RetroBat install or
exclusive game ownership**. Existing selection/refusal fixtures remain the
safe behavior until mount/config provenance is available.
