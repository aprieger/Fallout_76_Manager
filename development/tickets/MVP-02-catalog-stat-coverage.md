# MVP-02 — Catalog stat coverage for all equipment

**Priority:** P0 · **Area:** Game-data decoding · **Depends on:** MVP-01

## Problem

Catalog decoding currently exposes a narrow set of weapon fields and mostly weight plus physical resistance for armor. The spec requires useful base and projected stats for weapons, armor, and power armor, with unsupported data identified honestly.

## Scope

- Audit current native record decoders against the active locally extracted catalog and identify useful fields for each equipment kind.
- Decode additional weapon, armor, and power-armor fields only where record layout, units, and interpretation are supported by source evidence.
- Preserve damage/resistance channels separately; do not collapse unlike types into an unexplained scalar.
- Apply supported ordinary OMOD operations to the applicable fields and report unsupported operations/conditions.
- Label records with no usable decoded fields and prevent them from appearing as complete projections.
- Retain source form IDs, field provenance, and decoder revision for decoded values.

## Acceptance criteria

- A selected base weapon, armor, and power armor each shows a useful sourced base-stat set from the local catalog.
- Selecting a supported ordinary mod updates only the fields it affects and shows the resulting projected value.
- Unsupported data remains visible as unsupported/missing with a reason; it is not silently dropped from a complete result.
- Resistance and damage channels remain individually identifiable where source data supports them.
- Synthetic record fixtures cover supported layouts, malformed layouts, and unsupported operations.

## Out of scope

Enemy damage application, complete mod crafting proof, and decoding every native field.
