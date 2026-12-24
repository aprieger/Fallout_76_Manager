# MVP-07 — Focused responsive UI and browser verification

**Priority:** P1 · **Area:** UX/verification · **Depends on:** MVP-01 through MVP-06

## Problem

The inventory and calculator share a long page with trace and compatibility diagnostics. HTTP checks confirm the server responds, but a real browser walkthrough has not verified visual hierarchy, responsive behavior, or end-to-end interaction.

## Scope

- Keep inventory import/list/inspector and catalog base/mod/projection workflows easy to find and distinguish.
- Keep detailed traces and evidence diagnostics secondary to the standard calculator flow.
- Provide understandable loading, empty, error, partial, unsupported, and refresh status messages.
- Review focus order, keyboard item selection, labels, units, long names, table overflow, and narrow-screen layout.
- Perform a browser walkthrough at desktop and narrow widths using the active imported inventory and catalog.

## Acceptance criteria

- A browser user can import, filter, select, and inspect inventory items, then select a catalog base and add/remove supported mods.
- Main workflows remain usable at desktop and narrow viewport widths without hidden critical controls or unusable horizontal overflow.
- Every calculation warning is visible and understandable without opening raw record traces.
- Keyboard users can reach and operate category tabs, filters, base/mod selectors, and inventory rows.
- Record the browsers/viewports and walkthrough outcomes in the ticket or a linked verification note; fix blocking issues found.
