---
name: validation
description: Validate completed changes by running the test suite and starting the local web server for a smoke check.
---

# Validation

Verify the implementation and generated tests against the approved spec. This stage runs commands and starts the server; it does not silently alter code to mask failures.

## Workflow

1. Read repository instructions, spec, plan, and implementation/test handoffs. Inspect `git diff` and current status to understand what will be validated.
2. Run focused tests first when available, then run the documented suite: `python -m unittest discover -s tests -v`.
3. Start the application with an isolated temporary database and a non-default local port where practical: `python -m fallout_manager.server --db <temporary-path> --port <port>`. Confirm supported CLI flags from `python -m fallout_manager.server --help` or source before relying on them.
4. Smoke-check the listening server and key static/API routes (at minimum `/`, `/api/state`, and relevant changed endpoints). Use only synthetic data. Stop the server cleanly after checks.
5. For UI changes, exercise the affected browser flow when a browser is available; otherwise record precise manual steps and the limitation. Do not claim browser verification without performing it.
6. Map each acceptance criterion to test output or a manual observation. Report command, outcome, and failures. If a check fails, return the evidence and likely owning stage; do not weaken tests or requirements.

## Output

A validation report with environment, commands run, test results, server/smoke-check results, criterion coverage, and remaining limitations. Link logs or artifacts only if they are safe and useful to retain.

## Safety and data

- Use a temporary database; do not point smoke checks at the user's `fallout.sqlite`.
- Bind locally. The app has no authentication and should remain on localhost.
- Do not use real game files or personal exports as test inputs, and do not commit generated databases or logs containing private data.
