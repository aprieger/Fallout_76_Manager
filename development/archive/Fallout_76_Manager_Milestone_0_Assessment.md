# Fallout 76 Manager — Milestone 0 assessment

**Reviewed:** GitHub `main`, commit [`adeb132f6ba66a1569456a1ad88b2e28f7ee089a`](https://github.com/aprieger/Fallout_76_Manager/tree/adeb132f6ba66a1569456a1ad88b2e28f7ee089a), retrieved for an isolated local review. The reviewed application and test files matched GitHub blob hashes. Prior local checkouts contain other revisions or uncommitted changes and were not modified.  
**Assessment:** Code and synthetic-test review, plus a local HTTP smoke test. This is not in-game validation.  
**Companions:** `Fallout_76_Manager_DPS_Spec.md`, `Fallout_76_Manager_DPS_Implementation_Plan.md`.

## Findings that affect the roadmap

1. **Inventory DPS is a rough firing-only approximation.** The browser calculates exported `damage × weaponDisplayRateOfFire ÷ 10`. It does not calculate reloads, DoT, target resistance, hit chance, criticals, sneak or conditional legendary effects. Some effects may already be reflected in exported damage; the app does not establish which. The formula is not verified against combat for each weapon family. See [`static/app.js`](https://github.com/aprieger/Fallout_76_Manager/blob/adeb132f6ba66a1569456a1ad88b2e28f7ee089a/static/app.js) (`observed`, `rank`) and [`inventory.py`](https://github.com/aprieger/Fallout_76_Manager/blob/adeb132f6ba66a1569456a1ad88b2e28f7ee089a/fallout_manager/inventory.py).
2. **Inventory and catalog are already distinct, but imports are not historical snapshots.** Import parses selected exported fields and replaces every inventory row. There is no recorded import ID, timestamp, raw export, complete installed-mod chain, stable game-instance identity or guaranteed catalog mapping. Manual kind corrections can be lost on reimport. Game refresh preserves the inventory table. A missing/invalid import that yields no supported equipment is rejected. No assumption is made that an item was freshly imported simply because a catalog was refreshed.
3. **The simulator is independent of the inventory list.** It uses catalog bases and catalog target lists for mod selection; the server checks target and duplicate slots. In-game compatibility and operation semantics remain partial. The UI marks mods with unresolved effects as partial but the backend still calculates supported subsets; results are not complete DPS estimates. It returns `partial: true` for every simulation.
4. **The separate curve estimate is not consistently tied to DPS.** `/api/simulate` calculates base stats and possible DPS first, then calculates `damage_curve_estimate` separately using a selected-level curve point. Existing `dps`, if present, is not recomputed from that curve estimate. Native generated bases expose raw `damage` and `attack_delay_seconds`, not normalized attacks per second; therefore DPS may be absent. A manually imported catalog with explicit `attacks_per_second` can yield damage × attacks/second. Neither path models encounter mechanics.
5. **The published range model is provisional, not an independently verified rule.** `range_model.py` uses candidate `0.0468` after tracing supported default/selected mod chains, blocks cases it cannot resolve, and labels output experimental. Its nine baseline tests use synthetic records and expected values, not independent same-build game captures. The card range is not a modeled damage-falloff or hit-chance function.
6. **Refresh already stages work and publishes transactionally.** It hashes sources before/after extraction, stages in a temporary SQLite database, then replaces ESM-derived raw/catalog data and curves in a transaction; custom catalog records and inventory remain. A cached `/api/refresh` response avoids querying a locked database for status. Archive overrides/load order remain unresolved, and no historic catalog snapshots or model revisions are retained.
7. **Missing-data semantics need improvement before trustworthy ranking.** In the browser, an absent armor resistance is converted to zero; missing/invalid weapon DPS can sort as zero through JavaScript's fallback and may display as a dash. Supported partial calculations can still be shown numerically. The planned work should distinguish missing, unsupported and partial from zero and prevent incomplete comparisons.

## Current flow and entry points

| Area | Present behavior | Primary code |
|---|---|---|
| Import | Browser posts Invent-O-Matic JSON; parser accepts equipment flags, extracts item-card entries plus exported damage/rate, derives armor categories partly by a name heuristic; SQLite inventory is replaced. | `static/app.js`, `fallout_manager/server.py`, `fallout_manager/inventory.py`, `fallout_manager/db.py` |
| Ranking and details | Browser derives estimated DPS and physical resistance from imported observations; filters by kind, name, container and character. The inspector shows imported values and a search shortcut to the catalog simulator, not a confirmed instance-to-base mapping. | `static/app.js` |
| Game refresh | Worker reads `SeventySix.esm`, Startup BA2 and optional localization archive or strings override; stages raw records, curves and generated catalog, then publishes. Status is in memory, successful settings in SQLite. | `fallout_manager/refresh.py`, `esm.py`, `ba2.py`, `curves.py`, `game_catalog.py` |
| Catalog and eligibility | Base records, selected fields and a conservative subset of OMOD/LGDI eligibility become catalog entries; complex or unsupported rules are excluded. Full runtime crafting conditions remain unproven. | `fallout_manager/game_catalog.py` |
| Simulation | Server validates targets and duplicate slots, applies supported normalized effects sequentially, optionally evaluates exact curve points and range model; browser displays results and limitations. | `fallout_manager/server.py`, `sim.py`, `range_model.py`, `curves.py`, `static/app.js` |
| Interfaces | Threaded standard-library HTTP server, localhost by default, no authentication; CLI and a static browser UI. | `fallout_manager/server.py`, `cli.py`, `static/` |

## SQLite and migration baseline

`db.connect()` uses `CREATE TABLE IF NOT EXISTS`; no numbered migration system or schema version was found. It defines `app_settings(key,value)`, `inventory(id,data)`, `catalog(id,kind,data,version)`, `raw_records(source,form_id,signature,data)` and `curve_tables(path,source,source_sha256,file_sha256,points)`. JSON columns hold most structured contents. Existing catalog import is an upsert; omitted custom entries are retained. Refresh deletes and replaces records for the named ESM, all curve rows and generated `esm:%` catalog entries in the publish transaction, so previous extracted catalog versions are not retained. Source hashes and latest refresh summary are saved, but versioned snapshot identities, explicit game build and formula revision are absent.

**Recommended first migration:** First add a schema version and backup/rollback guidance; introduce additive import metadata and provenance without rewriting or deleting current data. Preserve legacy rows as observations with unknown import time/build, rather than inventing history. Add nullable source/snapshot/model identifiers and an explicit partial/unknown result contract before attempting full historical catalog snapshots. Preserve current catalog APIs until dependent code is migrated. Verify upgrade on copied old databases, failed migrations, concurrent status polling and inventory preservation. Existing refresh staging can be reused, but true retained versioned snapshots require further design and storage impact evaluation.

## Current coverage matrix

Status describes implementation observed at the pinned commit, not game validation. “Partial” means some supporting fields or estimates exist; it does not mean a complete or game-accurate model.

| Area | Current coverage | Principal gap |
|---|---|---|
| Direct-fire, automatic | Partial: imported card-based firing estimate; custom catalog may use explicit attacks/s. | Card rate conversion, cadence, attack timing and target-specific damage not established. |
| Shotgun / multiple projectiles | Generic card estimate only. | Per-pellet hits, timing, damage channels and resistance. |
| Energy and split damage | Item-card damage type entries preserved when supplied. | Channel-specific combat calculations, mitigation and conversions. |
| Explosive / launcher | Generic card estimate only. | Impact vs blast, projectile behavior, AoE and defenses. |
| Flamer / continuous / DoT | Generic card estimate only. | Contact/tick cadence, duration, stacking and burn. |
| Melee / automatic melee | Generic card rate estimate can be shown when data exist; range model blocks unsupported cases. | Swing/contact timing, stamina, reach and attack modes. |
| Charge / spin-up / damage ramp | No specific DPS model found. | Charge policy, startup, cadence and damage ramp. |
| Standard attachment effects | Partial numeric set/add from supported native OMOD fields; custom catalog also permits multiply. | Nested/default behavior and unsupported operators/conditions; runtime ordering validation. |
| Legendary effects | Partial eligibility extraction and generic supported numeric effects. | State-dependent effects, thresholds, procs, realistic bounds and full compatibility. |
| Reload / ammo over time | No reload-adjusted or finite encounter model found. | Reload timing, partial reloads, ammo availability and event scheduling. |
| Target / hit / range falloff | No DPS target model found; separate experimental range estimate. | Resistance, armor penetration, probability, target location and falloff. |
| Critical / sneak / AP constraints | No encounter DPS model found. | Conditions, frequency, resource usage and validation. |
| Perk cards | No user-selectable combat perk model found. | Intentionally deferred by current project scope. |
| Armor and power armor | Inventory physical-DR ranking and partial catalog fields/curves. | Full resistance/level/mod behavior; power-armor identification is heuristic. |

## Test and smoke baseline

- Python **3.12.16**, Linux, isolated source snapshot: `python -m unittest discover -s tests -v` passed **22/22** tests. Tests include synthetic ESM/BA2 records, curve import, local-name handling, eligibility, range behavior, refresh preservation and cached status. Passing these tests establishes code behavior on fixtures, not a live game formula.
- Started the HTTP server against a temporary empty database; `/` returned 200 and `/api/refresh` reported idle. Imported the supplied `itemsmod.ini` via `/api/inventory`: **246** equipment entries appeared in `/api/state`. Imported the included sample catalog: **5** records; a sample weapon simulation returned a partial result with a DPS field. No inventory names or private details are reproduced here. The temporary database was discarded.
- A local `upload/fallout.sqlite` was visible and inspected read-only for table counts: 246 inventory entries, 2,647 catalog records, 4,326 curve tables and 102,008 raw records. Its build, freshness and relationship to the currently running application were not established. No writes were made to it.
- No `SeventySix.esm`, `SeventySix - Startup.ba2` or localization BA2 was found in the accessible workspace search. Therefore no real-file refresh, real archive precedence check, actual controlled in-game measurement or browser visual test was performed. Synthetic fixture refresh is covered by the existing tests.

## Milestone 0 disposition and next steps

- [x] Inspect published branch, functional entry points and current calculations.
- [x] Record database and refresh behavior, safety limits and suggested additive migration.
- [x] Run existing tests and a local HTTP/import/catalog simulation smoke test.
- [x] Establish an initial coverage matrix and identify accessible inputs.
- [ ] Validate extraction or combat behavior on a known live game build: requires the user's local game files and controlled observations; intentionally deferred to later milestones.

**Recommended Milestone 1 first slice:** Add a schema-version/migration mechanism and explicit inventory import metadata on a copied database, including a truthful legacy “unknown” state. Then label source/assumptions and missing or partial results in the UI before implementing new damage formulas. Preserve existing refresh publication and existing observations while tests cover upgrades and refresh/reimport behavior. No source code was changed as part of this assessment.
