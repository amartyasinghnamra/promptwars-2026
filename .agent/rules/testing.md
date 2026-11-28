# Testing and regression rule

- Establish a baseline build/test before changing a working system.
- Add tests for new behavior and bug fixes.
- Cover happy paths, invalid input, boundaries, permissions, empty/loading/error states and provider failures as appropriate.
- Run targeted tests after each change, then relevant regression checks.
- Run formatter, linter, type checker, unit/integration/e2e tests and production build when available.
- Do not delete, skip, weaken or rewrite a failing test merely to obtain a green run. Investigate and explain.
- Never claim a test passed unless it was run and its result observed.
- If a check cannot run, record command, reason and remaining uncertainty in `PROJECT_PROGRESS.md`.
- Before deployment, run the available full suite and manually smoke-test the production build.
- Keep a known-good demo path. Avoid risky changes immediately before judging.
- A task is DONE only when acceptance criteria and evidence are recorded, tests are satisfactory or limitations accepted, documentation updated, and commit/push status recorded.
