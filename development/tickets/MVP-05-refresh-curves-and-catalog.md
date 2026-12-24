# MVP-05 — Refresh curves and catalog as one source snapshot

**Priority:** P0 · **Area:** Refresh/provenance · **Depends on:** None

## Problem

Curve importing and catalog building exist, but a refresh must ensure that records and curve data used by the calculator come from one coherent staged update. Provenance currently leaves game build/load order unknown and warns that archive overrides are unresolved.

## Scope

- Inspect and complete the existing refresh pipeline so required local game files are extracted, curves are imported, curve links are resolved, and catalog records are built from the same staged source before publication.
- Publish related catalog and curve data atomically; preserve the previous working catalog and inventory on failure.
- Record source hashes, extraction timestamp, decoder/model revisions, and explicit unknown values for game build/load order.
- Detect and report missing, ambiguous, malformed, and unsupported curve links/points.
- Surface the active snapshot and data warnings to the calculator without requiring raw trace inspection.
- Document current archive precedence limits; do not claim effective patch override resolution unless implemented and evidenced.

## Acceptance criteria

- A successful refresh publishes a catalog and curves that reference the same staged source set.
- A failed refresh leaves prior catalog, curves, and imported inventory available.
- Refresh does not require manual CLI steps to import curves or rebuild the catalog.
- Snapshot provenance and unresolved-source warnings are visible in the app.
- Tests cover source change during refresh, malformed/missing curve data, successful publish, and failure preservation.

## Out of scope

Inferring game build from hashes or claiming archive precedence that the local extractor cannot establish.
