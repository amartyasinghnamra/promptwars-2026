# Project Progress — living source of truth

Update this file at session start when stale, after task transitions, test runs, commits, pushes, deployment/rollback and before session end. Do not mark a task DONE without evidence.

## Project identity
- Project: TBD
- Event: PromptWars × Codex Monarch
- Repository URL: TBD
- Owner: TBD
- Default branch: main (verify)
- Live URL: TBD
- Deployment: GitHub Pages if static architecture permits
- Deadline: 2026-11-29 17:00 IST (per event information supplied)

## Current state
- Phase: DISCOVERY
- Milestone: M0 — problem definition and repository setup
- Branch: TBD
- Working tree: NOT INSPECTED
- Latest local commit: TBD
- Latest pushed commit: TBD
- Remote sync: NOT CONFIGURED
- Deployment: NOT CONFIGURED
- Last updated: TBD

## Next actions
1. [ ] Receive and interpret actual challenge statement.
2. [ ] Confirm judging criteria and submission constraints.
3. [ ] Confirm public GitHub repository URL and inspect remote.
4. [ ] Create rapid SRS, architecture and threat model.
5. [ ] Build and deploy the first complete user journey.

## Milestones
| ID | Milestone | Exit criteria | Status |
|---|---|---|---|
| M0 | Definition/setup | Problem, repo, baseline and docs established | BACKLOG |
| M1 | Vertical slice | Main user journey works end-to-end | BACKLOG |
| M2 | Core product | Must-have requirements implemented/tested | BACKLOG |
| M3 | Security/quality | Relevant mitigations and regression checks | BACKLOG |
| M4 | Public deployment | Public URL and core flow smoke-tested | BACKLOG |
| M5 | Submission ready | README, demo and both submission links verified | BACKLOG |

## Task board
Allowed statuses: BACKLOG, READY, IN_PROGRESS, BLOCKED, IN_REVIEW, DONE, DEFERRED.

| ID | Task | Priority | Status | Requirement IDs | Acceptance/evidence | Commit |
|---|---|---|---|---|---|---|
| T-001 | Interpret challenge and judging rubric | MUST | BACKLOG | — | Brief/rubric recorded | — |
| T-002 | Inspect and connect GitHub repository | MUST | BACKLOG | — | Remote and branch verified | — |
| T-003 | Create rapid SRS and stories | MUST | BACKLOG | — | Requirements testable | — |
| T-004 | Architecture and threat model | MUST | BACKLOG | — | Data flow and risks recorded | — |
| T-005 | Build complete core user journey | MUST | BACKLOG | TBD | Acceptance tests pass | — |
| T-006 | Configure CI and checks | SHOULD | BACKLOG | — | Workflow/checks pass | — |
| T-007 | Deploy and smoke-test public site | MUST | BACKLOG | — | URL works without login | — |
| T-008 | Prepare and submit final entry | MUST | BACKLOG | — | Submission confirmation saved | — |

## Requirements traceability
| Requirement ID | Summary | Priority | Story/task | Verification | Status |
|---|---|---|---|---|---|
| TBD | Populate from SRS | — | — | — | OPEN |

## Test log
| Date/time | Commit | Command/check | Result | Evidence/notes |
|---|---|---|---|---|
| TBD | TBD | Baseline pending | NOT RUN | Record actual result |

## Risks and blockers
| ID | Risk | Likelihood | Impact | Mitigation | Status |
|---|---|---|---|---|---|
| R-001 | Secret committed or exposed | Medium | High | Ignore env files, inspect staged diff, rotate if leaked | OPEN |
| R-002 | Private AI key exposed in frontend | Medium | High | Server-side secret only; inspect build output | OPEN |
| R-003 | Feature breaks working demo | Medium | High | Tests, small commits, recovery tag, smoke test | OPEN |
| R-004 | Pages cannot host required backend | TBD | High | Decide static/backend architecture before deployment | OPEN |
| R-005 | Venue connectivity unavailable | TBD | Medium | Local fallback, cache dependencies, hotspot | OPEN |

## Git/release log
| Date/time | Branch | Commit | Summary | Tests | Pushed? | Tag |
|---|---|---|---|---|---|---|
| TBD | TBD | TBD | No project commits recorded | — | No | — |

- Known-good commit: TBD
- Recovery tag: TBD
- Remote sync status: NOT CONFIGURED

## Deployment record
- Provider: TBD
- Workflow: TBD
- Public URL: TBD
- Deployment commit: TBD
- Workflow result: NOT RUN
- Public smoke test: NOT RUN
- Rollback instructions: `docs/08-DEPLOYMENT.md`

## Bugs / blockers
| ID | Description | Severity | Reproduction | Status | Next action |
|---|---|---|---|---|---|
| — | None recorded | — | — | — | — |

## Human decisions needed
- Actual surprise problem statement and rubric.
- Exact repository URL and confirmation of intended remote.
- Backend/API/database requirements.
- Any event restrictions on providers, tools, connectivity or data.

## Session handoff
- Completed:
- In progress:
- Tests and actual results:
- Latest branch/commit:
- Remote push status:
- Deployment URL and smoke-test:
- Risks/blockers:
- Next exact action:
