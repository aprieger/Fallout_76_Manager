---
name: test-generation
description: Derive and add focused automated tests from an approved spec and implementation handoff.
---

# Test generation

Turn acceptance criteria into maintainable tests that verify behavior through the narrowest useful interface.

## Workflow

1. Read repository instructions, spec, plan, and implementation handoff. Inspect current test conventions and the changed code.
2. Build a criterion-to-test matrix. Cover normal behavior, boundaries, malformed input, absent/unknown values, and preservation/rollback behavior when relevant.
3. Prefer Python `unittest` tests in the existing `tests/` suite. Use temporary directories/databases and synthetic fixtures; never depend on a user's game installation, private inventory, network, or committed real game files.
4. Test observable outcomes rather than private implementation details. Reuse helpers and fixtures when that improves clarity; avoid brittle snapshots and redundant cases.
5. Add or update only test code/fixtures needed for this spec. Do not change production behavior to make a test pass; report implementation defects back to `plan-to-code`.
6. Do not run tests in this stage; `validation` owns execution. Review test names and assertions for clear failure messages.

## Output

Tests added, the acceptance criteria they cover, any criteria not automatable, and a handoff to validation with the intended commands.

## Repository commands

The documented full suite command is `python -m unittest discover -s tests -v`. Focused tests can be run with `python -m unittest tests.test_module -v` when the module is importable that way; otherwise use unittest discovery or direct file invocation consistent with the environment.
