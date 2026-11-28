# PromptWars Event Mode — 29 November 2026

This is a time-boxed addendum to `GEMINI.md`. It changes the pace and documentation depth, not the security, honesty, Git safety or human-approval rules.

## Event details supplied by participant
- Event: PromptWars × Codex Monarch
- Format: Solo, in-person registration
- Theme: Building Generative AI-Powered Applications
- Problem statement: surprise reveal on event day
- Announced build/submission window: 08:00–17:00 IST, 29 Nov 2026
- Finale: 17:00–18:00 IST
- Submission: public GitHub repository, working public project URL without login, short project description and explanation of AI use
- Generative AI use mandatory; one submission per participant; late submissions not accepted.

The participant's registration is offline. The event page text supplied also contains a hybrid-format FAQ; confirm exact venue, check-in and connectivity using organizer communications/dashboard.

## Operating principle
Solve the actual revealed problem. Do not prebuild a speculative product. Prepare the environment and reusable scaffolding only.

## Before reveal
- Verify `gh auth status`, Git identity, repository access, push ability, Antigravity launch, Python/Node and local browser workflow.
- Confirm exact public empty repository URL and branch. Inspect before connecting; do not overwrite existing remote history.
- Have a local starter template, `.gitignore`, README, progress tracker and deployment workflow ready.
- Cache dependencies where permitted; do not assume venue internet.
- Prepare a local demo fallback and mobile hotspot.
- Confirm venue/check-in and event-specific AI/tool rules.

## Rapid workflow after reveal

### 1. Interpret — first 10–15 minutes
Rewrite the prompt in one sentence. Identify user, pain, desired outcome, constraints, judging criteria and deliverables. Select one primary user journey. Mark assumptions and resolve only critical ambiguities.

### 2. Rapid SRS — next 10 minutes
Create concise `docs/02-SRS.md` with:
- 3–7 prioritized functional requirements (`FR-001`...);
- 3–5 relevant non-functional/security requirements (`NFR-001`, `SEC-001`...);
- primary user journey;
- acceptance criteria and verification for each MUST;
- assumptions, constraints and explicit non-goals.

### 3. Architecture — next 10 minutes
Choose the simplest architecture that meets the problem. Record frontend, backend if needed, AI provider/model, data flow, trust boundaries, storage, deployment and secret handling. Avoid unnecessary microservices, complex auth and custom infrastructure.

### 4. Build a vertical slice first
Implement in this order:
1. App loads and explains its purpose.
2. User can provide required input.
3. Core AI-powered task genuinely works.
4. Output is useful and understandable.
5. Loading, errors, invalid input and empty states work.
6. Judge can complete the main flow without assistance.

Use a real AI integration when available and permitted. If a fallback uses sample data, label it honestly. Never claim a mock response is a live model result.

## Suggested time allocation
Adapt to actual problem-release time and event instructions. Within the available build window:
- 0:00–0:20 interpret prompt and rubric.
- 0:20–0:40 rapid SRS and architecture.
- 0:40–3:30 build core end-to-end journey.
- 3:30–4:30 AI integration, validation and errors.
- 4:30–5:30 tests, security and regression fixes.
- 5:30–6:30 usability, responsive layout and demo.
- 6:30–7:30 deploy and smoke-test.
- Final 30–60 minutes: README, submission description, final checks and submit early.

This is a guide, not a reason to delay deployment. Publish a minimal working version once stable, then improve it.

## AI and security quick checks
- Never place provider API keys in frontend code, static bundles, public repository files or client-visible environment variables.
- GitHub Pages is static hosting. If a private key is needed, use a backend/serverless service with server-side secrets.
- Validate input and limit payload size.
- Treat model output as untrusted; render safely and validate structured data.
- Handle timeout, rate limit, malformed output and provider failure.
- Minimize sensitive data sent to providers.
- Explain the actual model/API and AI contribution in README/submission.
- Follow event rules on providers, internet, generated code and attribution.

## Git checkpoints
- Make a clean baseline commit.
- Commit each verified coherent milestone: scaffold, working UI, AI flow, validation/security, deployment, final polish.
- Push promptly after each verified checkpoint if online.
- Stage explicit paths and inspect diffs.
- Never force-push, hard-reset, clean unknown files or discard user work.
- Tag the first working vertical slice, e.g. `v0.1-working-demo`.
- If a feature breaks the demo, revert that feature commit or return to the known-good checkpoint safely.
- If offline, keep local commits and record remote as pending; push when connectivity returns.

## Deployment
Use GitHub Pages for static frontend only. If backend logic/private secrets are required, deploy a separate backend/serverless service. Configure Actions with least privilege. Verify public URL without login and test the real core journey. Keep local run instructions as fallback.

## Final submission checklist
- [ ] Public GitHub repository opens without authentication.
- [ ] Source, README, setup and meaningful commit history are present.
- [ ] Public project URL opens without login.
- [ ] Deployed core journey works.
- [ ] AI use is genuine and accurately explained.
- [ ] No secrets or private data are committed.
- [ ] README explains problem, solution, features, architecture, AI use, setup and limitations.
- [ ] Demo script is ready.
- [ ] Submission description matches the actual implementation.
- [ ] Both links submitted on Hack2Skill.
- [ ] Submit before 17:00 IST, not at the final minute.
- [ ] Save submission confirmation.

## Agent behavior under pressure
Be concise and action-oriented. Surface blockers immediately. Prefer one complete feature over several incomplete ones. Avoid broad refactors near deadline. Freeze features early enough to test and deploy. Update `PROJECT_PROGRESS.md` at each milestone and after every test, commit, push and deployment. Every checkpoint report must state changed files, test result, commit hash, push status, live URL status and next action.
