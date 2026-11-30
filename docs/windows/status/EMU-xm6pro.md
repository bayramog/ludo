# EMU-xm6pro (#235)

**Automated delta-name diagnostics; transfers unknown.** Research: 2026-11-28.
Dependencies: #5, #16, #13; reuse #9/#12. Variant: `x68000 / xm6pro`.

| Acceptance item | Status | Evidence / remaining work |
| --- | --- | --- |
| Executable/version, effective config, identity and RomM mapping | open | Current generator identifies `XM6.exe`/`XM6.ini`; installed version, selected writable media/config and RomM mapping remain unverified. |
| Per-game saves without unrelated disks/userdata | automated-only | Official R81 manual establishes sibling `.dlt` naming, including archive-member names; fixture-tested as read-only diagnostics. Media ownership, delta contents and transfer remain open; no disk fallback. |
| State slots/compression/version or native absence | open | Official changelog establishes active-basename quick-state sequences and RLE since R56. Effective active basename, installed-version compatibility and transfer remain open; no N/A. |
| Windows/process-active/offline and Linux round trips | open | No device or emulator-produced artifact; backup/recovery/compatibility unverified. |
| Variant fixtures/live evidence | automated-only | x68000 variant returns unknown transfers; raw/archive `.dlt` naming, colliding member basenames and unsafe/unproved archive members are fixture-tested. Live evidence remains open. |

Use F3's existing format-aware or exclusive-artifact contracts only after media
ownership is proved. No inferred `saves/x68000`, basename matching, production
sync routing, writes or migration. Rollback acceptance remains open.

Sources: [8.3.1 manifest](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg);
[current generator pin](https://github.com/RetroBat-Official/emulatorlauncher/blob/2b713647a29747d7838c66d77abbad95f928028b/emulatorLauncher/Generators/Xm6pro.Generator.cs).
Current generator is not proof of the shipped 8.3.1 launcher or runtime version.

## Second-pass source findings

The [official author page](https://mijet.eludevisibility.org/XM6%20Pro-68k/XM6%20Pro-68k.html)
and its linked
[distribution](https://mijet.eludevisibility.org/XM6%20Pro-68k/XM6%20Pro-68k.7z)
were read without executing the emulator. The package's `Version.txt` is
`261031`, and the changelog's latest entry is Release 81 (261031).
Downloaded archive SHA-256:
`3ee1261233ba79a5fcec9c0259b4204ebb0f8f6c0cd43131c7d73e8c18ad1bd1`.
This is not the binary version installed with RetroBat 8.3.1.

`Reference Manual.txt`, "Delta Files for Floppy Disk Images", states that
changes can remain in the original image or, when they cannot be written back,
be saved on ejection to a `.dlt` beside the image/archive. The basename follows
the **disk image**, not the enclosing archive. Deltas inside archives are
ignored; support can be disabled and some formats do not support deltas.

`xm6_delta_location` derives that candidate name only from an explicitly
selected raw disk or flat archive-member identity. Nested-member naming is
unproved and rejected. Two archives with an equal member basename can resolve
to the same sidecar; tests demonstrate this collision and no data writes.
There is no automatic discovery, archive-stem fallback, exclusivity claim,
delta parser or restore adapter.

`Change Log.txt` R22 introduces non-overwriting sequential quick saves from an
active Save As basename; R31 describes `Example - 123.XM6` and the base
`Example.XM6`. R56 introduces RLE for state files. The active basename is a UI
selection, not a ROM-stem or fixed numbered-slot convention. Later archive/XZ
features do not prove interchangeability of versions or formats. State/media
consistency still requires emulator-produced round trips.

Fixture command: `cd engine && ../.venv/bin/python tests/test_standalone_saves.py`.
