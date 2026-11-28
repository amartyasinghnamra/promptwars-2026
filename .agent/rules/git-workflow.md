# Git workflow rule

Apply this rule to every repository operation.

## Before changes
- Inspect `git status --short --branch`, current branch, remotes and recent log.
- Preserve all unexplained uncommitted changes.
- Confirm the remote URL and target branch before first push.

## Safe changes
- Use short-lived branches (`feat/...`, `fix/...`, `docs/...`) when useful; keep `main` stable.
- Stage explicit paths. Inspect staged diff with `git diff --cached`.
- Run relevant checks before committing.
- Use conventional commits: `feat:`, `fix:`, `docs:`, `test:`, `chore:`, `refactor:`.
- Commit each tested, coherent milestone. Do not commit every keystroke or broken intermediate state.
- Push immediately after each verified checkpoint when online.
- Verify commit and push with `git log -1 --oneline` and `git status -sb`.

## Prohibited without explicit approval
- `git reset --hard`
- `git clean -fd` or other destructive clean
- force-push
- rewriting shared history
- deleting remote branches/tags
- discarding or overwriting user changes
- changing repository visibility, permissions or collaborators

Never commit `.env`, credentials, tokens, private keys, private user data or secrets. If push fails, keep the local commit and report remote sync as pending. Never claim a push succeeded without observed success.

Before risky work, create a recovery tag/branch from a verified known-good commit after confirming the working tree. For undoing pushed changes, prefer a `git revert` commit. Do not amend a commit that has already been pushed/shared.
