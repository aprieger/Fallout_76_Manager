# MVP Tickets

Tickets implement [`../PROJECT_SPEC.md`](../PROJECT_SPEC.md) using the gaps recorded in [`../MVP_GAP_ANALYSIS.md`](../MVP_GAP_ANALYSIS.md). The project spec is authoritative if wording differs.

## Suggested order

| Order | Ticket | Depends on | Main result |
|---:|---|---|---|
| 1 | [MVP-01 Result contract and base-versus-mod UI](MVP-01-result-contract-and-comparison-ui.md) | — | Clear base, applied effects, projection, and incomplete-result states |
| 2 | [MVP-02 Catalog stat coverage for all equipment](MVP-02-catalog-stat-coverage.md) | MVP-01 | Useful sourced base and projected stats for weapons, armor, and power armor |
| 3 | [MVP-03 Curve-backed catalog weapon damage and DPS](MVP-03-curve-backed-weapon-dps.md) | MVP-01, MVP-02, MVP-05 | One consistent projected damage value feeds DPS |
| 4 | [MVP-04 Supported legendary effects](MVP-04-supported-legendary-effects.md) | MVP-01, MVP-02, MVP-03 | A small truthful, working legendary subset |
| 5 | [MVP-05 Refresh catalog and curves as one source snapshot](MVP-05-refresh-curves-and-catalog.md) | — | Programmatic refresh with coherent data and provenance |
| 6 | [MVP-06 Inventory metric and missing-data behavior](MVP-06-inventory-metric-and-missing-data.md) | MVP-01 | Honest, deterministic imported inventory ranking |
| 7 | [MVP-07 Focused responsive UI and browser walkthrough](MVP-07-ui-and-browser-verification.md) | MVP-01 through MVP-06 | Usable, verified end-to-end MVP flows |

Tickets can be implemented in parallel when dependencies permit, but each should be completed and verified against its own acceptance criteria. These tickets do not include player builds, perks, buffs, targets, or encounter simulation.
