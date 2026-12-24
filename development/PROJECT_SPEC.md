# Fallout 76 Manager — Product and Engineering Specification

**Status:** Active source of truth. Update this document when product scope or acceptance criteria change.
**Product scope:** Local inventory import and inspection, plus a game-data-driven equipment/mod calculator. This is not a player build planner or target/encounter simulator.

## Product goal

Import an Invent-O-Matic `itemsmod.ini` export, show the player's weapons with a useful and clearly labeled DPS value, and show the selected weapon's available details. Also retain and display imported armor and power armor inventory with their available stats.

Separately, let the user choose a base weapon, armor, or power armor item from the game catalog, inspect its base stats, and apply compatible ordinary and legendary mods. Recalculate the displayed stats and weapon DPS as selections change. The game files and their curves are the source for catalog calculations, so a game-data refresh can update the underlying data programmatically.

The app should make inventory and catalog equipment easy to browse and understand. It should not require the player to recreate an equipped loadout or configure perks and buffs.

## User workflow

1. Run the app locally and import an `itemsmod.ini` export. Despite the extension, the supported export is JSON.
2. Browse/filter imported weapons, armor, and power armor.
3. See weapons ranked by the app's displayed DPS metric, with missing or unsupported values clearly separated from numeric values.
4. Select a weapon to inspect its imported item-card fields and other available stats.
5. Separately, select a catalog base item, inspect its base stats, and add/remove available compatible mods and legendary mods to see projected stats update.
6. Refresh locally extracted game data after a game update; reimport explicitly when the user wants to replace the inventory snapshot.

## Functional requirements

### Inventory import

- Parse supported Invent-O-Matic equipment entries and preserve character/container context and item-instance distinctions available in the export.
- Include weapons, armor, and power armor. Keep the existing user correction path for uncertain armor versus power armor classification.
- Preserve original imported values and source field names where practical. Do not silently reinterpret exported item-card damage as raw weapon base damage.
- Report invalid files and imports with no supported equipment clearly. Do not replace the current inventory on a failed import.
- Keep game-data refresh separate from inventory import; refreshing the catalog must not replace the user's inventory.

### Weapon list and DPS

- Display imported weapons and a numeric DPS estimate only when its required inputs are available.
- Label the metric and disclose the calculation convention and material omissions. The current `damage × displayed fire rate ÷ 10` calculation is an approximation, not a verified universal combat formula.
- Do not treat missing, invalid, partial, or unsupported DPS as zero. Keep those weapons visible and explain why no comparable numeric value is shown.
- Provide deterministic ordering for equal values and an obvious way to find items by name, character, or container.
- Do not apply catalog mods or legendary effects to imported item-card damage unless evidence establishes what the export already includes; avoid double counting.

### Selected item details

- Selecting a weapon opens a readable detail view containing the imported item-card values and available metadata, including character/container, level, count, legendary star count, damage types, displayed fire rate, range, accuracy, and weight when present.
- Show absent fields as unavailable rather than zero.
- Keep imported observations distinct from catalog-derived or calculated values and label each source.
- Armor and power armor details show available imported resistances and metadata. Do not present a partial physical-resistance value as a complete defensive score.

### Catalog equipment calculator

- Let users select a native catalog base weapon, armor, or power armor item without requiring that it appear in their imported inventory.
- Show the selected base item's stats before any user-selected modifications.
- Offer ordinary and legendary mods associated with the selected base and slot. Enforce known incompatibilities and label uncertain eligibility or unsupported effects; do not imply that a candidate is confirmed compatible when the evidence is incomplete.
- Recalculate and display supported projected stats immediately when the base item, level, or selected mods change. For weapons, update the supported DPS estimate as applicable; for armor and power armor, update supported defensive and other stats.
- Keep base values, selected effects, and projected results distinguishable so users can understand each change.
- Build catalog values from the user's locally extracted Fallout 76 game files. Import/update referenced curve tables programmatically during game-data refresh and connect them to records that use them. Preserve source and version provenance; do not treat a curve point as a final stat without a supported interpretation.
- Surface unsupported record layouts, unresolved curve links, incomplete mod effects, and unknown compatibility in the UI. Do not silently omit a selected effect while presenting the projection as complete.

## Non-goals

- Player loadouts, equipped-build reconstruction, perk-card selection, SPECIAL allocation, mutations, buffs, consumable configuration, or build saving.
- Target selection, boss presets, enemy resistance calculations, weak spots, V.A.T.S. critical simulation, sneak simulation, time-to-kill, or encounter timelines.
- Claims of complete native-game mod compatibility or feature/math parity with Ghoul Earth.
- Treating ESM catalog traces or partial mod eligibility as confirmed gameplay behavior.

## Calculation and evidence policy

- Keep imported item-card observations immutable within an import and separate from derived estimates.
- Identify every derived value as an estimate and document its formula and assumptions in the UI or nearby help text.
- Unknown is not zero. If a metric needs data or mechanics the app does not have, show the item and its available details without inventing a value.
- Do not claim game-verified accuracy without reproducible observations tied to a known game build, item configuration, player state, and measurement method.
- Do not broaden the damage model just because mechanics research exists. Add complexity only when it directly supports the inventory DPS list or the catalog equipment/mod calculator and can be explained to users.

## Engineering requirements

- Calculations for an imported inventory should remain immediate; avoid network services and unnecessary per-item game-record traversal in the list-render path.
- Keep parsing, normalization, ranking, and UI rendering understandable and separable. Use explicit missing/partial status rather than magic numeric defaults.
- Keep the inventory format tolerant of optional and unknown fields so export changes do not discard unrelated item data.
- Keep database changes migration-safe and preserve inventory on catalog refresh or failed import.
- Keep private inventory exports, local databases, and proprietary game files out of version control.
- Keep the interface scannable on desktop and narrow screens, with keyboard-operable selection and visible import/error status.

## Current implementation baseline

- Local Python HTTP server, SQLite storage, and static HTML/CSS/JavaScript UI.
- `fallout_manager/inventory.py` parses JSON-shaped Invent-O-Matic exports despite the `.ini` extension.
- The UI already has inventory filters, an inspector, catalog refresh controls, and a separate partial catalog simulator.
- The catalog simulator already supports selecting base equipment and some catalog mods, but its supported fields/effects and eligibility are partial; selected legendary candidates may be reported as unverified and not applied.
- ESM, BA2, and curve extraction already exist. Curve-based estimates are experimental and do not consistently feed the current DPS output; refresh provenance does not resolve effective archive overrides/load order.
- The current inventory ranking is based on imported damage and displayed fire rate divided by ten. This is only an approximation and excludes reload downtime and target effects.
- Armor/power armor classification partly uses a name heuristic. Imported resistance data is partial.
- ESM/BA2 readers, curve extraction, the catalog simulator, traces, and compatibility evidence exist, but the calculator does not yet provide complete, consistently updated projections across equipment and selected mods.

Treat this baseline as a description of the repository when last reviewed, not a guarantee that every file still matches it. Inspect the current code before implementation.

## Prioritized delivery plan

### Phase 1 — Make inventory display dependable

- Confirm import success/failure behavior and preserve the previous inventory on invalid input.
- Make numeric, missing, and unsupported DPS states explicit; correct sorting so missing values never masquerade as zero.
- Ensure selecting an item exposes its available imported stats clearly, with source labels and unavailable fields handled consistently.
- Keep armor and power armor browsing useful without claiming unsupported defensive rankings.

### Phase 2 — Define the useful DPS metric

- Decide and document whether the primary list metric remains firing-only estimated DPS or adds reload-adjusted DPS.
- If reload-adjusted DPS is added, use only supported timing and capacity inputs; otherwise show the firing-only estimate and its assumptions.
- Validate metric behavior on representative weapon types before describing it as broadly comparable. Unsupported weapon types remain visible with a reason.

### Phase 3 — Improve coverage and presentation

- Complete the catalog calculator flow for selecting a base weapon, armor, or power armor and applying supported ordinary and legendary mods with live projected-stat updates.
- Make game-data refresh update and resolve referenced curves programmatically, while retaining provenance and clearly reporting unresolved/unsupported data.
- Improve weapon-family handling only where it changes the inventory or catalog comparison materially and can be validated.
- Refine search, sorting, detail layout, responsive behavior, and import feedback based on the scoped user flow.
- Keep player loadouts, perk/buff modeling, targets, and encounter simulation out of scope unless the user expands product scope.

## Acceptance criteria

- A user can import a valid export and browse weapons, armor, and power armor without losing item-instance context that the export provides.
- Weapon rows show a correctly labeled numeric estimate when supported and a clear unavailable/partial state otherwise.
- Selecting any item shows its available imported details and distinguishes missing values from zero.
- Failed imports do not destroy the last successful inventory; game-data refresh does not alter it.
- The scoped workflow works without configuring a loadout, perks, buffs, or a target.
- A user can choose a catalog base weapon, armor, or power armor item, see its unmodified stats, and apply supported compatible ordinary and legendary mods to see projected stats update.
- Catalog projections identify their native game-data and curve sources, and clearly mark incomplete or unsupported calculations and compatibility.

## Archived planning material

Older, superseded planning documents are retained under [`archive/`](archive/). They contain useful historical research, but their broader simulator and build-planner goals are not active requirements unless this specification is deliberately revised.
