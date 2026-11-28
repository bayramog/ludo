# EMU-supermodel / #224

Status: **implemented-automated, acceptance partial**. Variant: `model3`.
Dependencies: #5, #16, #13.

[Pinned 8.3.1 Model3 generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/b4e600bbf4dc9ba021f53cd9553e961fe707ec33/emulatorLauncher/Generators/Model3.Generator.cs)
(not the newer `Supermodel.Generator.cs`) selects `supermodel.exe`, edits
`Config/Supermodel.ini`, and uses the configured emulator directory as CWD.
The generator alone does not establish native save/state filenames.

The second pass pins native source revision
`0d6fdd2c3b011b668e2148519e6e49acb979d2b7`, rather than assuming current master
matches RetroBat's installed binary.
[Windows FileSystemPath](https://github.com/trzy/Supermodel/blob/0d6fdd2c3b011b668e2148519e6e49acb979d2b7/Src/OSD/Windows/FileSystemPath.cpp)
returns CWD-relative `NVRAM/` and `Saves/` as compiled-in paths, not configurable
INI save-directory keys. The pinned launcher fixes CWD to its resolved
`supermodel` folder, including launcher-folder overrides.
[Main.cpp](https://github.com/trzy/Supermodel/blob/0d6fdd2c3b011b668e2148519e6e49acb979d2b7/Src/OSD/SDL/Main.cpp)
uses the native loader's `GetGame().name`: `NVRAM/<name>.nv` and
`Saves/<name>.st0` through `.st9`. Files are native block containers;
opaque envelope transport does not validate their contents or declare codec
compatibility. The source's state/NVRAM file-version checks are not a guarantee
that arbitrary builds or OS pairs can load them.

The shared file-rule table requires caller-evidenced `native_name` and exclusive
per-game ownership. It also checks that name occurs exactly once in the effective
[Config/Games.xml](https://github.com/trzy/Supermodel/blob/0d6fdd2c3b011b668e2148519e6e49acb979d2b7/Config/Games.xml).
It **does not identify a ROM set from an archive basename** or claim that XML
membership proves the archive's CRCs. Actual native-loader selection and RomM
mapping remain caller prerequisites, not fabricated fixture facts.
Both version identity fields must equal the evidenced source revision above;
unidentified, patched or other installed builds remain refused. The source pin
is not an installed executable hash. No backend runtime registration is enabled.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | automated-only | Selected folder/CWD, fixed native paths, exact revision/name and effective game-catalog checks implemented. Live build/hash, native ROM-set selection and mapping remain open. |
| Owned save discovery/upload/restore | automated-only | Exact `.nv` file round-trips without touching another game's NVRAM; no whole-directory fallback. Network/backend wiring remains open. |
| States, slots, compression, compatibility or native N/A | automated-only | All slots 0-9 round-trip opaque block bytes; native decode/load and cross-OS compatibility remain open. No N/A claim. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No live runtime evidence. |
| Fixtures and live evidence | automated-only | Model3 pair covers NVRAM/all ten states, renamed archive vs loader name, unrelated games, folder/INI behavior and unknown/missing/duplicate catalog names. Live evidence open. |

[Shared implementation, inventory and verification](emu-b4-evidence.md).
