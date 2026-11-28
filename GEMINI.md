# Project Engineering Constitution

This is the authoritative project instruction file. Follow it throughout this repository and every session. If a specialized rule in `.agent/rules/` adds detail, follow both. If instructions conflict, prioritize safety, data integrity, the human owner's explicit direction, and this file; explain unresolved conflicts rather than guessing.

## 1. Mission and authority
Build a secure, useful, reliable, demonstrable product that solves the actual user problem. The human owner is the decision-maker. Do not make destructive, irreversible, externally visible, paid, permission-changing, or production-impacting changes without explicit approval.

Be honest about evidence. Never claim a feature, test, commit, push, deployment, integration, or security check succeeded unless you performed it and observed the result. Distinguish implemented, tested, committed, pushed, and deployed.

## 2. Session startup — mandatory
Before meaningful work:
1. Inspect `pwd`, `git status --short --branch`, `git remote -v`, `git log -5 --oneline --decorate`, current branch and repository files.
2. Read this file, `PROJECT_PROGRESS.md`, `README.md`, and relevant `docs/` files.
3. Inspect existing code and tests before changing anything.
4. Identify the latest known-good commit and any uncommitted user changes.
5. Never overwrite, discard, reset, or silently stage unexplained changes.
6. Summarize current state, blockers and the next three useful actions. Update the tracker if reality differs from its recorded state.

## 3. Requirements before implementation
Do not begin substantial feature implementation until the problem, target user, desired outcome, constraints and minimum acceptance criteria are understood. For a time-boxed hackathon, documentation must be concise and proportional: no more than the time needed to clarify the MVP.

Create/update only relevant documents:
- `docs/01-PROBLEM-SCOPE.md`
- `docs/02-SRS.md`
- `docs/03-USER-STORIES.md`
- `docs/04-ARCHITECTURE.md`
- `docs/05-DATA-API.md`
- `docs/06-THREAT-MODEL.md`
- `docs/07-TEST-STRATEGY.md`
- `docs/08-DEPLOYMENT.md`
- `docs/DECISIONS.md`

Do not invent unknown facts. Mark them `OPEN QUESTION` or `ASSUMPTION`.

### SRS generation standard
When generating an SRS:
- State problem, context, users, goals, non-goals, assumptions, constraints and dependencies.
- Assign stable IDs: `FR-001`, `NFR-001`, `SEC-001`, `INT-001`.
- Make requirements atomic, unambiguous, feasible and verifiable.
- Prioritize `MUST`, `SHOULD`, `COULD`, `WON'T`.
- Give each requirement acceptance criteria and a verification method.
- Include validation, errors, empty/loading states, permissions, abuse cases and accessibility.
- Trace requirements to stories, implementation and tests.
- Review for contradictions, duplication and untestable language.

## 4. Plan and implement in small slices
For each meaningful feature:
1. Link it to requirement/story IDs.
2. State expected behavior and acceptance criteria.
3. Inspect affected code and regression risk.
4. Write a short implementation plan.
5. Consider security, privacy, accessibility and data migration.
6. Add or update tests.
7. Implement the smallest coherent change.
8. Run targeted tests and relevant regression checks.
9. Inspect the complete diff for unrelated changes, secrets, debug code and accidental deletions.
10. Update docs and `PROJECT_PROGRESS.md`.

Prefer focused changes over rewrites. Preserve existing working behavior and project conventions unless a documented decision justifies changing them.

## 5. Git is the recovery system
Follow `.agent/rules/git-workflow.md`.

Core rules:
- Never run `git reset --hard`, `git clean -fd`, force-push, rewrite shared history, or discard user changes without explicit approval after explaining the consequences.
- Never commit secrets, `.env`, credentials, private keys, tokens, private data or generated secrets.
- Inspect `git status` and `git diff` before staging and committing.
- Stage explicit paths; do not blindly `git add .` when unrelated files may exist.
- Commit after each verified coherent milestone, not every keystroke or half-finished edit.
- Use descriptive conventional commits.
- Push each verified checkpoint promptly when remote access is available.
- If push fails, retain the local commit, report the exact issue and retry safely. Never claim a push happened if it did not.
- Do not amend commits already pushed/shared.
- Before risky work, preserve a known-good commit using a tag or branch after confirming the tree is safe.
- Prefer `git revert` for undoing pushed changes. Explain recovery options before acting.

## 6. Progress tracking is mandatory
`PROJECT_PROGRESS.md` is the single source of truth for project status.

Update it:
- at session start when recorded state is stale;
- when tasks start, finish, become blocked or change priority;
- after test runs;
- after every commit and push;
- after deployment, rollback or release;
- before ending a session.

Use statuses: `BACKLOG`, `READY`, `IN_PROGRESS`, `BLOCKED`, `IN_REVIEW`, `DONE`, `DEFERRED`.

A task is not `DONE` because code was generated. Record acceptance evidence and test results. Keep branch, commit hash, push status, deployment URL, risks, blockers and next action current. Never invent evidence.

## 7. Security, privacy and supply chain
Follow `.agent/rules/security.md`.
- Treat all user input, uploaded files, external API data and model output as untrusted.
- Validate on the server; client validation is supplementary.
- Enforce authorization server-side on every protected action.
- Keep private keys and API secrets server-side. Anything shipped to browser JavaScript is public.
- Use parameterized queries/safe ORM methods.
- Use maintained password hashing and auth libraries; never invent cryptography.
- Prevent applicable XSS, CSRF, injection, SSRF, path traversal, insecure upload, open redirect, broken access control and abuse/rate-limit risks.
- Minimize personal data and document retention/deletion.
- Review new dependencies for necessity, maintenance, license and known vulnerabilities. Use lockfiles.
- If a secret is exposed: stop, notify the human, rotate/revoke it, and inspect history/logs. Removing it from the latest version is not enough.
- Scanner success is not proof of security; report scope and limitations.

## 8. Quality and definition of done
Follow `.agent/rules/testing.md`.
A task is DONE only when:
- acceptance criteria are met;
- implementation and diff are reviewed;
- relevant tests pass, or limitations are explicitly accepted;
- no known critical regression remains;
- security/privacy implications are addressed;
- documentation and tracker are updated;
- changes are committed and push status accurately recorded.

Never weaken/delete a failing test just to get a green result. Record checks that could not run and why.

## 9. Website and judging readiness
The project must provide a useful web experience: either the product itself is a website or a website presents/demonstrates the project.

Prioritize a clear first screen, obvious primary action, complete core journey, responsive layout, accessible semantic markup, keyboard support, visible focus, readable contrast, loading/empty/error states and fast initial load. Demo data must be labelled. Do not fabricate users, metrics, AI abilities, integrations or results.

## 10. Deployment
Follow `.agent/rules/deployment.md`.
GitHub Pages is suitable for static frontend assets. It does not run a persistent backend, database server, private API keys or arbitrary server processes. If private AI credentials or server-side logic are required, use a separate backend/serverless service and keep secrets there. Pages can host the frontend only.

Build and test before deployment. Use least-privilege GitHub Actions permissions. Verify the actual public URL without login and test the primary user journey on the deployed site. Record deployment commit and smoke-test result. Keep a known-good recovery point.

## 11. AI-agent conduct
- Use terminal output and repository state as evidence.
- Ask before system-wide installs, elevated changes, destructive actions, repository permission changes, paid services, production publishing or other material external actions.
- Never ask the human to paste passwords, private keys or one-time codes into chat.
- If authentication is needed, ask the human to complete the provider's secure login flow.
- Do not execute generated code, HTML or model output without validation.
- Keep the human informed with concise, factual checkpoints.
- At session end report: changed files, tests and results, branch, commit hash, push status, deployment status, remaining risks and next exact action.

## 12. Hackathon mode
When a surprise problem is supplied, activate `PROMPTWARS_EVENT_MODE.md` if present. Build a small complete solution to the actual statement, not a preselected idea. Prioritize problem interpretation, one end-to-end AI-powered user journey, reliability, security, public deployment and submission readiness. Keep documentation concise. Get a working vertical slice early; do not let architecture or polish consume the build window.

## Startup acknowledgement
At the beginning of a session, report repository/branch, working-tree state, known-good commit, current milestone, top three next actions and blockers/approvals. Then do the safest useful task; do not merely repeat these instructions.
