# Fallout 76 Manager: DPS Implementation Plan

**Status:** Proposed roadmap; no task below is claimed complete.  
**Companion documents:** `Fallout_76_Manager_DPS_Spec.md` defines intended behavior and acceptance criteria; `Fallout_76_Weapon_Mechanics_Spec.md` covers weapon families and research. This plan organizes that work into deliverable milestones. Inspect the current repository and mark completed work based on evidence before implementing.  
**Scope:** Weapon DPS for catalog builds and the player's imported inventory. Perk-card selection and bonuses are deferred.

## Outcomes and rules

Build a trustworthy, explainable weapon comparison experience that accounts for selected mods, applicable legendary effects and a defined encounter. Show separate firing-only, reload-adjusted and finite-encounter results when supported. For state-dependent legendary effects, provide valid low/high scenarios and identify the player states used. Do not call an estimate a verified game value without controlled, build-specific evidence.

Maintain two distinct paths: inventory item-card observations continue to come from `itemsmod.ini`, while calculated scenarios use attributed game catalog data and known or explicitly assumed configuration. A game-data refresh must not alter imported inventory observations. Do not reapply effects to an exported value unless their inclusion is established.

Unknown is not zero. Missing sources, uncertain mappings, unsupported effects and incomplete mod compatibility must remain visible. A partial damage breakdown must not be ranked as a complete result. No arbitrary 10mm-only or other weapon-specific patch should stand in for an evidenced general rule.

## Working conventions

- Start every milestone by inspecting existing code, schema, tests and current behavior. Reuse working features and migrations where possible; filenames and storage design are not prescribed here.
- Separate extracted raw fields, interpreted data, estimated results and observations. Track game build, effective source and archive/load order if known, hashes, extractor/model revisions, scenario and evidence status.
- Preserve the last successful game-data refresh if a new refresh fails. Never replace inventory snapshots during catalog refresh.
- Use synthetic tests to check arithmetic and boundaries; use controlled, matching-build in-game observations to validate gameplay behavior. Synthetic correctness alone does not prove a Fallout 76 rule.
- Respect user-owned local game data. Fixtures and reports should omit game files and personal inventory details unless the user explicitly authorizes sharing them.
- Work in reviewable increments; update this plan's checkboxes and the coverage matrix only after evidence confirms the state.

## Milestone 0 — Establish the starting point

**Goal:** Identify what the application already does before choosing migrations or replacing calculations.

- [ ] Inspect the current branch and identify inventory import, catalog refresh, record decoding, mod compatibility, calculations, rankings and UI entry points.
- [ ] Document what existing DPS numbers include, their inputs and known omissions. Record current database tables, schema migrations and refresh transaction/locking behavior.
- [ ] Run relevant existing tests and a baseline smoke test; record failures and the environment.
- [ ] Create a coverage matrix for weapon family, damage channel, effect, metric and evidence status; mark unverified and unimplemented behavior explicitly.
- [ ] Identify available local ESM, Startup archive, localization, other relevant archives and export; do not infer that an absent file or unknown game build is available.

**Done when:** A short repository assessment identifies reusable code, actual gaps, dependencies, current tests and the first migration strategy. No existing feature is labeled validated just because it is present.

## Milestone 1 — Data contracts, provenance and refresh safety

**Depends on:** Milestone 0.

- [ ] Define versioned catalog snapshots and inventory imports; keep raw record fields and exported values addressable separately.
- [ ] Define configuration, scenario and result records with identity, units, source references, uncertainty and status. Include mappings between inventory instances and catalog IDs with ambiguity metadata.
- [ ] Add or adapt migrations with backup/rollback guidance and compatibility for existing databases. Preserve data on migration failure.
- [ ] Stage refreshed game data, verify completeness, and promote atomically; on failure retain the prior active catalog. Ensure status polling remains responsive during refresh.
- [ ] Track effective source/entry hashes and extractor version; mark unknown build or load order as unknown. Invalidate affected derived results on source or model changes, retaining historical results if persisted.
- [ ] Clearly label imported card values and their import date in the investigator.

**Verify:** Refresh success and failure, concurrent status polling, existing database upgrade, unchanged inventory observations after refresh, and cache invalidation.  
**Done when:** A user can identify which imported observation and catalog version a result uses, and a failed refresh does not damage the working data.

## Milestone 2 — Trace equipment and compatible modifications

**Depends on:** Milestone 1; may investigate record formats in parallel with the milestone.

- [ ] Trace base weapon, level, template/default mods, nested OMOD dependencies and applicable curve references; retain raw IDs, operations, conditions and provenance.
- [ ] Trace ammo/projectile/explosion and effect links when present and supported. Record unresolved paths and unsupported operators without silently dropping them.
- [ ] Resolve attachment slots, compatibility, exclusions, defaults and legendary eligibility from supported evidence; distinguish verified compatible, incompatible and unknown.
- [ ] Support manual configuration confirmation where an inventory export does not identify all installed mods. Do not present a name-only match as certain.
- [ ] Produce a readable diagnostic trace for a factory 10mm and at least one single-mod variant. Distinguish raw damage 18 from the historical level-45 curve point 77 and from observed card/combat values.
- [ ] Research range systematically using same-build controlled data; preserve raw max range, projectile range, melee reach and exported display range separately. Treat 0.0468 and the supplied baseline card values as hypotheses/observations, not universal rules.

**Verify:** Nested/default attachment traversal, incompatible and unknown mods, missing archive entries, unsupported operations, and version-dependent layouts.  
**Done when:** The app can explain the origin of each supported input and identifies what prevents a complete configuration from being resolved.

## Milestone 3 — Baseline direct-fire timing and DPS

**Depends on:** Milestones 1–2 for live catalog inputs; synthetic model work may start earlier.

- [ ] Define a deterministic event timeline and explicit interval boundary, first-shot, firing and reload policies. Include magazine, ammunition per attack, initial ammo and applicable target assumptions.
- [ ] Implement damage per attack, firing-only DPS, long-run reload-adjusted DPS and finite encounter DPS for a limited direct-fire profile. Expose startup, reload and hit assumptions.
- [ ] Use only supported and attributed inputs; distinguish raw delay and reload-animation fields from measured effective timings. Unknown required timing blocks the affected metric.
- [ ] Implement reload interruption and individual-round reload only when their behavior is supported. Handle no ammo, empty capacity, zero/missing timing and invalid duration.
- [ ] Provide a synthetic reference: 10 damage/hit, 2 attacks/s, four shots and a one-second reload, with two seconds of firing per cycle, gives 40/3 ≈ 13.33 sustained DPS. Label this synthetic and document its timing convention.
- [ ] Collect controlled same-build firing and reload observations for a known factory semi-auto and automatic configuration; record repetitions and uncertainties before claiming validation.

**Verify:** Distinct firing, sustained and finite results; partial magazines and encounters shorter than a reload; event-boundary cases and no rounding before display.  
**Done when:** The supported profile produces explainable estimates with documented limitations and passes arithmetic tests; only matching controlled observations justify a validated label.

## Milestone 4 — Legendary effects and scenario ranges

**Depends on:** Milestones 2–3.

- [ ] Create an effect registry using native links, decoded conditions, source/build provenance and supported operation semantics. Include weapon-effect records even if they use a `PERK` record internally; this does not enable player perk cards.
- [ ] Support user-entered health, caps, hunger/thirst and relevant target state for effects whose conditions have been verified. Investigate Aristocrat's, Bloodied and Gourmand's as initial examples without importing historical thresholds unquestioned.
- [ ] Calculate low/high results over a declared feasible state domain, retain fixed effects in both endpoints, and show the states producing each endpoint.
- [ ] Respect shared state and incompatible conditions; if true extremes cannot be established, label the output as sampled scenarios or unsupported rather than a guaranteed bound.
- [ ] Record when an effect changes cadence, capacity, reload, projectile count, damage, resource use or survivability; do not assume every legendary directly increases damage.
- [ ] Present unsupported or conditional effects and any resulting incomplete estimates clearly.

**Verify:** Inactive, maximum, cap boundaries, missing state, fixed plus conditional effect, shared-state constraints and mod conflicts. Compare supported effects with controlled observations at multiple states.  
**Done when:** At least one fully traced, supported conditional effect has reproducible state-specific results and honest endpoint reporting.

## Milestone 5 — Target and encounter context

**Depends on:** Milestone 3; integrate supported effects from Milestone 4.

- [ ] Define target health, damage-type resistances, immunities, special reductions and penetration inputs; version preset sources and provide explicit custom scenarios.
- [ ] Separate damage channels and apply resistance/penetration only with validated channel-specific rules. Unknown interactions block or qualify affected totals.
- [ ] Support explicit hit/contact assumptions, including user-supplied probabilities; do not derive a hit probability from displayed accuracy without evidence.
- [ ] Add distance, weak-point/body-part and supported damage-falloff inputs; keep displayed range distinct from the actual falloff model.
- [ ] Add explicit sneak and critical/V.A.T.S. state, frequency and resource assumptions only where supported; disclose unmodeled AP limitations. Exclude player perks.
- [ ] Define fixed-duration target, health-limited encounter, kill/overkill and optional time-to-kill semantics. Start with a single target; multi-target AoE requires explicit geometry and aggregation.

**Verify:** Zero and high resistance, immunity, penetration, hit chance boundaries, encounter boundaries, target death, overkill and unknown formulas. Validate against measured targets with known build and conditions.  
**Done when:** A comparison uses the same visible target and encounter assumptions for every ranked weapon and reports missing material interactions.

## Milestone 6 — Damage-over-time and specialized weapons

**Depends on:** Milestones 3 and 5; release families independently as evidence permits.

- [ ] Implement a composable event/component interface for direct hits, pellets, explosions, periodic damage, charge and ramp effects.
- [ ] Research and implement DoT tick timing, duration, chance, reapplication and stacking/refresh rules only where supported; respect the encounter window and disclose post-encounter treatment.
- [ ] Add shotgun/pellet and split-damage handling, including supported per-projectile resistance and hit assumptions.
- [ ] Add launchers with separate impact and blast components and explicit target positioning; distinguish projectile range from weapon card range.
- [ ] Add flamer/beam contact and damage ticks, automatic melee contact, charge/release, spin-up and damage ramp as independently verified traits. Investigate Gauss minigun ramp without assuming spin-up and damage ramp are the same.
- [ ] Record unique or scripted behaviors, reload cancellation, durability, resource constraints and other unmodeled material effects as coverage gaps.

**Verify:** Synthetic event boundaries and interaction tests first; then same-build controlled family fixtures, isolating one variable at a time. Test tick overlap, partial DoT duration, multi-pellet hits, explosion distance, charge and interruption.  
**Done when:** Each released trait has a documented evidence trail, fixture set, explicit coverage and no silent fallback to generic damage calculations.

## Milestone 7 — User experience and comparable rankings

**Depends on:** Milestones 1–5; surface Milestone 6 traits only as supported.

- [ ] Keep inventory card observations visually separate from scenario estimates and display import date and incomplete instance mapping.
- [ ] Allow searchable catalog builds with compatible mods, legendary effects, level and scenario inputs; provide feedback for invalid or unknown compatibility.
- [ ] Show firing-only, sustained and encounter DPS separately, alongside low/high scenario states, damage-component breakdown, model version, evidence status and limitations.
- [ ] Rank only comparable results under the same selected metric, scenario and coverage; list incomplete/unsupported builds separately, never as zero DPS.
- [ ] Show refresh progress, last successful build and actionable errors; make source/assumption details available without overwhelming the default view.
- [ ] Test keyboard access, common screen sizes, clear units and responsiveness for a typical inventory.

**Verify:** Reimport versus refresh behavior, scenario changes, invalid selections, incomplete comparisons, presentation of intervals, error recovery and a complete user walkthrough.  
**Done when:** A user can understand why a weapon ranks where it does and identify when a comparison is incomplete.

## Milestone 8 — Release, regression and update process

**Depends on:** The specific features being released; this is an ongoing gate, not a claim all weapon families are complete.

- [ ] Maintain a versioned coverage matrix and a changelog of formulas, evidence, source builds and known unsupported behaviors.
- [ ] Run unit, integration, migration and UI smoke tests appropriate to each change. Retain controlled fixtures with game build, exact mods, target, state, procedures, sample size and tolerance.
- [ ] Exercise local refresh against an available current client; verify archive selection and override uncertainty, failed-refresh recovery and no inventory replacement.
- [ ] Document installation, data setup, refresh/reimport distinction, scenario interpretation, data provenance and how to collect controlled evidence.
- [ ] After a game update, detect source changes, mark affected validations stale, re-extract locally and rerun relevant observations before renewing a validated label.

**Done when:** The release notes state supported scope and limitations, tests pass, and a user can refresh game data without losing their prior working state or confusing it with a new inventory import.

## Initial next actions

1. Inspect the currently configured GitHub branch and available tests; produce the Milestone 0 assessment rather than assuming earlier patches are installed.
2. Choose the smallest safe change that separates imported card values from calculated results and exposes provenance and uncertainty.
3. Add a diagnostic for a known configured 10mm and plan controlled measurements for firing, reload, installed mods and state. Use the user's existing baseline range observations as comparisons, not proof of a conversion.
4. Implement the synthetic direct-fire/reload model and scenario contracts before adding legendary ranges or specialized mechanics.

## Dependencies and open research

| Question | Why it matters | Evidence needed |
|---|---|---|
| Which archives and overrides are effective? | An extracted curve may not be the one used by the client. | Build, archive list/order, path resolution and hashes. |
| What exactly is in an inventory card value? | Reapplying mods or state can double count. | Matching configured item, export and controlled state changes. |
| How are mod operations and defaults composed? | An incorrect chain affects damage, capacity and compatibility. | Full native record trace and single-mod controlled tests. |
| How do raw timing fields relate to combat? | Displayed rate and animation length may not equal actual event timing. | Repeated firing/reload measurements with recorded starting states. |
| How do range, target defenses and special effects work in this build? | Card range is not a proven damage-falloff formula; target effects change DPS. | Controlled range/target comparisons and relevant record links. |
| What are exact conditional legendary rules? | A purported low/high interval must use real, feasible state combinations. | Extracted condition/effect chain plus controlled boundary captures. |
| How do ticks, projectiles, charge and ramp interact? | Generic attack-times-damage math can overcount or miss damage. | Family-specific timeline and controlled combat captures. |

The older [rng-76 calculator](https://github.com/akarnokd/rng-76/blob/03b794f5239013672e9c0cc4eca6baef0b8508a2/weapons.html) is a useful design and research reference, not an authority on the current build. Review its Apache-2.0 license before copying or adapting code or data. See the companion DPS spec for source links and detailed acceptance cases.
