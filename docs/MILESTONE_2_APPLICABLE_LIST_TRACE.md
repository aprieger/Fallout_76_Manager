# Applicable-item and condition evidence

In the simulator open **Check another mod’s compatibility evidence**, search for a catalog mod, select it and choose **Check mod**. The app shows the existing structural status plus **distribution records and related recipes**. Expand **View paths and raw conditions** for the full JSON trace. The check does not select the mod or assert the mod can be crafted.

For a selected base and mod, the trace follows:

- LGDI `ANAM` applicable-item lists through supported modern LVLI `LVLO` and FLST `LNAM` paths to the selected base, preserving list-level and entry-level fields and raw conditions.
- LGDI `BNAM` roots through supported nested OMOD include arrays to the selected mod, preserving include flags, source versions, and raw constraints on each path.
- LGDI `CNAM`/`DNAM` filter entries, including their source slot, index relative to the first entry for that slot, referenced root and whether the keyword appears in the base record's raw KWDA. These observations do not evaluate the filter or account for inherited keywords.
- COBJ records whose `CNAM` created-object reference directly matches the selected OMOD, along with raw workbench, learning, condition, requirements and optional condition-form references. A matching recipe is not proof that the selected equipment can use it.
- OMOD `ENAM` and COBJ `RCND` condition-form references when present, and indexed CNDF condition fields. An unindexed or wrong-type target remains unresolved.

CTDA payloads of exactly 32 bytes expose their fixed structural fields (type byte, function ID, comparison and parameter bytes, and run-on value); the app does not evaluate functions, comparisons, grouping or conditions. Unsupported lengths and layouts, unknown referenced forms, cycles, traversal limits, malformed filters and version-incompatible layouts are flagged. The trace has explicit caps and an incomplete-scan indicator; no found path or passing raw keyword check is a compatibility guarantee, and no missing path proves incompatibility. The previous compatibility-status behavior is unchanged. Raw records and source snapshot metadata remain available in the trace.

The extractor now indexes CNDF records on a game-data refresh. Existing databases can use their previously indexed lists, mods and recipes immediately, but CNDF targets will remain missing until a successful refresh includes them; absence can also mean an unresolved reference or another load-order issue. Refresh creates a new catalog snapshot and may require significant disk space. The existing single-master import still does not resolve game archive/plugin override order. No gameplay rules or legendary effects are applied by this trace.

## Observed examples, not certification

In the supplied refreshed snapshot, 10mm `WEAP 00004822` and Bloodied `OMOD 004F6AA0` are linked through `LGDI 00417C42`, item list `LVLI 00417C45` and a legendary crafting mod collection. COBJ `00786C62` references that OMOD as its created object. The 10mm Standard Long Barrel `0000469C` has a separate directly linked recipe `002E6947`. A T-60 arm/Chameleon selection also produced structural item-list, collection and recipe links. These examples demonstrate parser behavior, not runtime eligibility; original build, overrides, conditions and player requirements remain unverified.
