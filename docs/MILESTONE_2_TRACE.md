# Milestone 2: record tracing and open validation

The simulator's **Inspect game-data trace** button requests `/api/trace` for the selected catalog base, level and mods. It shows base raw stats; curve record ID, path, hashes and exact point when available; default roots; selected mods; linked records; raw property/condition bytes; and unresolved items. Expand the full record trace for operation IDs, raw bytes, source snapshot and links. Property names/numeric values are decoded only for a small set of weapon fields; operation order and runtime behavior are unresolved. Default roots and selected mods are traced separately: the trace does not assert that the selections replace defaults or calculate final damage.

In the inventory inspector, **Compare with this item in simulator** chooses an observed card for side-by-side reference. The user must select a catalog base and mods manually. This is a comparison only, not proof that the inventory item maps to that base or has those mods. The fractional `weaponDisplayRange`, when available, is captured independently on the next inventory import. Existing inventory imports retain their original fields until reimported.

New refreshes index `AMMO`, `PROJ`, `EXPL`, `ENCH`, `MGEF`, `PERK`, and `LVLI` records in addition to the previous types. Tracing supports the indicated WEAP DNAM ammo → AMMO DNAM projectile → PROJ DNAM explosion links, EITM enchantment → ENCH EFID magic-effect links, and OMOD property FormID references where structurally supported. Missing records, unsupported versions, malformed layouts and unsupported operations are reported. Indexing a record does not mean every linked effect or ammo override is decoded; PERK/LVLI semantics, effective load order, actual crafting restrictions, runtime conditions and full mod compatibility remain unresolved. Existing databases must be refreshed from game files to get newly indexed record types; a catalog-only rebuild cannot recover omitted records.

## Worked example from the provided database

The following observations were generated from the supplied refreshed database using its recorded ESM and Startup archive hashes. Its actual game build and archive override order were not established. They are extracted evidence, not validation against a running game or proof of complete runtime composition.

- Base `WEAP 00004822`, Editor ID `10mm`, raw base damage **18**. The version-supported DNAM fields include raw reach **1**, minimum range **1270**, maximum range **2538**; their physical units remain unknown.
- At level 45, `CVT0 → CURV 0080F206 → player/damage/damage_universal_tier22.json` contains the exact point **77**. This is not added to 18 or automatically certified as final card/combat damage.
- Its default template roots in this database are `001F660E`, `0005E8A1`, `0005E633`, `0005EAE6`, `0005E9BD`, `0004F21D`, and `0037D0C1`; the trace traverses their included records where the structural layout permits.
- A manually selected long-barrel catalog candidate `OMOD 0000469C` references included `OMOD 0027ABFA`. The latter contains a MaxRange property (`3`), function `1`, float value `0.5`, among other properties. The raw data establishes these fields, not that a particular multiplication/precedence is confirmed in-game. The trace does not claim the chosen barrel is installed on the imported item.
- The older index did not retain referenced ammo `AMMO 0001F276`, so the trace reports it missing rather than inventing its projectile or projectile range. Re-refresh with the updated extractor to examine the newly indexed chain.

## Range evidence collection

Treat raw WEAP min/max, raw projectile range, melee reach, unrounded exported `weaponDisplayRange` and card `$rng` as distinct values. `0.0468` remains an experimental candidate, not a general rule. For each capture record client build, source hashes, date, weapon level, workbench/default attachments, any one-mod change, player effects and the exported floating value and card integer. Test a factory 10mm and single-mod variants, then shotgun, energy and launcher families, with samples near rounding boundaries. Compare traces from the same build and configuration; do not infer a universal conversion from card integers or call a projectile's range the weapon card range.

## Remaining milestone work

This is an initial diagnostic implementation, not completion of Milestone 2. The app does not yet establish verified compatible versus incompatible versus unknown for every mod; the existing target lists are partial candidates and rejections can mean unknown. Legendary collection eligibility and effect semantics remain unresolved. Full default replacement, all OMOD conditions and operators, level interpolation, ammo overrides, script effects, item-instance mapping and persisted manually confirmed configurations are not implemented. Controlled same-build observations are still needed for range and final card/combat values. Trace output reports partial status and blockers instead of implying those behaviors have been proven.

## Legendary distribution paths

The full trace includes structural paths from an `LGDI` applicable item list through supported `LVLI` and `FLST` entries to the selected base. Recent-form-version LVLI records use four-byte `LVLO` references. Older layouts, conditions and malformed lists are flagged as incomplete. A list path is evidence that a distribution record references a base; it does **not** confirm crafting eligibility, a specific legendary mod, drop chance or conditions. The trace does not change the eligibility of any option. Archive override order remains unknown.

In the supplied refreshed database, `LegendaryItems_Weapons_Ranged_Rank1` (`LGDI 00417C42`) refers to `LegendaryItems_LL_Weapons_Ranged_All` (`LVLI 00417C45`), whose list includes `WEAP 00004822`. The trace finds 25 structural LGDI paths to that weapon, including reward-specific entries; their conditions remain unresolved and should not be treated as 25 independent crafting authorities.
