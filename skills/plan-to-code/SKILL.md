---
name: plan-to-code
description: Implement an approved code plan in the repository while preserving its specification and acceptance criteria.
---

# Plan to code

Implement the approved plan and keep the changes aligned with the spec.

## Workflow

1. Read repository instructions, approved spec, and plan. Inspect current git status and relevant files before editing; preserve unrelated user changes.
2. Follow the plan in dependency order. Recheck callers and data contracts when the repository differs from the plan, and update the plan or report the mismatch rather than forcing a stale assumption.
3. Make focused changes using existing project style. Keep parsing, domain logic, persistence, HTTP handling, and rendering responsibilities consistent with surrounding code.
4. Add no new dependency unless the spec/plan requires it. For database changes, preserve existing data and use migration-safe initialization/update behavior.
5. Add or update implementation code only. The `test-generation` skill owns broad test creation; add a minimal regression test here only when necessary to implement safely, and note it for the test stage.
6. Review the diff for scope, error paths, missing values, security/privacy, and compatibility. Do not run tests here; `validation` owns test and server execution.

## Output

Implemented changes, a concise file/change summary, any deviation from the approved plan, and a handoff listing behaviors that need tests and manual verification.

## Constraints

- Do not claim completion of acceptance criteria that have not been verified.
- Do not overwrite unrelated local work or include database/game/export artifacts.
- Keep UI labels and documentation honest about estimates, partial coverage, and unknown values.
