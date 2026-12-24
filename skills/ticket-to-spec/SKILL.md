---
name: ticket-to-spec
description: Turn an issue, bug report, or feature ticket into an evidence-based, testable project specification.
---

# Ticket to spec

Convert a user ticket into a clear implementation specification before code changes begin.

## Inputs

- Ticket text, issue URL/content, or a problem description.
- Relevant repository instructions (`AGENTS.md`) and project docs.
- Current implementation, inspected only as needed to establish behavior and scope.

## Workflow

1. Read repository instructions and the authoritative project specification. For this repository, `development/PROJECT_SPEC.md` is authoritative for product behavior and `development/tickets/README.md` describes ticket ordering.
2. Inspect relevant code and tests to distinguish the reported behavior from assumptions. Do not treat historical/archive plans as current requirements unless the ticket explicitly revives them.
3. Record ambiguous details and resolve only what repository evidence supports. Keep unresolved product decisions visible as questions; do not invent behavior.
4. Write a concise spec with: problem/user outcome, current behavior and evidence, in-scope requirements, explicit out-of-scope items, data/API/UI behavior, failure and missing-data behavior, compatibility/migration concerns, and observable acceptance criteria.
5. Trace each acceptance criterion to the relevant project requirement or ticket statement. Identify dependencies and risks.
6. Do not edit application code in this stage. Save the spec in the location requested by the user; otherwise use `development/specs/<ticket-id>-spec.md` (create the directory if needed) and include a short source/assumption note.

## Output

A reviewable spec that another person can approve or hand to `spec-to-code-plan`. If the ticket cannot be made testable without a product decision, state the decision needed and continue specifying the independent parts.

## Quality bar

- Requirements describe externally observable behavior, not preferred implementation.
- Acceptance criteria are concrete, independently checkable, and cover relevant errors and absent data.
- Claims about current code are backed by files/tests inspected in this repository.
- Preserve the app's local-first, evidence-conscious behavior and stated scope unless the ticket explicitly changes it.
