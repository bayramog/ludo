# EMU-eka2l1 / #177

Status: **unknown; support remains open**. Variant: `ngage`, no core.
Dependencies: #5, #16, #13; existing #9/#12/#145 contracts retained.
[Shared evidence](../runtime-save-evidence.md).

8.3.1 supplies `eka2l1/config.yml`. Its `cpu-load-save` option is not proof of
per-game savestates. Comparison generator uses device data under
`<bios>/eka2l1/data` and mount/installation operations. An N-Gage game requires
Symbian application UID and selected emulated device/drive ownership; ROM stem
cannot identify a safe subtree in shared device userdata.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | ngage variant and template established; binary/version, selected device, UID and server mapping unresolved. |
| Per-game discovery/upload/restore, shared-storage isolation | automated-only | Save refusal; never copy complete device/drive userdata. Format-aware per-UID extraction remains open. |
| State slots/compression/version compatibility or native N/A | open | No versioned native slot/codec/absence proof; configuration wording does not establish N/A or support. |
| Windows round trips/process rejection/offline/Linux transfer | open | No Windows execution, offline recovery or compatible transfer pair. |
| Fixtures and live evidence per variant | automated-only | Pinned ngage/eka2l1 selection and both refusals tested; native UID/device and Windows fixtures open. |

Sources: [8.3.1 YAML](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/eka2l1/config.yml),
[comparison generator](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Eka2l1.Generator.cs),
[pinned inventory](../sources/es_systems-8.3.1.cfg).
