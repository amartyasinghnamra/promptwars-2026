# Test Strategy — OfferTrust

## Critical user journey
1. Public Transparency Dashboard loads aggregated verified offers from PostgreSQL without login and with zero PII.
2. Verified HR issues official offer (`offer_code`, `HMAC-SHA256`, `SHA-256`).
3. Candidate registers/logs in, uploads offer letter (<= 4 MB direct / Private Blob), receives deterministic integrity & duplicate/CTC-math flags plus explicit AI status (`unavailable` when unkeyed), updates offer status, and sets HR consent.
4. Verified HR checks candidate competing offer and sees strictly consent-authorized data.
5. User files fraud report -> Admin reviews evidence, issues documented blacklist decision -> blacklisted user appeals -> Admin records outcome.

## Test levels
- **Backend Unit & API (`pytest` + FastAPI `TestClient` with mocked/test Postgres & Blob adapter):**
  - Auth, PBKDF2/Argon2 hashing, DB-backed sessions & `X-CSRF-Token` validation, DB-backed rate limits.
  - Role & consent matrix (`none`, `existence_only`, `full_comp_verified_hr`, `allowlist`), unverified HR `403`, Private Blob authorization check.
  - Upload validation (magic bytes, disallowed `.html`/`.exe`, oversized file rejection, UUID Blob pathname generation).
  - Deterministic verifier (HMAC match, SHA-256 duplicate match, `fixed + variable != ctc`).
  - Gemini adapter: missing key -> `ai_status: "unavailable"`; PII redaction guard; malformed JSON/timeout handling; strict separation from deterministic checks.
  - Fraud -> Admin blacklist -> Appeal -> Audit hash-chain integrity.
- **Frontend (`Next.js` TypeScript type-check + ESLint + production `next build`):**
  - Verify zero secret env vars leaked into client bundle (`NEXT_PUBLIC_*` audit).
  - Responsive layout & keyboard navigation audit across Public, Candidate, HR, and Admin views.
- **Production Smoke Test (Vercel live URL):**
  - Fresh incognito browser without login: Public Transparency Dashboard, demo role logins, offer verification, consent toggle, Private Blob download authorization (`401`/`403` when unauthorized), and `AI Unavailable` notice.

## Test cases
| ID | Requirement | Scenario | Expected result | Command / evidence |
|---|---|---|---|---|
| TC-001 | FR-007, SEC-006 | Public `GET /api/py/transparency` | `200`, aggregated company/role stats, zero emails/names/Blob URLs | Planned `pytest` |
| TC-002 | FR-001, SEC-002 | Register, login, missing CSRF, login brute force | Sets `HttpOnly` cookie; missing CSRF -> `403`; excess tries -> `429` | Planned `pytest` |
| TC-003 | FR-002, SEC-003 | Unverified HR vs. Admin-verified HR issuing offer | Unverified HR -> `403`; verified HR -> `201` w/ `offer_code` + `HMAC` | Planned `pytest` |
| TC-004 | FR-003, FR-010, SEC-004 | Private Blob upload/download authorization & bad files | `.html`/oversized rejected; unauthorized download -> `403` | Planned `pytest` |
| TC-005 | FR-004 | Duplicate active offer & `fixed + variable != ctc` | Deterministic flags recorded (labeled deterministic, not AI) | Planned `pytest` |
| TC-006 | FR-006, SEC-003 | HR competing-offer check across consent modes | Server enforces `none` / `existence_only` / `full_comp` / `allowlist` | Planned `pytest` |
| TC-007 | NFR-002, SEC-005 | Missing `GEMINI_API_KEY`, PII guard, prompt injection | Returns `ai_status: "unavailable"`; zero real PII forwarded; no XSS | Planned `pytest` |
| TC-008 | FR-008, FR-009 | Fraud report -> Admin blacklist -> Appeal -> Overturn | No auto-blacklist; audit hash chain verifies intact | Planned `pytest` |
| TC-009 | NFR-001, SEC-001 | `tsc --noEmit`, `next build`, bundle secret scan | Clean build; zero server secrets in `.next/static` or repo | Planned CI / local |

## Regression strategy

Run backend `pytest` plus frontend `tsc --noEmit` and `next build` after every coherent slice and before every commit or Vercel deploy.

## Observed baseline

- `2026-11-29`: 9 synthetic backend tests passed with SQLite and memory-Blob test modes.
- `2026-11-29`: frontend `npm run typecheck` passed.
- `2026-11-29`: frontend `npm run build` passed; Next.js generated the public `/` route successfully.
- Remaining: live PostgreSQL, live Blob SDK, browser E2E, dependency audit, concurrent rate-limit/audit tests, and production deployment smoke tests.
