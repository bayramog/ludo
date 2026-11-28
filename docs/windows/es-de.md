# ES-DE adapter

This is an opt-in shared engine/backend adapter, not a Windows support
announcement. It targets the documented ES-DE **3.1.1** format. It does not add
a frontend picker, migrate installation profiles, download media, or install
external synchronization scripts. Those callers depend on #9, #14 and #146.
Existing Linux desktop/Decky behavior is unchanged without configuration.

## Configuration and resolution

With Ludo stopped, back up the active profile's `settings.ini` and add:

```ini
[ES-DE]
executable = F:\ES-DE\ES-DE.exe
home =
working_directory =
```

`executable` is explicit: no registry scanning or guessing between installations.
`home`, when nonempty, represents ES-DE's `--home` argument, **not** its data
directory. Otherwise the first line of executable-adjacent `portable.txt`
resolves relative to the binary; an empty marker uses the binary directory.
Without either override, the user's home applies. The data directory is always
`<effective-home>/ES-DE`, and default ROMs are `<effective-home>/ROMs`.
Missing executable/home, malformed XML and ambiguous paths fail explicitly.

The adapter reads `ES-DE/settings/es_settings.xml` (including ES-DE's
multiple-root XML settings format). `ROMDirectory` and `MediaDirectory` support
`~` and `%ESPATH%`; system paths additionally support `%ROMPATH%`. Unqualified
relative settings require `working_directory` to match the actual frontend
launch directory. Windows drive-relative paths are rejected. Old data-root
`es_settings.xml` requires ES-DE's own migration; Ludo never migrates it.

Bundled Windows systems are read from
`<binary>/resources/systems/windows/es_systems.xml`. Custom
`<data>/custom_systems/es_systems.xml` definitions replace whole systems,
not individual fields. The first definition in each file wins.
`<loadExclusive/>` skips bundled systems. Incomplete definitions fail
diagnostics rather than being silently accepted.

The shared `inspect_es_de()` RPC reports resolved paths, systems and the
explicit `automated-only`/`not-configured` evidence and external-sync states.
Configuration remains in the active **user** profile; this is not the
multi-installation profile contract requested by #9.

## Metadata and media contract

`es_de.preview(installation, system, source, games)` accepts completed local
ROM paths and records shaped as:

```python
{"id": 42, "path": "/absolute/local/ROMs/snes/Game.sfc",
 "metadata": {"name": "Game", "desc": "Description"}}
```

`source` must be a stable, non-secret RomM server identity, supplied by the
managed-export caller. Supported descriptive fields are `name`, `desc`,
`rating`, `releasedate`, `developer`, `publisher`, `genre`, and `players`;
values are XML strings, rating is 0..1 and dates use `YYYYMMDDTHHMMSS`.
Statistics, favorites, custom fields, folders and emulator overrides are
preserved. Existing user fields are not adopted. Later edits or deletion of
owned fields are reported as conflicts and never overwritten.

ES-DE gamelists live at `<data>/gamelists/<system>/gamelist.xml`, never next to
ROMs. Game paths start with `./` and are relative to the **system's resolved
ROM root**, including a custom root. Legacy `<image>`/`<video>` fields are not
exported: ES-DE finds media by filename at
`<media>/<system>/<media-kind>/<subfolders>/<ROM-basename>.<extension>`.
`Installation.media_path()` exposes that destination without writing media.
Export therefore cannot damage user images or delete stale media.

`export_es_de(system, source, games)` returns a preview token. Calling it again
with that token and `frontend_closed=True` commits the reviewed snapshot;
changed input or XML/ledger snapshots invalidate the token. No UI invokes it
automatically yet. A source collision, duplicate path/identity, rename,
missing ROM or out-of-system path fails explicitly. Omitted games are retained:
removal/rename decisions and completed media downloads belong to #14, not this
adapter. There is no reverse metadata sync to RomM.

## Write safety and rollback

**Close ES-DE first.** ES-DE's documentation warns that externally editing
gamelists and using Reload can corrupt data. Commits require explicit closure
and refuse a detected ES-DE process. The native Ludo process lock serializes
exporters; it cannot lock out ES-DE itself, so do not reopen the frontend during
export. Changed snapshots are detected, but this is not a concurrent-live-editor
protocol.

Each gamelist has a version-1 `.ludo-esde.json` ownership ledger, a
`.ludo-esde-backup.json` containing the preceding XML/ledger pair, and a
persistent `.ludo-esde.lock`. A durable `.ludo-esde-pending.json` journal guards
the two-file transaction. Each replacement uses a same-directory staged,
flushed/fsynced file. Ordinary write failure rolls back and still reports
failure. An interrupted transaction blocks further previews/writes until
`rollback_es_de(system, frontend_closed=True)` recovers it. The same RPC
restores the last successful export. Foreign edits block rollback instead of
being overwritten. Keep these sidecars with portable data when relocating.

Rollback of this opt-in integration is disabling/removing `[ES-DE]` in the
backed-up active profile settings. Existing emulator and download paths are
never rewritten. No installation settings migration is introduced.

## Launch boundary and evidence

When no explicit core is supplied, configured ES-DE systems select their
default RetroArch core or their system/game alternative-emulator label.
Ludo's explicit core pin takes precedence. The adapter supports documented
`%CORE_RETROARCH%` `.dll`/`.so`/`.dylib` commands only and fails rather than
substituting a guessed core for an unavailable or standalone selection.
It never executes command strings from XML.

The resolved core enters the existing shared `build_launch_command` path,
including per-user save/state overlays and resume slots. No save paths are
inferred from frontend metadata. Multi-installation ownership and external
launch save mapping remain dependencies, not proven capabilities.
Native games, storefronts, source ports and fantasy-console integration are
out of scope. RetroBat inventory is not a support claim. No service, tray,
startup registration or backend lifetime policy is added.

Synthetic fixtures run via `engine/tests/test_es_de.py` and
`app/tests/test_es_de_rpc.py`; `.github/workflows/es-de.yml` schedules native
Ubuntu/Windows tests on Python 3.11 and 3.13. Scheduling is not CI execution
evidence. Live Windows 11 x64 ES-DE/emulator testing is still required; see
[F4-03 status](status/F4-03.md).

Pinned sources, read on 2026-11-28:

- [ES-DE 3.1.1 installation/schema/event-script guide](https://gitlab.com/es-de/emulationstation-de/-/blob/v3.1.1/INSTALL.md)
- [ES-DE 3.1.1 user guide](https://gitlab.com/es-de/emulationstation-de/-/blob/v3.1.1/USERGUIDE.md)
- [Portable precedence in main.cpp](https://gitlab.com/es-de/emulationstation-de/-/blob/v3.1.1/es-app/src/main.cpp)
- [System-root-relative gamelists](https://gitlab.com/es-de/emulationstation-de/-/blob/v3.1.1/es-app/src/GamelistFileParser.cpp)
- [Filename-based media resolution](https://gitlab.com/es-de/emulationstation-de/-/blob/v3.1.1/es-app/src/FileData.cpp)
- [Windows system definitions](https://gitlab.com/es-de/emulationstation-de/-/blob/v3.1.1/resources/systems/windows/es_systems.xml)
