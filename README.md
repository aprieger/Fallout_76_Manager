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

## Game data and extraction

The app provides a local ESM indexer and a configurable normalization pipeline. Obtain game files from your own installation. No Bethesda files or private inventory snapshots are included.

```sh
python -m fallout_manager.cli extract /path/to/SeventySix.esm
python -m fallout_manager.cli extract /path/to/SeventySix.esm --strings /path/to/SeventySix_en.STRINGS
```

The indexer reads 24-byte plugin headers, groups, compressed records and extended subrecords. It stores selected WEAP, ARMO, OMOD, KYWD, COBJ, AVIF, STAT and GLOB records in the `raw_records` SQLite table, preserving subrecord bytes as hex. Re-indexing the same filename replaces that source's index. Localized names require the matching strings file; otherwise editor IDs are used. BA2 extraction is not implemented. Localized strings may be obtained with a compatible archive extractor. FO76Edit and the [fo76-dumps project](https://github.com/FWDekker/fo76-dumps) are useful for inspecting records and validating field interpretations.

**Important** Raw records are not automatically interpreted as complete game stats. OMOD effects, linked records, level scaling, weapon attachment combinations, localized strings and runtime formulas need version-specific decoding and validation. No verified full game catalog is bundled. The normalizer requires explicit mappings, so it cannot yet reconstruct every inventory item's installed mods or guarantee exact in-game projections.

### Normalize verified fields

Create a JSON mapping for your game version. Each record specifies a source FormID, catalog ID, kind, and stats. A stat can be a literal or a typed value read from a subrecord at a byte offset. The following is a **schema illustration** with placeholder IDs and offsets, not verified game data.

```json
{
  "source": "SeventySix.esm",
  "version": "your-game-build",
  "records": [
    {
      "form_id": "0x00001234",
      "id": "SeventySix:00001234",
      "kind": "weapon",
      "stats": {
        "damage": {"tag": "DNAM", "type": "f32", "offset": 0},
        "attacks_per_second": 2
      }
    }
  ]
}
```

Supported field types are `u8`, `u16`, `u32`, `i32`, and `f32`, little-endian. Optional `index` selects a repeated subrecord. Check offsets and units against the actual xEdit record definition before importing.

```sh
python -m fallout_manager.cli normalize mapping.json --output catalog.json
```

The command upserts normalized records into SQLite. The resulting JSON can also be imported from the web interface. Use `--db PATH` before the subcommand to select another database.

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
