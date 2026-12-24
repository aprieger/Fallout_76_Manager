---
name: spec-to-code-plan
description: Convert an approved feature specification into a repository-grounded, sequenced implementation plan.
---

# Spec to code plan

Create an implementation plan from an approved spec without implementing it.

## Workflow

1. Read repository `AGENTS.md` instructions and the approved spec. Read `development/PROJECT_SPEC.md` for product constraints where relevant.
2. Inspect current source, tests, schemas, and static assets to establish the actual change surface. Search symbols and callers before proposing edits.
3. Map each acceptance criterion to one or more concrete code/test changes. Identify dependencies and order work so foundational contracts land first.
4. Include likely files/modules, their responsibilities, API and data contract changes, migration/rollback considerations, error handling, and compatibility constraints. Mark uncertain areas as discovery tasks rather than asserting facts.
5. Define test approach and commands, using existing conventions. Include focused unit/integration coverage and manual browser steps only where needed.
6. Identify risks, edge cases, and a completion checklist. Avoid unrelated refactors and speculative scope.
7. Save to the location requested; otherwise use `development/plans/<ticket-id>-plan.md`.

## Output

An ordered plan with: goal, assumptions, affected surfaces, implementation steps, criterion-to-step mapping, validation steps, risks, and done criteria. Keep it actionable enough for `plan-to-code` to follow without reinterpreting the spec.

## Constraints

- Do not edit production or test code in this stage.
- Preserve unknown-versus-zero semantics, local-first operation, and existing data unless the approved spec explicitly changes them.
- Never propose handling proprietary game files or private inventory data by committing them.
