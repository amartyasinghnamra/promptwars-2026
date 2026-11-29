# Project Progress — living source of truth

Update this file at session start when stale, after task transitions, test runs, commits, pushes, deployment/rollback and before session end. Do not mark a task DONE without evidence.

## Project identity
- Project: OfferTrust — A Transparent and Verified Recruitment Offer Portal
- Event: PromptWars × Codex Monarch
- Repository URL: https://github.com/amartyasinghnamra/promptwars-2026 (remote: `https://github.com/amartyasinghnamra/promptwars-2026.git`)
- Owner: Amartya Singh Namra
- Default branch: main
- Live URL: TBD
- Deployment: Vercel (Next.js + Python FastAPI runtime) + Neon PostgreSQL (Free tier) + Vercel Private Blob
- Deadline: 2026-11-29 17:00 IST

## Current state
- Phase: IMPLEMENTATION (M1 starting; M0 planning approved)
- Milestone: M1 — Foundation & core auth/offers
- Branch: fix/vercel-runtime-diagnosis (based on origin/main d021a6c)
- Working tree: Security remediation implementation in progress; existing planning and source work preserved; root PDF preserved locally
- Latest implementation commit: `7d012f7` (`fix: proxy API in production frontend builds`)
- Fix branch: `fix/vercel-runtime-diagnosis` based on `origin/main` `d021a6c`
- Vercel runtime root cause: missing production `DATABASE_URL` and environment variables.
- Vercel build: PASSED after Python 3.14 and uv lock alignment.
- No deployment performed; no fix commit/push yet.
- Deployment: CANDIDATE DEPLOYED at https://promptwars-2026-eight.vercel.app; public shell 200, `/api/health` degraded, `/api/transparency` 503 because database/Blob environment variables are unset
- Last updated: 2026-11-29 14:36 IST

## Next actions
1. [x] Human approved planning baseline, Neon PostgreSQL (free tier), local toolchain setup, and M1 start.
2. [ ] Commit `M0` planning docs + `docs/PromptWars_2026_Problem_Statement_OfferTrust.pdf`.
3. [ ] Install & verify Node.js/npm, Python pip/uv, and Vercel CLI.
4. [ ] Implement & test `M1` vertical slice (Next.js + FastAPI + Neon Postgres schema + auth/CSRF/RBAC + org verify + HR issue offer + Public Transparency).

## Milestones
| ID | Milestone | Exit criteria | Status |
|---|---|---|---|
| M0 | Definition/setup | Problem PDF in `docs/`, final stack ADRs, SRS, threat model, test & deploy plans reviewed | DONE |
| M1 | Foundation & core auth/offers | Next.js + FastAPI skeleton, Postgres schema, stateless auth/CSRF, org verify, HR issue offer, Public Transparency | IN_PROGRESS |
| M2 | Private Blob, verification & consent | Private Blob upload/download, deterministic checks + Gemini adapter, consent-gated HR lookup | BACKLOG |
| M3 | Accountability & security hardening | Fraud reports, Admin blacklist/appeals, audit hash chain, UI polish | BACKLOG |
| M4 | Verification & CI | `pytest`, `tsc`, `next build`, security/RBAC/PII tests pass | BACKLOG |
| M5 | Public deployment & submission | Live Vercel URL smoke-tested without login, README & Hack2Skill submitted < 17:00 IST | BACKLOG |

## Task board
Allowed statuses: BACKLOG, READY, IN_PROGRESS, BLOCKED, IN_REVIEW, DONE, DEFERRED.

| ID | Task | Priority | Status | Requirement IDs | Acceptance/evidence | Commit |
|---|---|---|---|---|---|---|
| T-001 | Interpret challenge and judging rubric | MUST | DONE | — | `docs/01-PROBLEM-SCOPE.md` + `docs/PromptWars_2026_Problem_Statement_OfferTrust.pdf` | M0 |
| T-002 | Inspect and connect GitHub repository | MUST | DONE | — | `origin/main` verified at `fe0f037` | `fe0f037` |
| T-003 | Create rapid SRS and stories | MUST | DONE | FR-001..FR-010, SEC-001..SEC-006 | `docs/02-SRS.md`, `docs/03-USER-STORIES.md` | M0 |
| T-004 | Architecture, API, test, deploy & threat model | MUST | DONE | SEC-001..SEC-006, INT-001..003 | `docs/04..08`, `docs/DECISIONS.md` aligned to Next.js/FastAPI/Vercel/Neon/Blob | M0 |
| T-005 | Build vertical slice (`M1`–`M3`) | MUST | IN_PROGRESS | FR-001..FR-010 | Tests & browser journey pass | — |
| T-006 | Configure CI and security checks (`M4`) | SHOULD | BACKLOG | SEC-001..SEC-006 | CI + security suite pass | — |
| T-007 | Deploy and smoke-test public site (`M5`) | MUST | BACKLOG | NFR-001 | Vercel URL works without login | — |
| T-008 | Prepare and submit final entry (`M5`) | MUST | BACKLOG | — | Hack2Skill confirmation saved before 17:00 IST | — |

## Requirements traceability
| Requirement ID | Summary | Priority | Story/task | Verification | Status |
|---|---|---|---|---|---|
| FR-001 | Stateless role-based auth & CSRF | MUST | US-002 / T-005 | TC-002 | OPEN |
| FR-002 | Admin org verify & HR official offer issuance | MUST | US-002 / T-005 | TC-003 | OPEN |
| FR-003 | Candidate upload to Private Blob & verification | MUST | US-003 / T-005 | TC-004, TC-007 | OPEN |
| FR-004 | Deterministic duplicate & CTC-math detection | MUST | US-003 / T-005 | TC-005 | OPEN |
| FR-005 | Offer lifecycle tracking & notifications | MUST | US-004, US-008 / T-005 | TC-005 | OPEN |
| FR-006 | Consent-gated HR competing-offer check | MUST | US-004, US-005 / T-005 | TC-006 | OPEN |
| FR-007 | Public & Admin Transparency Dashboards | MUST | US-001, US-008 / T-005 | TC-001 | OPEN |
| FR-008 | Fraud reports, Admin review, blacklist & appeals | MUST | US-007 / T-005 | TC-008 | OPEN |
| FR-009 | Tamper-evident audit trail | SHOULD | US-007 / T-005 | TC-008 | OPEN |
| FR-010 | Server-authorized Private Blob downloads | MUST | US-006 / T-005 | TC-004 | OPEN |
| NFR-001..003 | Responsive UI, explicit AI-unavailable, stateless | MUST | US-001..008 / T-005 | TC-007, TC-009 | OPEN |
| SEC-001..006 | Secrets, CSRF/sessions, RBAC, uploads, AI PII, SQLi | MUST | US-001..007 / T-005, T-006 | TC-001..TC-009 | OPEN |

## Test log
| Date/time | Commit | Command/check | Result | Evidence/notes |
|---|---|---|---|---|
| 2026-11-29 10:03 IST | `fe0f037` | Toolchain check (`node`, `npm`, `pip`, `uv`, `vercel`, `python3`, `git`) | OBSERVED | Initial handoff showed missing tools; later verification found Node `22.23.5`, npm `10.9.9`, Python `3.14.9`, uv `0.13.10`, and Vercel CLI `68.0.0` available. |
| 2026-11-29 14:20 IST | fix/vercel-runtime-diagnosis | `pytest -q` | 29 passed, 2 warnings | Complete backend suite including fraud/appeal and OAuth coverage. |
| 2026-11-29 14:21 IST | fix/vercel-runtime-diagnosis | frontend lint/typecheck/build + `vercel build --yes` | passed | Frontend and Python 3.14/Vercel build completed locally. |
| 2026-11-29 12:30 IST | development | `vercel build --yes` | Blocked | Vercel CLI reported an invalid token; no deployment or resources created. |
| 2026-11-29 12:31 IST | development | GitHub API + `git ls-remote` | OBSERVED | Repository is public; `.git` is 1.5 MB; remote branches are `main` and `development`. |
| 2026-11-29 06:19 IST | development | `npm run lint && npm run typecheck && npm run build` | passed | Next.js 15 MVP UI compiled and generated `/`. |
| 2026-11-29 05:32 IST | working tree | Local backend/frontend HTTP smoke | passed | Backend `/api/health` returned 200; frontend `/` returned 200. |

## Risks and blockers
| ID | Risk | Likelihood | Impact | Mitigation | Status |
|---|---|---|---|---|---|
| R-001 | Secret committed or exposed | Medium | High | `.gitignore` env files, server-only env vars, inspect diffs | OPEN |
| R-002 | Private Blob URL leaked publicly | Medium | High | `access: "private"` only; server-authorized stream/signed read | OPEN |
| R-003 | Real candidate PII sent to unreviewed AI free tier | Medium | High | PII redaction/block in Gemini adapter; default `AI Unavailable` when unkeyed | OPEN |
| R-004 | Missing local `node`/`npm`/`pip`/`vercel` in `PATH` blocks `M1` build | High | High | Install/enable toolchain with user approval before coding | OPEN |
| R-005 | Neon/Supabase cold start or Vercel 4.5 MB payload cap | Medium | Medium | DB `pool_pre_ping`/retries; <= 4 MB direct or signed Blob upload | OPEN |
| R-006 | Feature creep misses `17:00 IST` deadline | Medium | High | Strict vertical slice order, feature freeze `15:15 IST` | OPEN |

## Git/release log
| Date/time | Branch | Commit | Summary | Tests | Pushed? | Tag |
|---|---|---|---|---|---|---|
| 2026-11-29 | `main` | `fe0f037` | `chore: initialize PromptWars engineering workspace` | — | Yes | — |
| 2026-11-29 | `development` | `8997aa2` | `docs: add security review and development handoff` | 16 backend tests; frontend build | Yes | — |
| 2026-11-29 | `development` | `fb38161` | `docs: update development checkpoint handoff` | Documentation | Yes | — |
| 2026-11-29 | `development` | `42d122f` | `feat: complete MVP candidate and HR workflows` | 18 backend tests; lint/type/build | Yes | — |
| 2026-11-29 | `development` | `284ce9c` | `docs: record MVP milestone checkpoint` | Documentation diff | Yes | — |
| 2026-11-29 | `development` | `7874caf` | `docs: finalize MVP handoff checkpoint` | Documentation diff | Yes | — |
| 2026-11-29 | `development` | `ff484ea` | `chore: ignore TypeScript build cache` | .gitignore only | Yes | — |
| 2026-11-29 | `development` | `f6be1d1` | `fix: tighten MVP authorization and duplicate enforcement` | 22 backend tests; frontend build | Yes | — |
| 2026-11-29 | `development` | `7d012f7` | `fix: proxy API in production frontend builds` | Frontend lint/type/build; production smoke | Yes | — |
| 2026-11-29 | `development` | `e2aaf75` | `fix: isolate HR duplicate offers and add E2E` | 24 backend tests; frontend build | Yes | — |
| 2026-11-29 | `development` | `7fa680c` | `docs: align final hackathon readiness status` | Readiness documentation | Yes | — |

- Known-good commit: `fe0f037`
- Recovery tag: TBD (`v0.1-working-demo` at `M1`/`M2`)
- Remote sync status: `origin/main` at `fe0f037`; planning updates uncommitted pending approval

## Deployment record
- Provider: Vercel + Neon/Supabase Postgres + Vercel Private Blob
- Workflow: TBD
- Public URL: TBD
- Deployment commit: TBD
- Workflow result: NOT RUN
- Public smoke test: NOT RUN
- Rollback instructions: `docs/08-DEPLOYMENT.md`

## Bugs / blockers
| ID | Description | Severity | Reproduction | Status | Next action |
|---|---|---|---|---|---|
| B-001 | `node`, `npm`, `pip`/`uv`, and `vercel` CLI absent from `PATH` | High | `which node npm pip3 uv vercel` (`10:03 IST`) | OPEN | User approval to install/configure local toolchain |
| B-002 | `DATABASE_URL`, `BLOB_READ_WRITE_TOKEN`, and Vercel project not yet provisioned | High | No `.env` or Vercel link | OPEN | User creates/connects free Neon/Supabase & Vercel Hobby Blob |
| B-003 | `GEMINI_API_KEY` unavailable | Low | Env check | ACCEPTED | Build Gemini adapter + explicit `AI Unavailable` state |

## Human decisions needed
- Confirm PostgreSQL host (**Neon** vs. **Supabase** free tier) and Vercel account readiness.
- Approve installing/enabling **Node.js/npm**, Python **`pip`/`uv`**, and **`vercel` CLI** (or confirm existing paths) before `M1` starts.
- Confirm whether `PromptWars_2026_Problem_Statement_OfferTrust.pdf` in root should be removed now that a copy is in `docs/`, and approve committing `M0` docs.
- Confirm `ADR-004` (including synthetic `"Demo Data — Non-Production"` accounts for judge testing).

## Session handoff
- Completed: Updated all `docs/01..08`, `docs/DECISIONS.md`, `PROJECT_PROGRESS.md`, and added `docs/PromptWars_2026_Problem_Statement_OfferTrust.pdf`.
- In progress: Waiting for explicit human approval before coding `M1` or installing dependencies.
- Tests and actual results: No code tests yet (plan phase only).
- Latest branch/commit: `main` @ `fe0f037`
- Remote push status: `origin/main` at `fe0f037` (local planning updates uncommitted).
- Risks/blockers: `B-001` (local Node/pip/Vercel CLI missing), `B-002` (Postgres & Vercel Private Blob credentials needed at deploy/integration time).
- Next exact action: Receive approval -> commit `M0` -> install approved toolchain -> build `M1`.
