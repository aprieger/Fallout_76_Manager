# Fallout 76 Weapon Mechanics and Calculation Specification

**Purpose:** Define the data, calculation models, evidence and validation needed to represent and compare Fallout 76 weapons in Fallout 76 Manager.

**Status:** Proposed design and research specification. It is not a declaration that the current application implements or validates these models. References to the existing repository describe its pinned 1.7.28.16 evidence; the effective live client may differ. Version all results against the actual client and data sources used.

**Scope:** Ranged, melee, automatic melee, thrown weapons, mines and weapon bash. The catalog must classify every obtainable weapon and variant individually; this document provides reusable mechanic families, not a claim that every weapon identity or special effect is enumerated.

## 1. Core design principles

1. Separate weapon identity, equipment/perk classification, installed configuration, damage channels, attack delivery, timing and special mechanics. Categories overlap: a Gauss shotgun can have shotgun, charge and explosion traits.
2. Identify actual mechanics through native record links, keywords, installed mods and verified behavior. A display name, apparent animation, ammunition name, or player-facing category is insufficient on its own. Mods can change classification and delivery.
3. Distinguish (a) raw extracted fields, (b) interpreted curve or mod inputs, (c) predicted item-card stats, (d) target-specific damage and (e) encounter metrics and rankings. Never label a raw field as a verified displayed or combat value.
4. A curve point is evidence of a value at a given input, not proof of the game's complete formula. Resolve archive override precedence, interpolation, edge handling, inputs and linked effects before certifying runtime behavior. Startup.ba2 curve exports alone are not a complete weapon database.
5. Record game build, source files, archive/load order, hashes, extraction revision, model revision, scenario and confidence for each result. Preserve raw values and their meaning even when interpretation is unknown.
6. Unknown does not mean zero. Report missing, unsupported or ambiguous values and block affected outputs. Exclude unresolved results from rankings rather than placing them in the bottom tier.
7. Derive perk and legendary eligibility from the effective configuration and verified rules; do not assume that pistol, rifle, shotgun, energy, explosive, automatic and melee labels are mutually exclusive.

## 2. Required shared inputs

| Group | Minimum fields and considerations |
|---|---|
| Identity | Stable ID, Form ID and EditorID, version, variant, attainable levels, unique/named status and applicable native templates. |
| Configuration | Weapon level, selected ordinary and legendary mods, included dependencies, default versus optional template branches, ammo and projectile overrides, conditions and mutually exclusive slots. |
| Native sources | WEAP, OMOD, KYWD, CURV and applicable AMMO, PROJ, EXPL, ENCH, MGEF, PERK, AVIF, DMGT and condition records; resolve only links supported by evidence. Record source and hashes. |
| Damage | Per-channel source and damage type; curve and level; damage per event vs aggregate, impact vs explosion, tick vs duration, effect chance, hit count, trigger conditions and scaling rules. |
| Timing | Attack event schedule, cadence, startup, spin-up, charge, resource use, reload sequence and animation gates; identify each unit. Displayed fire rate is not presumed to be rounds/second. |
| Player | Perk ranks, SPECIAL and state, effects, mutation/buffs, health, V.A.T.S., criticals, consumables and relevant equipment. Capture whether a bonus applies and its stacking stage. |
| Target | Resistance and reductions per damage type, armor penetration, immunity, target size/position, body-part and range modifiers, critical handling, target count and enemy-specific behavior. |
| Scenario | Duration, trigger policy, expected hit/contact rate, range, movement, attack type, ammunition, reload policy and starting weapon/resource/critical state. |
| Other stats | AP, magazine/capacity, ammo use, weight, durability, range, accuracy, handling and utility. Derive each through its own evidenced rules. |

## 3. Weapon mechanic specification

The example names identify representative weapons or configurations for investigation, not a guarantee that every example is supported by the current decoder or retains the same mechanics in every patch.

### 3.1 Semi-automatic direct projectile

**Examples:** 10mm pistol, semi-auto Handmade, hunting rifle.  
**Inputs:** level curve, damage channels, projectiles per shot, ammo consumed per shot, receiver, firing cadence, capacity, reload and range.  
**Calculate:** resolve the configured attack's channels and effects; schedule firing events; apply each event to the chosen target under validated rules.  
**Consider:** Trigger speed or animation may limit cadence; one shot is not necessarily one hit; modifiers can change weapon classification and the damage scale. The 10mm record's raw 18 and level-45 curve point 77 are different inputs, not values to add or substitute automatically. Inventory/card damage is context dependent.

### 3.2 Automatic direct projectile

**Examples:** automatic Handmade, 10mm SMG, automatic 10mm pistol configuration.  
**Inputs:** all direct-projectile fields plus automatic receiver, cycle timing, trigger behavior, effective burst length, recoil, capacity and ammunition consumption.  
**Calculate:** enumerate firing events and reloads within the scenario; sum resolved hit events.  
**Consider:** Firing mode can alter damage, cadence, AP and eligible bonuses; effective hits may be lower than ideal hits. Do not assume a displayed fire-rate value is a direct rate in seconds.

### 3.3 Bolt, lever, single-shot and other animation-gated firearms

**Examples:** hunting rifle, lever-action rifle, black powder rifle.  
**Inputs:** shot timing, chambering or cycling animation, capacity, reload timing and interruption rules.  
**Calculate:** schedule the actual attack, chambering and reload sequence.  
**Consider:** Reloads may be per round or involve distinct stages; first shot and follow-up timing can differ. Do not model every reload as one fixed magazine swap.

### 3.4 Shotgun and other multi-projectile attacks

**Examples:** combat shotgun, double-barrel shotgun, Gauss shotgun.  
**Inputs:** projectile count, total-versus-per-projectile damage semantics, spread, hit count, per-projectile effect rules, optional explosion and reload mechanism.  
**Calculate:** determine how damage is allocated to projectiles and which hit; apply verified resistance and proc semantics for the relevant game build.  
**Consider:** Avoid multiplying a total already representing all pellets by pellet count. Do not assume each projectile receives a full independent resistance calculation or that every legendary effect procs independently. Range, target size and pellet spread change expected hits. A Gauss shotgun also needs charge and explosive models.

### 3.5 Energy and split-damage firearms

**Examples:** laser gun, plasma gun, Gatling plasma.  
**Inputs:** separate damage channels and types, channel curves, conversion/added-channel mods, projectile type and any core-based ammo behavior.  
**Calculate:** evaluate channel-specific modifiers and target mitigation, then combine using verified ordering.  
**Consider:** Avoid applying the same modifier twice when a mod replaces rather than adds a channel. A weapon's energy identity and applicable perks are independent of its visible damage types. Core behavior and reload rules require separate evidence.

### 3.6 Continuous stream and rapid-tick ranged weapons

**Examples:** Flamer; plasma gun with a flamer-style configuration.  
**Inputs:** direct damage-event or tick cadence, fuel usage, effective firing period, range, selected barrel/nozzle, and linked burn/other effects.  
**Calculate:** evaluate direct events during contact and separately evaluate any time-based effects, subject to verified application and stacking rules.  
**Consider:** Stream duration is not automatically equivalent to number of damage applications. Reapplication may refresh, replace, stack or be subject to a cap. Target movement and range affect contact. The current specialized reference explicitly excludes the Flamer's intrinsic burn/other enchantment from direct-channel sensitivity.

### 3.7 Spin-up and ramping weapons

**Examples:** minigun, Gatling laser, Gatling plasma; Gauss minigun for an additional damage-ramp investigation.  
**Inputs:** startup delay, cadence over time, spin-down, whether startup repeats after reload or interruption, ammo usage, any damage ramp and reset behavior.  
**Calculate:** use an event timeline or a validated time-varying rate and damage function; account for each trigger and reload.  
**Consider:** A fixed steady-state DPS can overstate a short encounter. Spin-up and damage ramp are distinct mechanics. Bethesda's combat notes describe a prolonged-fire bonus for the Gauss minigun; verify version and exact data before implementation.

### 3.8 Charge weapons

**Examples:** Gauss rifle, Gauss shotgun; charged laser configurations where applicable.  
**Inputs:** charge time, damage at uncharged/partial/full charge, auto-charge or trigger behavior, any charge-dependent explosion, reload and AP.  
**Calculate:** define a charge policy, schedule attack events and apply verified charge-dependent functions to each affected channel.  
**Consider:** Maximum damage per attack may not maximize damage per second. The selected policy must distinguish tap fire and partial/full charges. Bethesda notes that some item cards show uncharged damage and that charge can affect explosive damage; do not equate the card with maximum charge.

### 3.9 Projectile launchers and explosive payloads

**Examples:** auto grenade launcher, missile launcher, Broadsider, Fat Man.  
**Inputs:** WEAP → AMMO → PROJ → EXPL links, overrides, curve(s), impact, blast components, radius, falloff, fuse or detonation conditions, ammo use, reload and projectile count.  
**Calculate:** trace selected projectile and payload; resolve each distinct impact/explosion component exactly once; apply location, target and resistance semantics per verified behavior.  
**Consider:** Separate single-target damage, total multi-target damage and self-damage. Do not sum raw weapon and explosion fields just because both exist. In the repository's pinned level-50 auto grenade launcher reference, raw weapon field 3 and explosion-curve point 244 are distinct evidence; total damage is unresolved.

### 3.10 Thrown weapons and placed explosives

**Examples:** fragmentation grenade, throwing knife, fragmentation mine.  
**Inputs:** player or item level scaling as applicable, throw/deploy cadence, inventory count, projectile trajectory, arming/fuse behavior, linked explosion, target position and applicable effects.  
**Calculate:** model deployment through impact or detonation and evaluate the resulting direct and/or area components; include deployment restrictions.  
**Consider:** Treat throwables and mines as distinct attack sources even if the interface lists them with weapons. Bethesda's combat notes describe player-level scaling for thrown weapons and mines in that update; validate individual entries and active version.

### 3.11 Conventional one-handed and two-handed melee

**Examples:** combat knife, machete, sledgehammer, Super Sledge.  
**Inputs:** weapon level, swing and power-attack timing, attack type, relevant player Strength and perk eligibility, reach, damage channels, mods and condition.  
**Calculate:** schedule valid normal/power attacks, evaluate applicable resource costs and resolve each hit under the target model.  
**Consider:** Attack animations, missed swings and approach time affect actual DPS. Power attacks can have distinct damage and timing. Bladed mods may add a separate bleed effect; model its source and stacking independently.

### 3.12 Unarmed melee

**Examples:** power fist, Deathclaw gauntlet.  
**Inputs:** unarmed classification and restrictions, attack timing, relevant SPECIAL/perks, damage channels, mods, target contact and applicable power-attack rules.  
**Calculate:** use a melee attack schedule with verified unarmed-specific eligibility and bonuses.  
**Consider:** Do not assume that all one-handed melee perks apply to unarmed weapons or that power-armor compatibility is universal; identify actual restrictions for the selected item and patch.

### 3.13 Automatic / continuous melee

**Examples:** drill, chainsaw, Auto Axe; minigun shredder configuration as a distinct special case.  
**Inputs:** activation/startup, contact/tick schedule, contact duration, applicable AP or other resources, damage channels and special effects, melee classification and interruptions.  
**Calculate:** simulate contact events and resource usage across the scenario; model each additional channel/effect independently.  
**Consider:** Determine whether the drill or another item truly shares a timing kernel before applying it. Contact, startup, AP consumption and tick rates require version-specific verification. Melee attachments on a ranged weapon need their own attack mode; do not reuse its projectile damage. Bethesda has changed split damage for Auto Axe, chainsaw and minigun shredder mods.

### 3.14 Weapon bash

**Examples:** bash attacks with a 10mm pistol or rifle; minigun shredder requires explicit special-case investigation.  
**Inputs:** bash damage source, weapon or player level as applicable, selected bash mods, attack timing, resource usage, perks and target.  
**Calculate:** use a separate bash attack profile and resolve its modifiers and hit events.  
**Consider:** Bash damage is not inferred from the gun's projectile damage. Standard bash and a sustained shredder attack may have different mechanics. Bethesda's release notes discuss level scaling for bash damage.

### 3.15 Chaining, bouncing, beam and special projectiles

**Examples:** Tesla rifle; other projectiles that chain, bounce, penetrate or produce a secondary effect where verified.  
**Inputs:** projectile/beam records, target selection, jumps or penetration limits, damage per target, range, timing and linked effects.  
**Calculate:** model the primary hit and each permitted secondary event against the specified target configuration.  
**Consider:** Report primary-target and multi-target results separately. Do not assume secondary hits have full primary damage or share all perk and proc rules.

### 3.16 Unique, conditional and scripted weapons

**Examples:** named weapons with innate effects or locked legendary attributes; any conditional or scripted variant.  
**Inputs:** base identity, named template, innate and locked effects, conditional records, installed mods, state and target restrictions.  
**Calculate:** layer only proven applicable effects on the correct base/variant; explicitly evaluate conditions or expose scenarios.  
**Consider:** A unique item may not be reproducible by simply combining ordinary legendary effects. Unknown scripts, event triggers or unsupported effect dependencies block affected metrics. Avoid inventing legal mod combinations.

## 4. Damage and effect model

Use a typed list of damage components. Each component should record its source, damage type, event delivery, raw value or curve, input domain, applicable modifiers, duration, target rules and evidence. Examples: direct physical hit, energy hit, explosive blast, fire-on-hit, burn-over-time, bleed-over-time, and secondary projectile. A component may be added, replaced, converted, or conditionally enabled by a mod; the operation and ordering require evidence.

**Damage-over-time requirements:** capture per-tick or total-duration semantics, duration, tick timing, application chance, refresh/replace/stack rules, caps, and behavior after target death. Display immediate and time-based damage separately when the encounter does not allow the full effect duration. Do not assume all DoTs stack identically.

**Modifiers:** distinguish set, flat add, percentage add, multiply, override, conditional actor value, conversion and unknown operators. Verify whether percentages are additive or multiplicative, what baseline they use, order, caps and rounding. Handle conditional legendary effects with explicit state. Model effect probability only where independence and triggering are supported; otherwise provide bounds or mark unsupported. Armor penetration needs a defined target and resistance model and is not a universal direct damage bonus.

**Enemy damage:** distinguish Pip-Boy/card damage from post-resistance damage. Apply target-specific and damage-type-specific rules only when validated, including range, hit location, criticals, immunities and special reductions. Do not infer current shotgun or explosion resistance handling from an old patch. Bethesda's April 2026 notes describe changes to multi-projectile explosions against high resistance.

## 5. Timing and comparison metrics

The following are conceptual definitions, not assertions about exact native-game formulas:

- **Damage per event:** resolved expected damage for a specified event and target. State whether it is per projectile, attack, tick or explosion.
- **Ideal firing DPS:** damage per event × validated events per second, while continuously attacking, under a stated ideal-hit model. Omits reload, startup and resource downtime unless included explicitly.
- **Encounter DPS:** total modeled damage delivered within the specified interval ÷ interval length. Compute event times, reloads, startup, interruptions, charge and contact explicitly.
- **Magazine-cycle DPS:** modeled cycle damage ÷ modeled cycle duration. Specify first/last-shot timing, ammunition consumed per event, partial reload, startup and whether a cycle begins ready or empty. The repository's existing MVP uses `N / r + reload + startup` as a named methodology; it is an assumption, not a certified universal timing formula.
- **Expected damage:** weighted event outcomes only with justified chance, hit and dependency assumptions. Keep deterministic maximum, expected and observed outputs distinct.
- **Damage per resource:** damage ÷ ammo, AP, durability or time, as relevant. Include units and define the accounting window.
- **Area performance:** report damage per target, target count and total separately; specify placement and distances. A multi-target sum must not silently compete with single-target DPS.
- **Damage over time:** compute contribution actually delivered inside the scenario window, accounting for validated refresh or stacking behavior and tick schedules. An effect that outlasts the encounter should not automatically contribute its entire nominal duration.

Do not assert that all bonuses stack additively, all enemy mitigation is linear, or a damage-per-shot value includes every channel. Weight, handling, status effects and healing are separate dimensions. A weighted overall score requires explicit user goals, normalization, weights, scenario and uncertainty; damage-curve values are mechanical inputs, not ranking weights by themselves.

## 6. Data flow and representation

1. **Acquire:** ingest ESM records and separately extracted BA2 resources, including curve tables. Record exact files, builds, timestamps, cryptographic hashes and the actual effective archive ordering; do not assume the startup archive wins every override.
2. **Normalize:** index records by type and Form ID, retain raw field bytes and source references, decode supported fields and typed links, retain conditions and unresolved links.
3. **Resolve identity and configuration:** verify level, native template, installed mod choices, compatibility, dependencies and selected ammo/projectile; distinguish catalog possibilities from actually equipped parts.
4. **Classify mechanics:** attach a set of evidence-backed mechanic traits rather than one exclusive category. Any classification changed by a mod must be recalculated.
5. **Build a weapon profile:** preserve damage components, delivery/event model, timing, resources, eligibility, provenance, confidence and blockers. Store raw values separately from derived values.
6. **Evaluate:** choose a versioned item-card method or combat scenario, apply only supported typed operations in verified order, then produce values, assumptions, uncertainty and evidence.
7. **Rank:** compare only compatible metrics under identical scenario and methodology. Include the full candidate population, exclusions, missing values and unresolved cases. Any letter grades require separately calibrated thresholds.

Suggested profile fields: `weaponId`, `variantId`, `level`, `gameVersion`, `snapshotId`, `configuration`, `mechanicTraits[]`, `equipmentKeywords[]`, `damageComponents[]`, `attackModes[]`, `ammo`, `timing`, `resourceModel`, `effects[]`, `eligibility`, `sourceRefs[]`, `modelRevision`, `status`, `assumptions[]`, `blockers[]`. Record units, missing-versus-zero and source per scalar. These are conceptual fields rather than an existing database schema.

Status vocabulary: **raw** (directly extracted), **interpreted** (decoded meaning or link with evidence), **estimated** (scenario-based model), **validated** (passes documented independent tests for a specific build and scope), **unsupported** (required behavior not modeled), **ambiguous** (multiple plausible interpretations), and **missing** (required source absent). An output may have more than one underlying evidence status; do not imply that a valid extraction proves the runtime model.

## 7. Validation and acceptance criteria

- Maintain regression fixtures for supported levels and configured items, including 10mm direct fire, automatic receiver, shotgun, Flamer including burn, drill, launcher, charge, spin-up, unarmed and unique effects. Fixtures must distinguish synthetic examples from extracts and live observations.
- Compare item-card values against controlled in-game captures at matching client build, level, mods, player perks, buffs, health and relevant conditions. Note displayed rounding and UI context.
- Validate attack timing with controlled repeated measurements, first-shot timing, reload, partial reload, startup and interruptions. Record sample size and uncertainty; FPS, latency and server behavior can affect observations.
- Validate target results against controlled enemies: damage type, resistance, range, hit location, number of projectiles actually hitting, critical status and target conditions. Test repeated applications for DoT and conditional procs.
- Test launchers by isolating impact and explosion as far as possible; compare one target at multiple blast distances and multiple targets. Test channel conversion, ammo and projectile overrides, and mod dependencies.
- Run boundary cases: zero/missing delay, empty or unknown capacity, unsupported charge behavior, missing curve point, unknown operation, unavailable archive override, incompatible mods, conditional effect without state and invalid target. Return blocked or partial results without inventing zeros.
- Run cross-version tests: changed source hash invalidates dependent interpretations; changes to general formula or load-order evidence invalidate all affected outputs. Preserve historical results with their old revision IDs.
- No production certification until relevant extraction, operator semantics, runtime behavior and observations agree within a documented tolerance for the specified build and scenario. Passing a baseline does not certify every mod, legendary effect, target or build.

## 8. Initial investigation priorities

1. Verify effective curve source and client load order; reconcile the 10mm raw damage field, level curve, default configuration and item-card observations.
2. Establish event timing and reload semantics for direct semi-auto/automatic weapons; preserve the existing MVP method as historical until a revised method is independently validated.
3. Trace a launcher through its explosion curve, then verify impact/explosion contribution and target behavior.
4. Trace Flamer direct and intrinsic burn components, including DoT reapplication; separately validate a drill/automatic-melee contact model.
5. Add shotgun aggregation, split channels, charge and spin-up; validate their interactions and mod-driven reclassification.
6. Expand to every catalog identity and publish a coverage matrix with supported, partial, unsupported and unknown states. Add weighted ranking only after comparable metrics and user-selectable scenarios are defined.

## Sources and evidence

- Existing project mechanical specification supplied with the project, especially its family coverage, evidence and timing methodology sections: `MECHANICAL-INTELLIGENCE-SPEC.md`.
- [10mm reference script](https://github.com/aprieger/Fallout_76_Vault_Analyst/blob/main/tools/game-data/reference_10mm.py) and [10mm native fixture](https://github.com/aprieger/Fallout_76_Vault_Analyst/blob/main/test-fixtures/native-optimizer-10mm.json).
- [Specialized weapon reference script](https://github.com/aprieger/Fallout_76_Vault_Analyst/blob/main/tools/game-data/reference_specialized.py) and [specialized native evidence](https://github.com/aprieger/Fallout_76_Vault_Analyst/blob/main/evidence/phase7-tasks/specialized-native.json).
- [Bethesda: C.A.M.P. Revamp combat release notes](https://bethesda.net/en-US/news/fallout-76-c-a-m-p-revamp-combat-release-notes-full): charge, bash, thrown weapons, ramp and changed mods. Historical release notes are evidence of changes, not proof of today's full rules.
- [Bethesda: Milepost Zero release notes](https://fallout.bethesda.net/en-US/news/fallout-76-milepost-zero-release-notes): damage-over-time changes.
- [Bethesda: Skyline Valley release notes](https://fallout.bethesda.net/en-US/news/fallout-76-skyline-valley-release-notes): automatic melee split-damage changes.
- [Bethesda: April 21, 2026 update notes](https://bethesda.net/en-US/news/fallout-76-update-notes-april-21-2026): multi-projectile explosion resistance changes.
