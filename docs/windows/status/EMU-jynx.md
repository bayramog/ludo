# EMU-jynx / #188

**unknown; native save/state implementation remains open.**
Variant: `camplynx`. Dependencies reviewed: #5, #16, #13.

The researched RetroBat generator names `Jynx-Windows-64bit.exe`, runs from
the configured emulator directory and passes `--settings ".\settings.txt"`.
It loads `.bin`/`.tap` content, extracting archives before launch.
It does not establish a per-game save or savestate output root, filename,
slot scheme or format. The author's site confirms Jynx releases, not the
installed Windows binary or a versioned save contract. Tape output and
user-selected snapshots must not be inferred from the input basename.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Executable/config research only; actual version, extracted member and server mapping unverified. |
| Per-game discover/upload/restore without shared-data loss | open | No authoritative effective output/ownership contract; explicit unknown refusal, no directory copying. |
| State slots, compression, version compatibility / N/A | open | No versioned native format/slot evidence; lack of a generator path is not native absence. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No runtime/device/account evidence or compatible version pair. |
| Per-variant fixtures and live evidence | automated-only | `camplynx/jynx` fixture refuses unknown layout without writing; live evidence open. |

Sources: [pinned inventory](../sources/README.md),
[researched Jynx generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Jynx.Generator.cs),
[author's release site](https://jynxemulator.wordpress.com/).
See [batch evidence](../native-save-evidence.md) for source-release uncertainty,
fixture execution and full verification failures. No support/N/A claim.
