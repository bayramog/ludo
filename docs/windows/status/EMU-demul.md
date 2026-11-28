# EMU-demul (#168)

**Implemented-automated: configured NVRAM root and shared-card refusal.**
Brief variants: `atomiswave:atomiswave`, `cave`, `dreamcast:dreamcast`,
`gaelco:gaelco`, `hikaru:hikaru`, `naomi2:naomi`, `naomi:naomi`.
No Windows device was used.

| Acceptance item | Status | Evidence / remaining boundary |
| --- | --- | --- |
| Executable/version, effective config, game identity, RomM mapping | automated-only | Reads effective `files/nvram`. **Pinned manifest declares no Demul cores** for the six core-labelled brief variants; those exact selections explicitly fail rather than being silently aliased. Executable/build and RomM mapping remain open. |
| Discover/upload/restore without unrelated shared data | automated-only | Shared VMUs/cards/NVRAM are refused without format-aware ownership. Configured directory resolution is not per-game save discovery; native filenames/board storage remain open. |
| State slots/compression/version compatibility or evidenced N/A | open | Neither complete native slot/layout nor versioned absence proof was established; not N/A. |
| Windows round trips, active-process rejection, offline recovery, Linux transfer | open | No native execution or compatible Linux pair. Existing Dreamcast/Sigil behavior is not Demul-specific evidence. |
| Fixtures/live evidence for every variant | automated-only | Every brief variant is tested: undeclared cores reject; corresponding manifest no-core selections resolve NVRAM. Cave resolves directly. Live evidence remains open. |

Sources: [pinned Demul.ini](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/demul/Demul.ini)
sets `nvram=..\..\emulators\demul\nvram\`; do not guess
`saves/<system>/demul` from inventory. [Pinned manifest](../sources/es_systems-8.3.1.cfg)
is authoritative for selection. [Comparison generator](https://github.com/RetroBat-Official/emulatorLauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Demul.Generator.cs)
rewrites NVRAM to `saves/<system>/demul` and configures VMUs. Its association
with the 8.3.1 binary remains unverified; effective config wins, not either
template or comparison default.

Fixtures: `test_retrobat_saves.py`; no automatic save routing or generic card
copy, no legacy/Linux/Decky change, no settings migration.
