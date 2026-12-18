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
