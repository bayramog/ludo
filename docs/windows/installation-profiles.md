# Installation profiles and adapter contracts

Installation profiles are distinct from both `HostProfile` (the shell's
deployment facts) and account profiles (`docs/profiles.md`). A stable installation
ID owns frontend identity, installer ownership, runtime identity and explicit
ROM/save/state/metadata roots. RetroBat, user-managed ES-DE and EmuDeck-managed
ES-DE can be inventoried together. This is not a frontend or emulator support
claim; the RetroBat manifest remains an inventory.

Shared Python code in `engine/romm_sync_engine/installations.py` defines
`LaunchAdapter`, `SaveAdapter`, `MetadataAdapter` and their capability gates.
Capabilities report `unknown`/`unsupported`/`available`, evidence
`none`/`automated`/`live`, and a reason. Available requires evidence. The new
integrations remain unknown; there is no legacy-runtime fallback for an
explicitly selected new installation. Discovery, concrete RetroBat launch,
generalized saves and frontend metadata implementations belong to #12, #16,
#13 and #14/#19/#147, respectively.

Both shell transports expose the same backend RPCs: `get_installations`,
`register_installation`, `migrate_installation_settings` and
`rollback_installation_settings`. Registration accepts the `InstallationProfile`
fields as a dictionary, rejects duplicate IDs and overlapping ROM/save/state/metadata
destinations, and requires a connected root. New installations also reject
overlap between their own destinations or with Ludo's configuration directory.
Windows reserved components, trailing-dot/space aliases and device namespaces
are rejected; drive and UNC extended-length spellings are compared with their
ordinary counterparts. Native symlink/junction targets are resolved when
checking overlap. No setup screen was added.
On desktop, `LUDO_INSTALLATION=<id>` binds the installation before account
selection and engine imports. Unknown/disconnected IDs fail explicitly; changes
require a restart. Selecting an integration with no runtime adapter currently
fails backend startup with its explicit adapter error, not a readiness timeout.
Existing desktop and Decky starts without this variable
retain their original behavior and paths. Decky does not implicitly select a
desktop installation.

The inventory is `installations.json` under the existing machine config root.
New installation account state lives in
`installations/<id>/profiles/<account>/`; account registries and machine caches
are also installation-scoped. ROM paths are explicit. Save/state roots receive
an account subdirectory, including `default`. Account removal deletes only that
account's two destinations, never the installation's root. Sharing violations
during new-installation account deletion propagate before removing the registry
entry, so deletion can be retried. Corrupt or unreadable installation account
registries are not silently reset. Equal ROM filenames do not select
configuration or destinations. Disconnection checks also apply after selection,
including to explicitly selected legacy profiles. New installations do not
auto-configure themselves from a detected legacy RetroDECK installation.

Legacy migration is opt-in and idempotent. It inventories existing settings
without moving, rewriting or copying credentials, account state or emulator
files. Empty path settings use existing library defaults, and `~` is expanded
for the inventory only. Legacy emulator-config discovery stays authoritative;
inventory defaults are not proof of emulator save support. Migration does not
force new setup, and the legacy installation retains its effective paths.
If other installations were registered first, migration adds the legacy entry
without replacing them; rollback restores that preceding inventory.

Every inventory update holds the existing native `ProcessLock`, writes an
owner-only temporary file, flushes/fsyncs, and atomically replaces the target.
`installations.rollback.json` contains the previous inventory (an empty
inventory before initial migration). A failed backup or target replacement
propagates the error and preserves the current inventory. A failed target
replacement also restores the preceding rollback snapshot; a failure restoring
that snapshot propagates as well. The temporary descriptor is closed even if
opening its Python stream fails. File contents are fsynced, but directory
metadata durability and power-loss recovery have not been demonstrated.
Rollback validates
and atomically restores the backup; it never restores or edits emulator data.
Stop using an explicit installation before rollback. Neither this inventory
nor the adapter contracts change backend/tray/service lifetime.

The native Windows/Linux CI matrix is
`.github/workflows/installation-profiles.yml`. Local tests use
`python -m pytest -q app/tests/test_installations.py`; they exercise isolation,
coexistence, UTF-8/CRLF migration, failed writes, rollback, process contention,
Windows path aliases, reserved names, disconnection, runtime fallback prevention
and shared RPCs. Windows-native junction/sharing behavior still needs an executed
Windows CI run and device evidence; macOS fault injection is not NTFS evidence.
