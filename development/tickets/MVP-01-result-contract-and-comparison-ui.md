# MVP-01 — Result contract and base-versus-mod UI

**Priority:** P0 · **Area:** UI/API contract · **Depends on:** None

## Problem

The calculator currently shows a single “Projected stats” block. It does not show base stats separately from selected-mod contributions and projected values. Missing, partial, unsupported, and fully supported fields do not have a consistent user-facing contract.

## Scope

- Define a response shape and UI presentation for base values, selected effects/contributions, projected values, and per-field status.
- Define statuses at least for supported, partial, unsupported, and missing. Include reasons and whether a selected effect contributed.
- Show base stats immediately after choosing a catalog base item, before any mods are selected.
- Show source/catalog snapshot and curve provenance alongside applicable values.
- Keep inventory observations separate from catalog projections.
- Keep detailed record traces secondary to the normal calculator workflow.

## Acceptance criteria

- Selecting any catalog base weapon, armor, or power armor displays available base stats before mods.
- The UI distinguishes base, selected-mod contribution, and projected value without requiring a raw trace.
- Every incomplete, missing, or unsupported material field has a visible reason; an unapplied mod is never represented as applied.
- Imported item-card observations and catalog-derived values have distinct labels.
- No missing or unsupported value is silently rendered as zero.
- Existing simulator API consumers are updated together or the API version/contract is explicitly handled.

## Verification

- Add API/UI tests for each status and for no-mod versus one-mod display.
- Manually inspect the base and projected panels for all three equipment kinds.
