# Data provenance and compatibility contracts

Schema version 1 uses SQLite `PRAGMA user_version`. Migration from an unversioned database runs in a single transaction, under a write lock, and keeps current tables. A database with a newer schema is refused. A migrated inventory/catalog has unknown original dates, build, load order and decoder version; no date is invented.

## Storage and identity

- `inventory` remains the active normalized inventory for existing APIs. `inventory_imports` records a monotonically allocated import ID, UTC time, SHA-256 of the UTF-8 source text, original export and active flag; `inventory_observations` holds the normalized rows at import. Legacy imports have null time/hash/source. The source export can contain private character and inventory data: the database, backups and snapshots should be treated as private.
- `catalog`, `raw_records` and `curve_tables` remain the active working data. `catalog_snapshots`, `snapshot_catalog`, `snapshot_raw_records` and `snapshot_curves` retain each published catalog and extracted records/curves. Metadata includes file hashes, extractor module hashes and localization source for game refreshes, with game build and load order explicitly unknown. Legacy data receives a snapshot with unknown source metadata. Custom catalog imports create a catalog snapshot but do not prove their input data is from a game build.
- A catalog snapshot identifies a stored dataset, not a game build, model certification or runtime-equivalent load order. Full copies of raw records and curves are retained for reproducibility; refreshes and upgrades need extra disk space and may take longer. No retention/pruning UI or historical snapshot browser is implemented. The active import and snapshot metadata are exposed by `/api/state` and simulation responses. Imported source and historical rows are addressable in SQLite, not yet via a history UI.
- Imported item identity is the database row within an import, not a proven stable game instance. Mapping to a catalog entry or installed OMOD chain is unknown until separately established. Manual kind correction updates the active inventory row and does not rewrite the original observation.

## Configuration, scenario and result contract

These are design contracts for future work, not claims that the current application stores or calculates complete scenarios:

- Configuration: `{base_id, level, mod_ids, ammo_id, inventory_import_id?, observation_id?, mapping_status}`; missing mod IDs or uncertain mappings remain unknown, not empty/confirmed.
- Scenario: `{duration_seconds, target, distance, hit_model, player_state, attack_policy}`. Units and unknown/unsupported inputs must be explicit. User perk-card bonuses remain out of scope.
- Result: `{metric, value, unit, status, assumptions, missing_inputs, catalog_snapshot_id, inventory_import_id?, model_revision}`. Status values are `raw`, `interpreted`, `estimated`, `validated`, `partial`, `missing`, `unsupported`, or `ambiguous`; validation applies only to the recorded build/scenario.
- The legacy simulator currently returns `status: partial`, an assumptions list, `model_revision`, and active source metadata. It does not persist scenario/result records or cache computed results, so there is no derived-result cache to invalidate. Historical snapshots retain data, not historical model executions. A later model must include snapshot/model revision in cache keys and invalidate affected results when sources or formulas change.

## Upgrade and rollback

1. Stop the local server and make a copy of `fallout.sqlite` and any SQLite `-wal` and `-shm` files, or use SQLite's backup API while the database is open. Store the backup privately. Ensure enough free disk space for the migration, retained snapshots and a staged refresh.
2. Start the updated server normally. Its first connection applies the migration atomically. If migration fails, it rolls back; read the error and preserve the backup.
3. To roll back the application, stop it and restore the **pre-upgrade backup** alongside the old application version. Restoring discards imports and refreshes performed after that backup. Do not use an older application to write to a newer database.
4. A failed game refresh leaves the previous active data and snapshot in place. A new game refresh does not update the imported inventory; reimport `itemsmod.ini` to create a new inventory observation.

Actual game behavior, archive override precedence and user-installed game build are not established by these changes. See the DPS and mechanics specifications for later validation requirements.
