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

The second pass followed the author's download page to the source repository,
research revision `a02560be8a9b6a13b3a5a33de7e032d8f86dc658`.
`UIStrings.cpp` defines `.lynxsnapshot` and `.tap` save-dialog extensions.
`OnSaveStateSnapshot` and `OnSaveTAPFileAs` obtain a user-selected output
file; `SaveState` refuses while the cassette is operating and serializes through
`OutputFileSerialiser`. Native snapshots therefore exist, but neither a
per-ROM automatic destination nor a numbered-slot scheme is established.
The author lists Windows 1.0.8 and Raspberry Pi 1.0.9 separately; the source
revision is not evidence of the installed Windows binary or cross-OS loading.
The existing exact-variant refusal remains necessary without explicit output
identity/ownership. No arbitrary `.lynxsnapshot` file is assigned to a ROM.

| Acceptance item | Status | Evidence / gap |
| --- | --- | --- |
| Executable/version, effective config, identity, RomM mapping | open | Executable/config research only; actual version, extracted member and server mapping unverified. |
| Per-game discover/upload/restore without shared-data loss | open | No authoritative effective output/ownership contract; explicit unknown refusal, no directory copying. |
| State slots, compression, version compatibility / N/A | open | Source settles `.lynxsnapshot`, dialog-selected names and tape-operation refusal; installed version, per-title slot identity and codec/OS compatibility remain open; no N/A claim. |
| Windows round trips, active-owner rejection, offline recovery, Linux transfer | open | No runtime/device/account evidence or compatible version pair. |
| Per-variant fixtures and live evidence | automated-only | `camplynx/jynx` fixture refuses unknown layout without writing; live evidence open. |

Sources: [pinned inventory](../sources/README.md),
[researched Jynx generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/4b51a563bd95e55955c6590706eae4b4c0f089f9/emulatorLauncher/Generators/Jynx.Generator.cs),
[author's release site](https://jynxemulator.wordpress.com/).
[author's source/download links](https://jynxemulator.wordpress.com/download/),
[snapshot and tape output selection](https://github.com/jonathan-markland/Jynx/blob/a02560be8a9b6a13b3a5a33de7e032d8f86dc658/Portable/LynxUserInterfaceModel.cpp),
[native save extensions](https://github.com/jonathan-markland/Jynx/blob/a02560be8a9b6a13b3a5a33de7e032d8f86dc658/Portable/UIStrings.cpp),
[snapshot serialization/tape guard](https://github.com/jonathan-markland/Jynx/blob/a02560be8a9b6a13b3a5a33de7e032d8f86dc658/Portable/LynxEmulatorGuest.cpp).
See [batch evidence](../native-save-evidence.md) for source-release uncertainty,
fixture execution and full verification failures. No support/N/A claim.
