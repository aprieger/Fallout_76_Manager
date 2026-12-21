# Fallout 76 Manager

A local web workbench for importing Invent-O-Matic equipment snapshots, inspecting and ranking equipment, and testing catalog-defined mods. Python 3.11+ and a modern browser are sufficient. No external services are required at runtime.

## Run

```sh
python -m fallout_manager.server
```

Open http://127.0.0.1:8080. Import your `itemsmod.ini` using the first button. Despite its extension, this format is JSON. The app stores data in `fallout.sqlite` in the working directory. Use `--db PATH` or `--port 8081` to change it. Keep the server on localhost. It has no authentication.

Importing an inventory replaces the previous snapshot after validation. Both player and stash equipment are included across characters. The importer recognizes filter flags 4 and 8; power armor is identified by name and can be corrected in the item inspector. Other inventory categories are omitted. The export's server handles are not Bethesda FormIDs and are not used as stable game record identifiers.

## Reading stats

Inventory stats come from the exported item cards, including installed effects when present. The weapon ranking estimates firing DPS from damage multiplied by displayed fire rate divided by 10. This is an approximation, especially for semi-automatic, charged, melee, explosive and multi-projectile attacks. It excludes reloads, accuracy, target resistance, perks and conditional effects. Armor ranking uses damage type 1 as physical resistance. Other type IDs remain visible without assumed labels. A missing resistance ranks as zero.

## Game catalog from your installation

The simulator lists catalog equipment independently of your inventory. Build the catalog from your own game files first.

```sh
python -m fallout_manager.cli extract "/path/to/Fallout76/Data/SeventySix.esm" --strings "/path/to/SeventySix_en.STRINGS"
python -m fallout_manager.cli build-catalog --source SeventySix.esm
python -m fallout_manager.server
```

Alternatively, read the localization file directly from a supported general BA2 archive. Supply its actual internal path.

```sh
python -m fallout_manager.cli extract "/path/to/SeventySix.esm" --strings-ba2 "/path/to/SeventySix - Localization.ba2" --strings-entry "strings/SeventySix_en.strings"
```

Without localization, names fall back to editor IDs. The BA2 reader currently supports version 1 GNRL archives with uncompressed or zlib entries. It does not yet resolve startup curve tables or patch archive overrides.

### Compatibility and coverage

The builder reads named, playable WEAP and ARMO records from the indexed master. Power armor classification uses referenced keyword names. It includes named records that may be inaccessible through normal gameplay, and some records may represent variants.

Ordinary mods require a matching OMOD form type and base attach point. Mods with unresolved association, filter, dependency or condition fields are excluded. Legendary options require an LGDI applicable form list, matching star slot, matching form type, and its keyword inclusion/exclusion filters. Unsupported template lists are excluded. The server also checks the catalog target list and prevents duplicate slots.

This is a conservative, partial implementation. Game-side crafting restrictions, nested mod dependencies, unique-item restrictions, server rules and other conditions may further limit attachment. Validate results against FO76Edit and the in-game workbench before treating any option as confirmed. Missing options can reflect unsupported rules.

### Stat coverage

The reader extracts supported weapon DNAM fields, armor weight and physical resistance where recognizable, and a subset of numeric OMOD properties. Unsupported effects are marked partial. Level curves, full damage-type arrays, conditional legendary effects, full fire-rate calculation, and archive curve tables remain unimplemented. The simulator shows partial projections and may omit DPS. No real ESM or BA2 was available for end-to-end validation during development.

The indexer stores selected records and raw subrecord bytes in SQLite. Re-index after a game update and rerun the catalog builder. Generated entries are refreshed by source filename. Use `--db PATH` before the subcommand to select a database. See [xEdit's FO76 definitions](https://github.com/TES5Edit/TES5Edit/blob/dev-4.1.5/Core/wbDefinitionsFO76.pas) for the reference layouts.

### Custom normalization

For additional verified fields, create a JSON mapping specifying a FormID, catalog ID, kind and stat definitions. Each stat can be a literal or a typed value read from a subrecord. This schema illustration uses placeholder IDs and offsets.

```json
{
  "source": "SeventySix.esm",
  "version": "your-game-build",
  "records": [
    {
      "form_id": "0x00001234",
      "id": "custom:00001234",
      "kind": "weapon",
      "stats": {
        "damage": {"tag": "DNAM", "type": "f32", "offset": 0},
        "attacks_per_second": 2
      }
    }
  ]
}
```

Supported field types are `u8`, `u16`, `u32`, `i32`, and `f32`, little-endian. Optional `index` selects a repeated subrecord. Verify offsets and units against xEdit before importing.

```sh
python -m fallout_manager.cli normalize mapping.json --output catalog.json
```

## Simulator catalogs

Import a schema-1 JSON document with `schema`, `version`, and `records`. See `examples/catalog.json` for a **synthetic** demonstration. Load it with the Import catalog button or the CLI.

```sh
python -m fallout_manager.cli catalog examples/catalog.json
```

Base kinds are `weapon`, `armor`, and `power_armor`. Provide numeric `damage` and `attacks_per_second` for weapons or `physical_resistance` for armor. Additional scalar stats are displayed. Mod records use kind `mod` or `legendary`, a `slot` string, explicit `targets` containing base catalog IDs, and an ordered `effects` array. Each effect has a `stat`, `op` (add, multiply, or set), and numeric `value`. One mod per kind and slot is allowed. Effects apply in slot display order. Conditional effects and complex game mechanics require additional modeling.

The simulator uses catalog bases for mod selection. Inventory items can be inspected and simulated as recorded, but their installed effects are already included and cannot safely be applied a second time. Catalog records are upserted by ID; records omitted from a later import are retained.

## Tests

```sh
python -m unittest discover -s tests -v
```

The tests cover inventory parsing, SQLite updates, calculation, and synthetic compressed plugin records. Real game-file decoding and game accuracy require validation against your installed build.

## Import level curves

The simulator can import curve JSONs from a version 1 GNRL Startup BA2, or from a folder extracted with B.A.E. Run these commands from the project folder, using your installed files:

```sh
python -m fallout_manager.cli extract "/path/to/SeventySix.esm" --strings "/path/to/SeventySix_en.STRINGS"
python -m fallout_manager.cli import-curves "/path/to/SeventySix - Startup.ba2"
python -m fallout_manager.cli build-catalog
python -m fallout_manager.server
```

Instead of the BA2 path, pass the B.A.E. extraction folder containing `misc/curvetables/json`, or the curve JSON folder itself. Import replaces the existing curve dataset only after validation. Curve paths, points, per-file SHA-256 and BA2 SHA-256 are stored locally. An extracted directory has individual hashes but no archive hash. Re-extract the ESM after upgrading from a version that did not index CURV records. Rebuild the catalog after importing or changing curves.

Choose an equipment level in the simulator. If a weapon's CVT0 links to an imported CURV table with one exact point for that level, the app shows the source point and an estimated damage value with supported mod effects. The point replaces the raw base damage for this estimate. This is an experimental assumption, not a verified formula for every weapon. No interpolation is performed and the raw base value is still shown separately. Unsupported mod effects and default mods may be missing. Missing, ambiguous or unsupported curve links do not produce an estimate.

Armor and power armor CURV links are collected with their source points when present. Their selected CVT0 point can be inspected in the simulator, but it is not automatically interpreted as final damage resistance. Armor damage-type curves, resistance scaling and legendary conditional curves require separate validation. Update archive precedence and load order are not resolved. The game files were not available to validate the importer end-to-end.

## Refresh from the app

Run `python -m fallout_manager.server` and open http://127.0.0.1:8080 on the same computer. Select **Refresh game data** in the header. On the first run enter the Fallout 76 game folder or its Data subfolder, then select **Refresh with these settings**. The folder must contain `SeventySix.esm` and `SeventySix - Startup.ba2`. The successful path is saved in the local database. On later game updates select **Refresh game data** again. Use **Game data settings** to change the folder or optionally supply a B.A.E.-extracted English .STRINGS file. By default, refresh reads English names directly from `SeventySix - Localization.ba2` in the Data folder. A manually supplied strings file takes precedence. Clear the override field to return to automatic archive reading.

The app stages extracted records, curves and catalog in a temporary database and publishes them in a single transaction after successful parsing and source hash checks. Inventory and custom catalog records are preserved. During refresh, the previous catalog remains available. Progress and errors appear at the top. Keep the local app running, allow enough free disk space for a temporary database, and avoid updating the game while refreshing.

The server must run on the machine with the game files. It defaults to localhost and has no login. Direct archive reading is limited to version 1 GNRL BA2 files. Automatic update-archive precedence and complete game mechanic decoding are not yet implemented. If the localization archive is absent, some names are editor IDs. An unsupported or unreadable localization archive stops refresh and preserves the previous database. The optional extracted .STRINGS override can be used if needed. Game catalog matching, simulation and compatibility are partial.

## Inventory history and database upgrades

The application now retains each inventory import and a local copy of the original export. The inspector labels the active import date; existing inventory from before the upgrade is marked date unknown. Game refresh creates a catalog snapshot and does not reimport inventory. The simulator identifies the catalog snapshot used and continues to label its estimates partial. Source hashes do not establish the game build or archive precedence.

Before the first launch after updating, stop the server and back up your database. Retained imports and full catalog/raw/curve snapshots increase database size and can make refreshes take longer. Keep the database and its backups private: inventory exports may contain character information. Detailed upgrade, rollback, provenance and current limitations are in [the data contracts](docs/MILESTONE_1_DATA_CONTRACTS.md).

### Legendary crafting candidates

Some `LGDI` records reference legendary crafting mod collections instead of individual mods. The catalog builder follows supported standard crafting collections and matches their attachment point and target keywords against the equipment. Those matches are shown as **eligibility unverified**, not confirmed workbench options: applicable item lists, restrictions, archive overrides and other game rules may still exclude an option. Check the in-game workbench before relying on a candidate. Selected candidate effects are intentionally **not applied** to projected stats; a warning appears in the simulator and the API reports them under `unverified_mods`. No legendary DPS or state-dependent effect is calculated by this feature.

After updating, use **Refresh game data** or stop the server and rebuild from the raw records already stored in the database:

```powershell
python -m fallout_manager.cli --db fallout.sqlite build-catalog
```

Back up the database first; a rebuild creates another full catalog snapshot and therefore requires additional disk space. If the database is elsewhere, replace `fallout.sqlite` with its path. Unsupported collection layouts, conditions, dependency rules and unresolved target keyword cases remain excluded; a missing choice does not establish that an effect cannot be crafted in game.

## Inspect a game-data trace

Select a catalog item and optional mods in the stat simulator, then choose **Inspect game-data trace**. Default template roots, curve provenance, indexed links, raw operations and unresolved conditions are available in the trace. Use **Compare with this item in simulator** on an imported item to add its card as a manually selected reference; this does not establish an identity or installed-mod match. Fractional exported display range is preserved on new inventory imports when present.

To index ammo, projectile, explosion, effect and leveled-item records added to this version, run **Refresh game data** with your local game files. Previous inventories are not replaced. The trace is partial and does not validate legendary eligibility, final damage, mod operation order, archive overrides or range conversion. See [Milestone 2 trace notes](docs/MILESTONE_2_TRACE.md).

### Save a manually selected inventory configuration

Select an inventory item and choose **Compare with this item in simulator**. Select the catalog base and known mods, check the confirmation and save. The inspector can load that selection while the same inventory import and catalog snapshot remain active. Unspecified slots and actual in-game eligibility are not confirmed. Reimports do not automatically carry selections forward; a changed catalog requires review and reconfirmation. This upgrade adds schema version 2: back up the database before starting the updated app. See [manual configuration notes](docs/MILESTONE_2_MANUAL_CONFIG.md).

### Trace applicable lists and conditions

In **Check another mod’s compatibility evidence**, inspect the related item-list paths, mod collections, raw filters and directly linked recipes. The trace is evidence only and does not evaluate whether conditions pass. Refresh game data to attempt to index newly supported condition-form (`CNDF`) records. See [applicable-list trace notes](docs/MILESTONE_2_APPLICABLE_LIST_TRACE.md).

The compatibility evidence checker searches catalog matches for the selected base by default. Turn on **Include other / unknown targets** to inspect other records. A catalog match is still unverified; the game may apply additional rules. Search options include the target names and Form ID because different mods can share the same display name. The checker does not attach a mod to the simulated build.
