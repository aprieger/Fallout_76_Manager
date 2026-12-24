# MVP-04 — Supported legendary effects

**Priority:** P0 · **Area:** Effects and eligibility · **Depends on:** MVP-01, MVP-02, MVP-03

## Problem

The catalog includes legendary records and candidates, but some eligibility is unverified and those candidate effects are deliberately not applied. Other effects may be partial or conditional. The spec requires selecting legendary mods and seeing supported stats update without presenting unverified results as complete.

## Scope

- Select a small MVP subset of legendary effects that have enough evidence for target eligibility, slot, operation, and required conditions.
- Apply supported effects to the appropriate base/projected stat through the shared result contract.
- Represent conditional effects as an explicit supported state input only when the condition and operation are understood; otherwise mark them unsupported for projection.
- Exclude unverified candidates from applicable choices or show them in a clearly separate disabled/unapplied section.
- Preserve the selected effect identity and explain whether it contributed to each projected stat.

## Acceptance criteria

- At least one supported legendary option per applicable equipment category is exercised where the current catalog contains evidence; if no supported option exists for a category, the UI explains why and the ticket records the evidence gap.
- Supported selections update the correct projected stat immediately.
- Unverified, conditional-unknown, and unsupported effects cannot silently change or appear to change projected values.
- Slot conflicts and target mismatches are rejected by the backend, not only hidden in the UI.
- Tests cover applied, inactive/conditional, unsupported, unverified, wrong-target, and duplicate-slot cases.

## Out of scope

Every legendary effect, player perk cards, and broad runtime condition emulation.
