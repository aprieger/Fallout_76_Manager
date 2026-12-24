# Fallout 76 Manager: Weapon DPS and Encounter Simulation Specification

**Status:** Proposed design and research plan; not a claim that the application already implements or validates these mechanics.  
**Scope:** Inventory investigation and catalog simulation for Fallout 76 weapons. Perk cards and perk bonuses are deferred.  
**Companion:** `Fallout_76_Weapon_Mechanics_Spec.md` describes weapon families and research requirements; this document specifies the DPS product, data flow, and acceptance criteria.  
**Research reference:** rng-76 repository at commit `03b794f5239013672e9c0cc4eca6baef0b8508a2` (2024-11-30); historical reference, not a current game-data authority.

## 1. Goals and boundaries

Provide understandable, reproducible estimates for an equipped weapon against a specified target and encounter. Compare weapons under the same scenario, including firing, reload, ammunition, conditional legendary effects, and supported damage mechanics. Show a conditional low-to-high range when user state is not specified, without implying every combination of effect extremes is attainable.

Offer both a player-inventory investigation view and a separate catalog-based simulator, with compatible attachments and legendary effects. Continue sourcing inventory item-card observations from the player's `itemsmod.ini`; do not silently replace those observations when the native game catalog is refreshed. Use the refreshed catalog as separately attributed configuration and modeling evidence.

Do not implement perk selection or perk-card bonuses in the initial release. Keep an extension point for future perks without presuming their stacking rules. Other player state and character effects may be modeled only when explicitly supplied and supported. No estimation should be described as verified until its game build, inputs, formula, and observation have been validated.

## 2. What rng-76 contributes

The [historical calculator source](https://github.com/akarnokd/rng-76/blob/03b794f5239013672e9c0cc4eca6baef0b8508a2/weapons.html) contains examples of weapon and attachment catalogs, conditional legendary inputs, separate damage channels, resistance comparisons, and distinct DPS and DPS-with-reload views. Its reload calculation uses a magazine/cadence/reload-time cycle, including a special path for individually loaded rounds. Its data and calculation branches include patch-dependent values; for example, its historical Aristocrat's implementation uses a caps threshold and maximum bonus. These are leads to investigate, not rules or values to import unquestioned.

Useful patterns: show assumptions beside results; compare like-for-like target scenarios; separate damage types; retain patch-aware behaviors; distinguish firing-only and reload-adjusted metrics. The hard-coded dataset and simplified reload model cannot establish today's game behavior, finite-encounter timing, DoT stacking, server effects, or all weapon-specific mechanics. The repository is [Apache-2.0 licensed](https://github.com/akarnokd/rng-76/blob/03b794f5239013672e9c0cc4eca6baef0b8508a2/LICENSE); if code or data is copied or adapted, review and fulfill its license and attribution requirements. Independent implementation based on validated evidence is preferred.

## 3. Data sources and extraction

| Source | Purpose | Requirements and limits |
|---|---|---|
| `itemsmod.ini` | Owned instance identity, exported card values, location and whatever configuration/state the export actually includes. | Immutable imported snapshot with import time, source version when known, and unknown fields preserved. Never assume its damage is a raw base or that all installed mods and player bonuses are visible. Reimport explicitly to update observations. |
| Effective `SeventySix.esm` and applicable records | Identities, links, raw weapon fields, keywords, mods, conditions and effect descriptions. | Preserve raw fields, record types, Form IDs, version, paths, links and decoder revision. Decode only supported layouts and operation types. |
| Effective game archives, including `SeventySix - Startup.ba2` | Curves, tables, and other files the records reference; localization comes from applicable localization archives. | Resolve actual paths and effective override/load precedence when established; keep archive and entry identity, hashes and curve domain. A curve point is not automatically a final damage value. |
| In-game controlled measurements | Actual card values, shot and reload timing, damage events, state-dependent behavior. | Capture build, known full configuration, scenario, sample count, relevant player state and measurement uncertainty. Card display and combat observations are distinct. |
| Published references and historical calculators | Research leads and documented game changes. | Record date, revision and provenance; do not treat a historical formula as current validated truth. |

Candidate link graph, **subject to actual record links and supported decoders**: `WEAP → OBTS/OMOD → nested OMODs`, `WEAP → CVT0/CURV → archive curve`, and `WEAP → AMMO → PROJ → EXPL`; effects may involve `ENCH`, `MGEF`, `PERK`, `AVIF`, `DMGT`, keywords, and conditions. A `PERK` record can implement a weapon effect and may be relevant to extraction even though user-selectable perk cards are excluded. Animation and runtime behavior may reside outside these records or depend on server logic; extraction alone is not proof of execution order.

Each refresh imports into a versioned staging snapshot, checks completeness and integrity, and atomically promotes a successful snapshot. Record source build when known, file/entry hashes, effective load order or an explicit unknown, extraction timestamp and decoder revision. Failure leaves the last good catalog intact. Changed dependencies invalidate affected interpretations and cached calculations; never mutate existing inventory observations or historical result snapshots. Show refresh status, actionable missing-file errors, and unsupported data counts.

## 4. Explicit data contracts

Persist or represent the following separately; adapt names to the repository rather than prescribing a migration prematurely:

1. **Catalog snapshot:** native IDs, game build, source and decoder provenance, raw subrecords, decoded fields and links, with status and units. Preserve source and operation details even if unsupported.
2. **Equipment configuration:** base Form ID and level, actual or assumed defaults, installed ordinary and legendary OMOD IDs, nested dependencies, selected ammo and mode. Enforce compatibility using evidenced attachment points, slots, conditions, exclusions and mod availability. Unknown eligibility is marked unknown, never silently allowed as confirmed.
3. **Inventory observation:** import ID and instance identity/location; exported card values and any known installed mods, plus their original field names. Track mapping confidence to catalog Form IDs. A name-only match must be marked ambiguous.
4. **Resolved mechanics:** channels, modifier operations, timing/resource model, conditions, and special mechanics, with a dependency graph pointing to the catalog snapshot and an evidence status per field. An unsupported required operation blocks dependent results.
5. **Scenario:** encounter duration; target; distance, body part and hit/contact model; player and weapon state; firing/charge/reload policy; resources; critical and sneak assumptions; optional reproducibility seed. Validate units and legal ranges.
6. **Result:** metric, value or interval, unit, scenario, source snapshot/model versions, contribution breakdown, assumptions, missing inputs, confidence and warnings. Retain input provenance and state whether it represents an exported observation or a calculation.

**No double counting:** An exported card stat may already reflect installed mods, legendary effects or player state. Use it as an observed comparison or an explicitly defined calibrated starting point, never apply the same effects again without evidence. If instance mods are not identifiable, do not invent an exact configured build. Let the user choose/confirm uncertain mappings.

## 5. Model and metrics

Use an event timeline capable of scheduling trigger, attack, projectile/contact, damage, DoT tick, reload, charge and state-change events. An initial simple cycle formula is acceptable only for compatible, independently validated weapons and clearly labeled assumptions. Each family supplies its own supported timing and behavior.

Suggested result pipeline (the exact native order must be established per mechanic):

1. Resolve base, level, compatible defaults, selected mods, ammo/projectiles, curves and legendary effects into a configuration; retain each source and unresolved operation.
2. Construct damage components and conditional effects; represent physical, energy and other applicable damage types separately. Preserve direct impact, explosion, DoT, projectiles and secondary procs as distinct components when evidenced.
3. Establish attack and reload timing, magazine/resource use, first-shot/startup, charge/spin-up and interruptions. Do not assume displayed fire rate equals attacks per second or that raw reload animation duration is effective reload time.
4. Determine whether each event connects using the chosen deterministic or expected hit/contact model; apply verified distance, body-part, spread, sneak, critical and target rules to the applicable component at the appropriate stage.
5. Apply target resistances, penetration, reductions, immunities, caps and other target-specific rules in validated order. Treat unknown formulas as unknown, not zero. Never apply one generic damage-resistance formula to every channel without evidence.
6. Schedule DoT ticks and conditional procs according to supported trigger, duration and stacking rules; calculate damage actually occurring inside the chosen observation window. Do not add a full DoT for every shot unless validated.
7. Sum modeled target damage over the encounter and divide by duration. Show component contributions and flag omissions. Avoid rounding internal values to item-card integers.

| Metric | Definition / assumptions |
|---|---|
| Damage per attack | Modeled contribution from one specified attack, target and state; distinguish immediate damage from delayed damage. |
| Firing-only DPS | Damage rate while firing under the selected cadence and hit model, excluding reload downtime; exclude startup unless explicitly labeled. |
| Sustained DPS with reload | Long-run damage divided by complete modeled firing/reload cycles, under explicit ammo, reload and firing policies; no finite encounter implied. |
| Encounter DPS | Damage dealt during the declared interval divided by encounter duration; account for first shot, partial magazines, reloads, charge, spin-up and included DoT ticks. State interval and whether post-encounter ticks count. |
| Time to kill | Time until accumulated damage reaches specified target health, if a defensible event model and target health are available; indicate uncertainty, initial state and overkill treatment. |
| Conditional interval | Minimum and maximum over an explicitly defined, feasible state domain with the same target/encounter; show state combinations and missing mechanics. This is not a statistical confidence interval. |

For targets that die, distinguish fixed-duration practice-target damage from a health-limited fight: specify whether damage stops at death, whether overkill is counted, and what denominator is used. Multiple targets/AoE require explicit target positions and aggregation; the default is single target, not an assumed number of victims.

**Synthetic test only:** With 10 damage per hit, perfect hits, 2 attacks/s, 4 shots/magazine and a 1 s complete reload, a deliberately specified cycle with 2 s firing plus 1 s reload produces 40/3 ≈ 13.33 sustained DPS. This demonstrates units and a cycle policy, not Fallout 76's verified timing. Finite encounter outcomes depend on the first-shot and reload event convention.

## 6. Scenario inputs and conditional effects

- **Weapon:** level, compatible installed mods, legendary effects, ammo, firing mode, ammo consumption, current magazine, reload behavior, charge choice and starting spin state when applicable.
- **Player:** health/max health, caps, hunger/thirst or other relevant resource/status, plus sneak and critical/V.A.T.S. settings where supported. Preserve unknown state; do not assume full effects. Perk bonuses are disabled in initial scope.
- **Target:** type and level when needed, health, resistances by relevant type, verified special reductions and immunities, armor penetration interaction, body part and distance. Built-in presets require build-specific evidence and versioning; allow explicit custom targets.
- **Hit behavior:** deterministic all hits or user-supplied expected per-attack/projectile/contact probability, with correlations where supported. Accuracy, range and V.A.T.S. probability are not interchangeable. Do not derive an exact hit chance from a card accuracy value without validation.
- **Criticals and sneak:** distinguish V.A.T.S. and non-V.A.T.S. conditions; starting meter, recharge/frequency, chance, AP budget/recovery and sneak uptime when modeled. Do not assume every attack can be critical or sneak. Unknown AP constraints must be disclosed.
- **Encounter:** duration, initial trigger and resource state, reload/charge policy, target count and position, line of sight, movement or interruptions when supported, and whether damage continues after firing stops. Compare builds using the same scenario.

For state-dependent legendary effects, construct scenarios from valid conditions and caps: e.g., low/eligible high caps for Aristocrat's or specified health fractions for Bloodied. Hunger/thirst and other requirements may have dependencies; resolve those from the applicable build, and show unresolved mechanics rather than inventing current percentages. Distinguish effect inactive from the actual attainable minimum. The low result should not assume every legendary is disabled if a known fixed effect remains active. If multiple effects depend on the same or constrained state, optimize over feasible combinations or report scenario samples, not independent endpoints multiplied together. Target-type, reload-dependent, per-hit, kill-triggered, proc, utility and survival effects need their own conditions; no damage increase is implied merely by being legendary. Show the input states producing each endpoint. User-entered state yields a single scenario estimate where otherwise supported.

## 7. Weapon mechanics coverage

Use composable traits rather than one mutually exclusive weapon category. Each trait must define input provenance, event timing, damage components, unsupported cases and validation fixtures. A configured mod can change traits.

| Trait or family | Required modeling questions |
|---|---|
| Semi/automatic ballistic and energy | Attack cadence versus display fire rate, damage types, ammo, reload, recoil/spread and receiver changes. |
| Shotgun / multi-projectile | Number of projectiles, damage per pellet versus total, per-pellet hits and resistance, projectile/explosion interactions. |
| Launcher / explosive | Impact and explosion separately, projectile flight and collision, target distance from blast center, self-damage and per-target caps where applicable. Projectile range is distinct from the card's displayed weapon range. |
| Charge | Charge time and release policy; damage/components may change with charge. Don't infer a linear curve. |
| Spin-up / ramp | Startup versus cadence ramp and damage ramp are distinct; capture reset and interruptions. Investigate Gauss minigun's build-specific ramp behavior. |
| Beam, flamer, continuous fire | Contact/tick cadence, ammo drain, range and direct versus burn; validate target contact and effect application. |
| Melee, automatic melee, bash | Swing/contact timing, attack types, stamina, repeated hits and reach. Do not treat the absence of a displayed ranged stat as zero melee reach. |
| DoT and procs | Tick cadence, trigger chance, durations, reapplication, stacking/refresh/overwrite, defenses and attribution; distinguish separate sources. |
| Unique weapons and conversions | Scripted or conditional behavior, ammo conversion and type changes; unknown runtime rules block affected outputs. |

**Additional factors:** server/network update timing and latency, animation gates, frame rate, target movement, weak spots, penetration/obstacles, area damage falloff, damage caps, temporary immunities, target healing, durability and breakage, ammo availability, reload cancellation, effects from equipment/mutations/consumables, and combat status transitions. Include only where supported or as explicit scenario inputs. Tag unmodeled material effects and avoid ranking results as equivalent if their coverage differs.

## 8. Range research and display

Keep WEAP raw minimum/maximum range, projectile range, melee reach and exported `weaponDisplayRange` as separate quantities. No general game-unit conversion or exact rounding is declared proven by the 10mm example alone. The user's candidate `2538 × 0.0468 ≈ 118.7784` closely matches a particular exported value but depends on its effective configuration. Collect controlled factory and one-mod variants from the same build, including fractional exported values and displayed integers, and compare full default/nested OMOD chains. The supplied nine crafted card values are regression observations, not standalone proof of a universal formula. Do not equate card range with a validated damage-falloff or hit-chance curve.

## 9. Interface and ranking

- Inventory list: keep the exported values visible and labeled **Imported item card**, with import date. Beside them show **Scenario estimate** only when identity, configuration and required inputs are adequate; disclose unknown mods/state. Provide a separate link to inspect source differences.
- Catalog simulator: search all supported base weapons, select compatible mods and legendaries, level and scenario; update calculations as supported. Default attachments should reflect documented template resolution, with user overrides where valid.
- Show firing-only, reload-adjusted and encounter DPS as distinct metrics; show assumptions, low/high endpoint states, damage-component breakdown, evidence status, and a clear unsupported/partial indicator. Do not label raw base damage as item-card damage. Partial results are not comparable totals.
- Rankings use a selected metric and shared scenario/build. Exclude unsupported or materially incomplete results from numeric ordering and list them separately with reasons. Allow separately labeled baseline or interval ordering only if coverage and comparability are clear. Never rank unknown as zero.
- Make source provenance and model/build revision accessible; a game refresh updates the catalog, while the inventory import remains the prior snapshot until reimported.

## 10. Evidence and validation policy

Statuses: **raw extracted**, **interpreted**, **estimated**, **validated for a specified build and scenario**, **ambiguous**, **missing**, and **unsupported**. These statuses are attached to claims and dependencies, not an entire weapon forever. A raw record or passing unit test does not certify the runtime result. Separate source freshness and reproducibility from model validation.

Capture controlled fixtures with game build, source hashes, archive precedence, extraction/model version, weapon level, actual mod chain and defaults, player effects, relevant target stats, starting state, observed card and combat values, measurement procedure, repetitions and tolerance. Preserve fractional exports before comparing rounded cards. Avoid presenting unverified attachment defaults as known. Use exact same build and configuration for comparisons; if versions are unknown, mark the comparison inconclusive.

Acceptance cases:

1. **10mm level 45:** distinguish raw damage field 18, the historical curve point 77 and observed card/combat results; never assert they are interchangeable. Trace defaults and curve entry; validate or flag unknown overrides and installed mods.
2. **Reload:** prove the synthetic cycle above; add first-shot, partial magazine, partial/individual reload, interruption and zero/missing timing tests; distinguish finite encounter from long-run values.
3. **Conditional legendary:** exercise no-effect and supported maximum conditions, caps/boundary cases and missing state, including at least one shared-state feasibility case. Keep fixed effects in both endpoints; unsupported effects block or qualify results.
4. **Damage mechanics:** compare direct automatic, shotgun, energy, flamer/DoT, drill, launcher, charged weapon and ramping weapon against matched controlled evidence. Test split channels, weak point, armor/resistance and one-mod-at-a-time changes.
5. **DoT:** test tick boundaries, duration, refresh/stack rules and encounter end, using synthetic fixtures until runtime behavior is established. Never silently assume stacking.
6. **Import and refresh:** distinguish two imports of the same instance; refresh catalogs without replacing exported card values; failed refresh preserves prior snapshot; model/source changes invalidate affected caches and retain historical provenance.
7. **Compatibility and uncertainty:** reject verified incompatible mods, mark unknown compatibility, handle missing mod chains and unresolved OMOD operations; suppress any full numerical result that requires unavailable mechanics. Partial components must disclose exclusions and cannot sort with complete totals.
8. **Numerical boundaries:** invalid/zero duration, no ammo, no valid reload, zero capacity, missing timing, immunity, overkill, multi-target and deterministic versus expected hit tests. Preserve precision and apply validated display formatting only at presentation.

## 11. Implementation sequence

1. Inventory existing calculator, database schemas and refresh pipeline; document actual behavior and migrations before changing code. Separate exported observations and catalog data.
2. Add provenance, scenario/result contracts and a coverage matrix; expose uncertain inputs and block misleading rankings.
3. Extend extraction and dependency tracing for weapon, default/nested mods, curves, ammo/projectiles and effects as evidence supports. Produce auditable traces for the user's game files; do not claim all data is derivable from raw extraction.
4. Implement validated simple direct-fire events, synthetic reload tests, target scenarios and explicit firing/sustained/finite metrics. Instrument comparison with controlled measurements.
5. Add state-dependent legendary effects individually with extracted conditions, tested composition and low/high scenarios; disclose incomplete effects.
6. Add channel-specific target handling, hit/contact model, critical and sneak scenarios, then DoT and specialized weapon traits in evidence-driven increments.
7. Expand cross-family fixtures and observation coverage, then enable comparable rankings. Revalidate affected models after game updates. Add player perk modeling only in a future separately specified phase.

## 12. References

- [rng-76 historical calculator source, pinned](https://github.com/akarnokd/rng-76/blob/03b794f5239013672e9c0cc4eca6baef0b8508a2/weapons.html); [license](https://github.com/akarnokd/rng-76/blob/03b794f5239013672e9c0cc4eca6baef0b8508a2/LICENSE). Historical implementation evidence only.
- [Vault Analyst pinned 10mm reference](https://github.com/aprieger/Fallout_76_Vault_Analyst/blob/0c4629d8a1406c6099009a962391cd14e8589ae4/tools/game-data/reference_10mm.py) and [acquisition manifest](https://github.com/aprieger/Fallout_76_Vault_Analyst/blob/0c4629d8a1406c6099009a962391cd14e8589ae4/evidence/handoff/acquisition.json): research snapshot and limitations.
- [Bethesda C.A.M.P. Revamp combat notes](https://bethesda.net/en-US/news/fallout-76-c-a-m-p-revamp-combat-release-notes-full), [Milepost Zero notes](https://fallout.bethesda.net/en-US/news/fallout-76-milepost-zero-release-notes), and [April 21, 2026 notes](https://bethesda.net/en-US/news/fallout-76-update-notes-april-21-2026): documented historical changes; confirm applicability to the user's current build.
- User-supplied `itemsmod.ini`, crafted baseline range observations, and `Fallout_76_Weapon_Mechanics_Spec.md`: project-specific observations and companion research. Export build and exact configuration may be unknown.
