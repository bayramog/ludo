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
fields as a dictionary, rejects duplicate IDs and overlapping save/state/metadata
destinations, and requires a connected root. No setup screen was added.
On desktop, `LUDO_INSTALLATION=<id>` binds the installation before account
selection and engine imports. Unknown/disconnected IDs fail explicitly; changes
require a restart. Existing desktop and Decky starts without this variable
retain their original behavior and paths. Decky does not implicitly select a
desktop installation.

The inventory is `installations.json` under the existing machine config root.
New installation account state lives in
`installations/<id>/profiles/<account>/`; account registries and machine caches
are also installation-scoped. ROM paths are explicit. Save/state roots receive
an account subdirectory, including `default`. Account removal deletes only that
account's two destinations, never the installation's root. Equal ROM filenames
do not select configuration or destinations.

Legacy migration is opt-in and idempotent. It inventories existing settings
without moving, rewriting or copying credentials, account state or emulator
files. Empty path settings use existing library defaults, and `~` is expanded
for the inventory only. Legacy emulator-config discovery stays authoritative;
inventory defaults are not proof of emulator save support. Migration does not
force new setup, and the legacy installation retains its effective paths.

Every inventory update holds the existing native `ProcessLock`, writes an
owner-only temporary file, flushes/fsyncs, and atomically replaces the target.
`installations.rollback.json` contains the previous inventory (an empty
inventory before initial migration). A failed backup or target replacement
propagates the error and preserves the current inventory. Rollback validates
and atomically restores the backup; it never restores or edits emulator data.
Stop using an explicit installation before rollback. Neither this inventory
nor the adapter contracts change backend/tray/service lifetime.

The native Windows/Linux CI matrix is
`.github/workflows/installation-profiles.yml`. Local tests use
`python -m pytest -q app/tests/test_installations.py`; they exercise isolation,
coexistence, failed writes, rollback, contention, Windows path aliases,
disconnection, runtime fallback prevention and shared RPCs.
