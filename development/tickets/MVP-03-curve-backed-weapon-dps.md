# MVP-03 — Curve-backed catalog weapon damage and DPS

**Priority:** P0 · **Area:** Calculation · **Depends on:** MVP-01, MVP-02, MVP-05

## Problem

The simulator attaches an exact-level curve estimate after calculating other stats. When a curve-derived damage value exists, it does not currently feed the catalog weapon DPS calculation. Native weapons often expose raw damage and attack delay rather than a validated attacks-per-second field.

## Scope

- Define and document which catalog weapon damage field is used for a given supported weapon profile and level.
- Use a linked curve point only when the record link, curve domain, and meaning are supported. Keep raw base damage visible separately.
- Ensure the final damage value shown in the projection is the same value used as the damage input to DPS.
- Define a supported firing-only catalog DPS convention and only derive attack cadence when its source field conversion is validated for that weapon profile.
- Mark DPS unavailable when required damage or cadence inputs are absent/unsupported. Do not substitute zero or an unvalidated attack-delay conversion.
- Recompute projected DPS when level or a supported damage/cadence mod changes the applicable input.

## Acceptance criteria

- A supported curve-backed weapon at a level with a valid point displays raw damage, curve-derived damage, supported mod changes, and final projected damage with clear labels.
- Catalog DPS uses the final projected damage value shown in the result.
- Changing level or selected supported mods updates damage and DPS immediately and consistently.
- Missing/ambiguous curve links or unsupported cadence produce an explicit unavailable/partial status and reason.
- Tests prove curve value replacement/combination policy and DPS recomputation, including missing curve and missing cadence cases.

## Out of scope

Reload timing, hit chance, enemy resistance, criticals, and encounter DPS.
