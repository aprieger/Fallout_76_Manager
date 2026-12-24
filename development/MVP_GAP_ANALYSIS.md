# Fallout 76 Manager — MVP Gap Analysis

**Reviewed:** 2026-12-24
**Basis:** Active product requirements in [`PROJECT_SPEC.md`](PROJECT_SPEC.md), current workspace source, and the running app at `http://127.0.0.1:8080`.
**Purpose:** Identify the minimum work required to satisfy the active spec. This is an implementation assessment, not a claim of game-mechanics validation.

## MVP definition

The MVP has two independent workflows:

1. Import `itemsmod.ini`, browse owned weapons/armor/power armor, inspect imported item details, and show a clearly named approximate weapon DPS metric.
2. Select a catalog base weapon/armor/power armor, inspect base stats, select ordinary and legendary mods, and see supported projections update. Catalog values and curves come from locally extracted game files and refresh programmatically.

The MVP does not need player builds, perks, buffs, target presets, or encounter simulation. It does need to avoid implying that partial, unsupported, or unverified calculations are complete.

## Current running state

- `python -m fallout_manager.server` is serving the page on localhost; `/`, `/style.css`, `/app.js`, `/api/state`, and `/api/refresh` returned HTTP 200 during review.
- The active database has **297 inventory items**: **73 weapons, 141 armor, and 83 power armor**. It has **6,320 catalog records** and an inventory import timestamp of 2026-12-24.
- The inventory UI has category tabs, search, character/container filters, a table, and an item inspector. The page also presents the catalog simulator below the inventory.
- The refreshed catalog reports 4,326 curves. Provenance still reports game build and load order as unknown, and warnings say archive overrides/load order and catalog compatibility are partial.
- Browser automation was unavailable for this review. The running page and data were checked over localhost HTTP; no visual screenshot or browser click-through was performed.

## What already works

### Inventory path

- The browser accepts `.ini`/`.json` and posts the file to the local server.
- `fallout_manager/inventory.py` reads the JSON-shaped Invent-O-Matic format, retains item names, category, character/container, level/count/stars, item-card entries, damage types, resistances, displayed fire rate, range, accuracy, and weight where provided.
- The inventory table filters by type, name, character, and container. Selecting an item fills the inspector with imported metadata and stats.
- Inventory import is separate from game refresh. The database stores inventory import history/provenance and refresh stages game data before publication.
- Rows with no computed DPS display a dash rather than a numeric value. The current calculation is explicitly called estimated firing DPS in the UI and excludes reloads, targets, and conditional effects.

### Catalog and calculator foundation

- The catalog is built from local ESM data and includes weapon, armor, power armor, mod, and legendary records within supported layouts.
- The app imports curve files, links supported curve references, and shows source/provenance details.
- The UI supports selecting catalog base equipment, a level, and mods grouped by returned slot; changing a selection calls `/api/simulate` and replaces the projection.
- The backend checks that selected mods target the selected base and prevents duplicate slots.
- Incomplete mod effects and unverified legendary candidates have warnings. Unverified legendary candidate effects are not applied.
- Refresh from the app exists and is staged; the current database has a successful refresh snapshot.

## Gaps against the spec

### P0 — Required for a trustworthy MVP

1. **The catalog projection is not a complete base-versus-mod comparison.** The UI only shows “Projected stats”; it does not present a clearly separated base-stat panel and a delta/result view. Users cannot readily tell which values came from the base record and what each selected mod changed.
2. **Curve-derived weapon damage does not drive DPS.** The server first calculates stats/DPS from the base damage and selected supported effects, then separately attaches `damage_curve_estimate`. It does not recalculate DPS from that curve result. Native extracted weapons generally have raw `damage` and `attack_delay_seconds`, not normalized `attacks_per_second`, so catalog weapon DPS may be absent even when a level curve point exists.
3. **Weapon DPS semantics differ across the two workflows.** Inventory uses exported card damage × displayed fire rate ÷ 10. Catalog simulation uses explicit attacks/second when present, or fire_rate ÷ 10, while curve estimate is a separate field. The UI needs a single defined catalog DPS contract and explicit labels for the separate imported-item estimate.
4. **Legendary mods are not functionally complete.** Some candidates are shown with unverified eligibility and their effects are intentionally excluded from calculations. Other decoded effects are partial or omit conditional/runtime behavior. The UI correctly warns, but the spec requires adding legendary mods and seeing supported stats update. The MVP must either implement a supported subset end-to-end or mark unsupported choices as unavailable for calculation without implying they were applied.
5. **Catalog curve coverage is not yet a dependable refresh-to-projection pipeline.** Curves are imported and linked, but exact-point-only evaluation has no interpolation, unsupported/missing links remain common, armor curves are not interpreted as final resistance, and archive update precedence is unresolved. Curve provenance is present, but “game-file data updated” does not yet guarantee that projected stats use the effective current values.
6. **Some core stats are absent or partial.** The catalog reader extracts a small weapon field set (damage, capacity, weight, range, attack delay, AP cost), and armor decoding currently focuses on weight and recognizable physical resistance. Damage-type arrays, broader armor/PA resistances, full attack cadence, and many mod operations are not available. The spec requires showing base and updated stats for all three equipment kinds, so supported fields and unsupported coverage need a deliberate contract.

### P1 — Needed to finish the user experience

7. **No explicit empty/loading/error states for calculator data quality.** The UI does show some warnings, but missing base stats, missing curve points, partial selected effects, and unsupported projections need a consistent status and reason in the visible result area.
8. **Inventory rows can still be misleading across weapon families.** Imported displayed rate is converted by `/10` and multiplied by item-card damage. This is acceptable only as a clearly named rough estimate; it can mis-rank shotguns, explosive, charged, melee, and other nonstandard attacks. The list should communicate that limitation and keep unavailable metrics out of numeric ordering.
9. **Armor/PA inventory ranking is limited.** The table header says Physical DR and ranks on damage type `1`; absent physical resistance is shown as unavailable, but the UI does not explain that this is a partial inventory-card value, not total defense.
10. **The current page combines inventory with an extensive simulator/trace workflow.** The simulator is in scope now, but trace and compatibility evidence actions add complexity. A focused calculator panel should keep the basic base/mod/projection flow prominent and reveal diagnostics only when useful.
11. **No visual browser verification was done.** Responsive CSS exists, and table rows support keyboard selection, but actual desktop/narrow-screen presentation, select behavior, long item names, and projection warnings need a browser walkthrough.

## Recommended implementation plan

### Phase 1 — Lock down UI and result contracts

- Define separate data/results for imported observations and catalog calculations. Keep the existing imported-item estimate labeled `Estimated firing DPS (reload excluded)`.
- Define catalog output states: `complete for supported fields`, `partial`, `unsupported`, and `missing`, with a reason list and source snapshot/curve provenance.
- Define base stats, selected-mod contributions, and projected stats as distinct UI sections or a clear before/after comparison.
- For weapon catalog results, state the supported DPS metric and its inputs. Do not infer attacks/sec from attack delay until that conversion is validated for the supported weapon families.
- Preserve items with missing metrics in the inventory; test sorting and category switching so missing is not treated as zero.

**Done when:** A user can tell imported vs catalog-derived values, base vs modified values, and whether each result is incomplete without opening a raw trace.

### Phase 2 — Complete the basic catalog calculator path

- Confirm that every catalog base item shown in the selector has a stable identity and a useful name; filter non-obtainable or unsupported records or label them clearly.
- Make base stats visible immediately on selection for weapon, armor, and power armor.
- Apply supported ordinary OMOD operations consistently and recalculate the relevant displayed stats.
- Use level/curve data only where the native link and value interpretation are supported. Connect curve-derived damage to the catalog weapon DPS calculation rather than showing a disconnected estimate.
- Add a small, explicit supported set of legendary effects whose eligibility, operation, and conditions can be resolved. For candidates that cannot be applied, disable selection or show an unmistakable “not included in projection” status.
- For armor/PA, implement supported resistance channels and mod changes, and show missing channels explicitly rather than projecting a single resistance as a complete armor rating.
- Keep recalculation local/instant for already-loaded records; avoid re-reading full raw ESM traces on each UI selection.

**Done when:** Selecting a base, level, and supported mods visibly changes the appropriate stats and supported weapon DPS; unsupported selections cannot masquerade as applied changes.

### Phase 3 — Make local game-data refresh maintain the calculator

- Ensure refresh extracts or imports the curve set required by indexed records and rebuilds the catalog from that same staged data before publishing.
- Resolve curve links against the refreshed snapshot and report missing/ambiguous curve references and unsupported point domains.
- Preserve source hashes, extraction/model revision, and explicit unknowns for game build and load order. Surface the active snapshot and warnings in calculator settings/details.
- Confirm refresh failure leaves the last working catalog and inventory intact; confirm a successful refresh changes the active catalog/curves together.
- Document the current curve evaluation policy (exact point, interpolation, or none) per stat. Do not add interpolation unless the curve semantics support it.

**Done when:** A user can refresh from local game files and see which current snapshot powers the calculator, with no silent stale curve/catalog mix.

### Phase 4 — Validate and polish the MVP

- Add focused tests for import retention, missing DPS, item selection, mod target/slot validation, effect operations, curve resolution, DPS recomputation, and failed/successful refresh preservation.
- Establish fixture cases from the current local catalog for at least one weapon, armor, and power armor; include base, one ordinary mod, and one supported legendary case where available. Keep synthetic fixtures distinct from in-game validation.
- Do a browser walkthrough at desktop and mobile widths: import, filter, select, switch category, choose base, add/remove mods, and inspect incomplete states.
- Improve labels, units, keyboard focus, long names, and error feedback found in that walkthrough.

**Done when:** The acceptance criteria below pass in the UI and backend, with the evidence status of each calculated field documented.

## MVP acceptance checklist

- [ ] Import a valid export and preserve the current inventory after invalid or empty imports.
- [ ] Show the imported inventory categories and available item details; preserve duplicate item instances and character/container context.
- [ ] Show clearly labeled approximate inventory weapon DPS and never treat missing/unsupported values as zero.
- [ ] Select a catalog base weapon/armor/power armor and immediately show base stats and their source.
- [ ] Select supported ordinary mods and legendary mods by slot; update supported stats and weapon DPS immediately.
- [ ] Identify every unverified, partial, missing, or unsupported selection/result and whether it contributed to the projection.
- [ ] Apply curve-derived values to the calculator only where supported, and ensure derived weapon DPS uses the same final damage value shown to the user.
- [ ] Refresh game data and curves programmatically from local files, publish them as one coherent snapshot, and preserve prior working data on failure.
- [ ] Keep catalog-based calculated values distinct from imported item-card observations.
- [ ] Confirm the scoped flows in a real browser at desktop and narrow widths.

## Explicitly deferred after MVP

- Player loadouts, perk cards, SPECIAL, mutations, buffs, consumables, and build save/share.
- Boss/target selection, resistances in a damage-to-target pipeline, weak spots, crit/sneak simulation, encounter DPS, and time-to-kill.
- Full support for every unique weapon, projectile/DoT/charge/ramp behavior, all effect conditions, and all crafting compatibility rules. Unsupported cases remain visible and must not be represented as complete calculations.
- Full historical catalog snapshots or automatic game archive precedence resolution beyond what is required to label the active source and its uncertainty.

## Files reviewed

- [`static/app.js`](../static/app.js), [`static/index.html`](../static/index.html), [`static/style.css`](../static/style.css)
- [`fallout_manager/inventory.py`](../fallout_manager/inventory.py), [`fallout_manager/sim.py`](../fallout_manager/sim.py), [`fallout_manager/server.py`](../fallout_manager/server.py)
- [`fallout_manager/game_catalog.py`](../fallout_manager/game_catalog.py), [`fallout_manager/curves.py`](../fallout_manager/curves.py), [`fallout_manager/refresh.py`](../fallout_manager/refresh.py), [`fallout_manager/db.py`](../fallout_manager/db.py)
- [`README.md`](../README.md), [`development/PROJECT_SPEC.md`](PROJECT_SPEC.md)
