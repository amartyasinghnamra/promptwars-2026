# OfferTrust Security Review

**Review date:** 2026-11-29
**Scope:** Synthetic local implementation, backend, frontend, configuration, test suite, secret patterns, and deployment/source configuration

## Executive assessment

OfferTrust has a callable FastAPI core and a public Next.js interface, but it is not production-secure or deployment-verified. Independent adversarial review observed 16 backend tests passing and frontend lint/typecheck/build passing. Live PostgreSQL, live Vercel Private Blob credentials, external Gemini credentials, browser E2E, and a public deployment remain unavailable or unverified.

## Area status

| Area | Status | Evidence |
|---|---|---|
| Authentication | Partial | PBKDF2 validation and sessions/cookie/logout exist; synthetic expiry, revocation, and disabled-account tests pass, but live password-change and production revocation coverage remain incomplete. |
| Authorization | Partial | Implemented server-side role checks for candidate, HR, admin, and document routes; fraud/appeal and consent matrices need broader negative tests. |
| CSRF and rate limiting | Partial | CSRF header and trusted-Origin middleware exist; login/rate-limit SQL and concurrent tests need live verification. |
| Database integrity | Partial | Parameterized adapter and synthetic SQLite schema exist; production migrations, indexes, constraints, and concurrency tests are not verified. |
| Private document storage | Partial | Private test adapter and opaque pathname construction exist; live Vercel SDK/auth/download behavior is not verified. |
| Upload validation | Partial | Size, extension, MIME, and basic signatures exist; complete PDF/image structure and malware scanning are absent. |
| Offer signing | Partial | HMAC signing and public verification fields exist; external employer identity and real issuance verification are not implemented. |
| Gemini/PII | Partial | Missing-key state is explicit, no raw document text is sent, and API-key header is used; external provider behavior and enterprise privacy approval remain unverified. |
| Secrets | Pass for current scan scope | No real credentials or private-key blocks were found in reachable history or staged changes by textual patterns; placeholders remain and a dedicated scanner is unavailable. |
| Frontend security | Partial | Text-only React rendering, same-origin API calls, no secret env, and public/role states exist; browser E2E and CSP remain incomplete. |
| Build/deployment | Partial | Frontend typecheck/build and local HTTP smoke passed; no production credentials/deployment/public URL exists. |

## What was implemented

- FastAPI entry point and public, auth, candidate, HR, admin, document, fraud, appeal routes.
- Password hash format and iteration bounds.
- Database-backed hashed sessions, logout, CSRF, trusted origin, secure cookie settings in Vercel mode.
- Atomic-style PostgreSQL rate-limit upsert plus synthetic SQLite test behavior.
- Private test Blob implementation and server-authorized document download.
- Opaque document pathnames and basic file validation.
- Public aggregate dashboard with a minimum cohort threshold.
- Next.js public dashboard and role workspace shell.
- 16 synthetic backend tests, including cross-candidate, cross-organization, private-document, admin, CSRF/origin, cookie, concurrency, and tampering coverage.
- Frontend lint, typecheck, and production build.

## What remains incomplete

- Real production database migrations and constraints.
- Live Neon/PostgreSQL and Vercel Private Blob integration.
- Full upload parser/structure validation and malware scanning.
- Production CORS, CSP, and browser E2E verification.
- External HR/company identity verification and appeal/moderation operation UI coverage.
- Concurrent rate-limit/audit tests on PostgreSQL.
- Deployment and public URL verification.

## Test evidence

- `pytest backend/tests/test_security.py`: 16 passed, 2 FastAPI lifecycle deprecation warnings.
- `npm run typecheck`: passed.
- `npm run build`: passed, generated `/` as a static route.
- Local backend health: `db_ok=true`, `blob_configured=true`, `ai_status=unavailable`.
- Local frontend: HTTP `200` and browser snapshot loaded the public transparency view.

## Latest runtime diagnosis

A public transparency demo dataset exists only in the frontend and is never written to or returned by production API records. Real aggregate API records override demo rows. The complete suite includes synthetic fraud/report/appeal/audit, OAuth Candidate/HR, and private-document authorization coverage.

## Latest runtime diagnosis

The live Vercel runtime failed startup because no environment variables were configured and `DATABASE_URL` was missing in production. `/api/health` now returns degraded 200 when configuration/database is unavailable, and `/api/transparency` returns 503 rather than crashing startup. Vercel build passed after aligning backend Python 3.14 and adding a lockfile. Live database and private Blob functionality remain unverified.

## Latest readiness verification

Latest implementation: `7d012f7`. Production Next.js builds now proxy `/api/*` through `BACKEND_URL`; local smoke returned 200 for `/` and `/api/transparency`.


The implementation now adds explicit production/test-mode guards, PostgreSQL migration/unique-index setup, fixed-dimension public aggregation with a 5-record threshold, Blob credential fail-close checks, and false candidate-document-match prevention. A synthetic five-offer cohort test and provisioned-admin review test are included.

## Independent adversarial findings

### High

1. **Test storage can remain enabled outside Vercel.** `ALLOW_SQLITE_TEST=1` and `ALLOW_MEMORY_BLOB_TEST=1` are blocked only when `VERCEL=1`; no general `ENVIRONMENT=production` guard exists. A non-Vercel production process or misconfiguration could activate test persistence/storage.
2. **No migrations for existing PostgreSQL databases.** `ensure_schema()` uses `CREATE TABLE IF NOT EXISTS`, but does not add `is_disabled` or `credential_version` to an existing `users` table. A pre-existing database can fail session resolution after deployment.
3. **Public compensation aggregation is sliceable.** The public endpoint accepts company/role filters and fixed 5-record threshold. Repeated queries can isolate a small intersection and expose min/max CTC, even though candidate identities are omitted.
4. **Live Private Blob credential failure is not fail-closed in Vercel.** `put_private_document` and `get_private_document` call the SDK when `is_vercel=true` even if `BLOB_READ_WRITE_TOKEN` is absent. The SDK/environment behavior should be verified and storage must explicitly fail if credentials are missing.
5. **Candidate document match status is misleading.** Public offer verification labels `candidate_document_match=true` whenever an HR-issued record has a `doc_sha256`, but it does not prove that a candidate-uploaded file matched that official record.

### Medium

1. **Upload MIME validation is incomplete.** Declared `content_type` is not checked against the canonical MIME and no complete PDF/image structure validation or malware scan is implemented.
2. **Logout cookie deletion should repeat cookie security attributes.** The session cookie is created with `HttpOnly`, `SameSite=Lax`, path `/`, and production `Secure`; deletion currently clears only name/path and may leave browser behavior inconsistent across secure deployments.
3. **Audit detail is only chain integrity.** Concurrent append tests pass and the PostgreSQL advisory lock is in the transaction, but a privileged database actor can rewrite rows and recompute hashes. External append-only protection is absent.
4. **Admin account provisioning is incomplete.** Public registration rejects admin creation, but no out-of-band provisioning or bootstrap workflow was tested.
5. **Production origin configuration is not startup-fail closed.** A deployment that omits `TRUSTED_ORIGINS` defaults to localhost origins, so same-origin browser origin validation would reject the real deployed origin until explicit configuration is supplied.

## Independent negative-test evidence

- Candidate A could not update or retrieve Candidate B's offer/document: `403` in synthetic tests.
- Missing document authentication returned `401`; invalid document IDs returned the documented not-found behavior.
- A verified HR B could not receive offers belonging to verified HR A: `200` for B's own list and no Org A row was returned.
- Candidate users were denied admin organization operations: `403`.
- Missing CSRF token, missing Origin, and untrusted Origin requests were denied: `403`.
- Cookies were observed with `HttpOnly`, `SameSite=Lax`, `Max-Age=43200` or equivalent expiry behavior in synthetic responses.
- Public response models were checked for password hashes, CSRF tokens, private Blob paths, and private compensation fields; no exposure was observed in the tested routes.
- Concurrent synthetic audit appends produced 8 rows and the chain verifier accepted all 8.
- Tampering one audit entry or predecessor would fail `verify_audit_chain` by the recomputed canonical hash and predecessor check.

## Secret scan limitations

No dedicated gitleaks scanner was available. Text-pattern checks found only placeholder database text in `.env.example` and a local backup. Reachable Git history and staged changes had no matching real credential/private-key pattern in the implemented scan scope.

## Remaining risks

- SQLite test-only behavior must never be used as production persistence.
- The hash chain is not tamper-proof against a privileged database administrator.
- AI remains advisory and should not be enabled until a privacy-approved provider configuration is confirmed.
- Vercel Private Blob SDK and credentials are not live-verified.
- Public offer metadata may still require final threat/privacy review after live schema and moderation flows are complete.

## Manual actions required

1. Provision Neon/Supabase PostgreSQL and configure `DATABASE_URL` securely.
2. Enable a Vercel Private Blob private store and configure `BLOB_READ_WRITE_TOKEN`.
3. Generate a random production `APP_SIGNING_SECRET` of at least 32 characters.
4. Explicitly decide whether Gemini external analysis is approved; leave disabled unless privacy review is complete.
5. Provision and review an initial admin account out-of-band.
6. Authorize and run a Vercel deployment only after live integration tests pass.
