# MVP-06 — Inventory metric and missing-data behavior

**Priority:** P1 · **Area:** Inventory/UI · **Depends on:** MVP-01

## Problem

Imported weapon DPS is calculated as exported damage multiplied by displayed fire rate divided by ten. It is an approximate firing-only metric and is unreliable for some weapon families. Missing values must remain distinct from zero, and armor/power-armor physical resistance is not a complete defensive score.

## Scope

- Keep the list metric explicitly labeled as approximate firing-only DPS with reload excluded.
- Document the formula and known excluded weapon behaviors near the list/details.
- Keep missing, invalid, and unsupported DPS items visible but outside numeric ranking; use deterministic tie ordering.
- Distinguish a valid zero from absent/invalid inputs.
- Label armor/PA physical resistance as an imported partial stat and avoid implying total defense.
- Correct related README wording that says missing resistance ranks as zero if that no longer matches the UI behavior.

## Acceptance criteria

- Numeric DPS rows sort consistently; missing/unsupported rows do not sort as zero or outrank valid numeric values.
- A weapon with actual zero cadence/damage is distinguishable from one with missing or malformed input.
- UI explains that DPS is firing-only and approximate, and that reload/target effects are excluded.
- Armor and power armor do not present partial physical resistance as a total armor rating.
- Tests cover missing, invalid, zero, equal-value, and family-specific supported/unsupported cases.
