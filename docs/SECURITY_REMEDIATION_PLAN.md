# OfferTrust Security Remediation Plan

**Status:** Inspection complete; implementation pending
**Inspection date:** 2026-11-29
**Scope:** Backend, frontend configuration/source inventory, API surface, database, Blob storage, configuration, documentation, dependencies, Git state, and secret exposure

## Executive summary

OfferTrust currently has planning documents and a partial Python module scaffold, but it is not application-complete or deployment-ready. The backend has no FastAPI entry point or route modules, so authentication, uploads, authorization, and public endpoints are not callable. The frontend contains configuration and a lockfile but no application source tree.

The partial code contains several security issues that must be fixed before adding features. These findings are based on source review and baseline commands; they are not represented as fixed until code and tests demonstrate the fix.

## Repository baseline

- Current branch: `main`
- Working tree: local commit `80f13a5` is ahead of `origin/main` by one commit; `.env.example`, `.gitignore`, PDF, backend, frontend, and `vercel.json` contain uncommitted/local work.
- Existing known-good commit: `fe0f037`; latest local commit: `80f13a5`
- Remote: `origin` = `https://github.com/amartyasinghnamra/promptwars-2026.git`
- Runtime: Node `22.23.5`, npm `10.9.9`, Python `3.14.9`, pip `26.2.2`, uv `0.13.10`, Vercel CLI `68.0.0`
- Python dependencies were not installed in the system interpreter; `fastapi`, `uvicorn`, `psycopg`, `httpx`, `multipart`, and `vercel-blob` imports failed.
- Frontend package versions resolved by the lockfile: Next.js `15.5.29`, React/React DOM `19.3.1`, TypeScript `5.9.3`.

## Findings

| ID | Severity | Finding / affected files and functions | Exploitation scenario or failure mode | Proposed fix | Required tests | Verification status |
|---|---|---|---|---|---|---|
| SEC-001 | Critical | No FastAPI entry point or routes; `vercel.json` points to nonexistent `backend/main:app`; `backend/app/__init__.py` is only a docstring. | The application cannot start or serve `/api` endpoints, leaving the advertised vertical slice nonfunctional and deployment unverified. | Add a concrete `backend/main.py` application, route modules/endpoints, startup schema initialization, middleware, error handling, and correct Vercel routing. | Import/startup tests, route resolution tests, health endpoint tests, 404/error tests. | Open / Not fixed |
| SEC-002 | Critical | `backend/app/config.py:get_settings` defaults `DEMO_MODE` to `true`; fixed fallback signing secret is allowed outside Vercel, including local/unspecified environments. | Demo behavior or a known signing key could accidentally become active or make HMAC-like proofs reproducible. | Fail closed: explicit opt-in demo mode only, production environment rejection, strong random secret validation, reject known development defaults, validate all required environment variables. | Production config tests, local/test config tests, demo-mode tests, signing-secret tests. | Open / Not fixed |
| SEC-003 | Critical | `backend/app/security.py:verify_password` accepts any positive `iters` and malformed hash lengths/parameters; no minimum/maximum, scheme-length, salt-length, or digest-length validation. | Attacker-controlled hash parameters could force excessive PBKDF2 work or malformed encodings could trigger surprises. | Validate `pbkdf2_sha256`, iteration bounds (for example 200k-2m), exact salt/digest lengths, and use `hmac.compare_digest`. | Malformed hash, zero/negative/huge iteration, wrong salt/digest length, valid/invalid password tests. | Open / Not fixed |
| SEC-004 | High | `backend/app/security.py:resolve_session` checks expiration and sessions by database row, but account blacklist/disable, credential-change session revocation, and cookie revocation fields/lifecycle are incomplete. | A stale session may remain usable after password/credential changes or account disablement; invalidation semantics are incomplete. | Add account disabled/credential-version fields or equivalent revocation; invalidate all sessions on credential change/disable/logout; set secure cookie flags and explicit path/expiry; re-check account state. | Logout, expiry, revocation, credential-change, disabled-account, fixation, cookie-flag tests. | Open / Not fixed |
| SEC-005 | High | `backend/app/security.py:check_rate_limit` uses a read-then-insert/read-then-update sequence with no transaction/row-lock/upsert; bucket keys may expose PII if email/IP inputs are used. | Concurrent login attempts can bypass limits; raw email/IP PII can become persistent rate-limit key material. | Use an atomic PostgreSQL upsert/transaction or bounded count per hashed non-PII key; add cleanup and expiry; avoid raw PII. | Concurrent repeated login test, 429 transition test, cleanup test, PII-key test. | Open / Partial |
| SEC-006 | High | CSRF and origin/CORS behavior is incomplete: no middleware, no trusted-origin configuration, no CORS policy, and no origin/referer enforcement. `require_csrf` only validates a header when a session row is resolved. | Cross-origin state-changing requests may be accepted if cookies or a transport assumption are permissive. | Implement same-origin/trusted-origin validation, credentialed CORS allowlist, `SameSite` cookie policy, CSRF on every mutation, and consistent 401/403 responses. | Missing CSRF, invalid origin, CORS, unauthenticated mutation, concurrent login tests. | Open / Not fixed |
| SEC-007 | Critical | No API endpoint authorization dependencies or ownership/role enforcement exist; partial session row includes role/org but endpoints are absent. | Candidate/HR/Admin cross-user and cross-organization operations cannot be secured until all routes enforce server-authorized dependencies. | Add deny-by-default dependencies for authenticated session, role, verified HR org, candidate ownership, issuing org, and Admin operations. | Unauthenticated, wrong-role, cross-user, cross-org, disabled-account, revoked-session tests. | Open / Not fixed |
| SEC-008 | Critical | `backend/app/db.py` is a partial SQL adapter; no migrations, constraints/indexes, transactions for business operations, duplicate prevention beyond application queries, or audit append serialization. | Concurrent duplicate offer issuance, lost updates, audit chain races, and invalid/bypassable state transitions may occur. | Add migrations/unique constraints/indexes, explicit transaction boundaries, atomic insert/upsert, audit-row locking/serialization, and rollback/error handling. | Concurrent offer, concurrent audit, duplicate, rollback, integrity, constraint tests. | Open / Partial |
| SEC-009 | High | `append_audit_log` reads `ORDER BY id DESC LIMIT 1` and inserts outside a reliable lock/transaction. Hash verification is only chain-local and does not protect against privileged DB rewriting. | Concurrent appends can reuse the same previous hash or create a forked/invalid chain. | Serialize append inside a transaction using database locking/isolated write serialization or an equivalent database mechanism; document verification limits. | Concurrent audit writes, verification success/failure, record rewrite tests. | Open / Not fixed |
| SEC-010 | High | `backend/app/blob_store.py` chooses private storage in tests but `is_blob_configured` incorrectly treats `is_vercel` as configured even if no token exists, and the SDK/auth/API may not match the installed SDK. | Calls may fail, silently confuse configuration state, or be assumed private without verified credentials; direct Blob URL/path handling can leak data. | Fail closed unless a token exists, verify the actual SDK API/package version and credentials, generate opaque keys, and stream private content through authorized endpoints. | Missing credentials, memory/SDK mock, private access, wrong-owner, wrong-org, deleted/missing document tests. | Open / Partial |
| SEC-011 | High | `backend/app/verifier.py` checks extension, declared MIME, magic bytes, and size inconsistently; only MIME derived from extension is validated, and no full PDF/image structure validation or text extraction/metadata handling is implemented. | Malformed/trailing-content or disguised documents may pass; embedded scripts or metadata could create downstream risk. | Validate all dimensions, canonical MIME/signatures, PDF structure, image structure/decompression limits, sanitize/strip metadata where practical, reject unsupported/malformed content, and keep extracted text untrusted. | Oversize, empty, wrong signature/MIME, malformed PDF/image, traversal filename, duplicate/concurrent upload tests. | Open / Partial |
| SEC-012 | High | `validate_upload` allows filenames and derives storage behavior separately from opaque keys; no filename sanitization or UUID pathname implementation is visible; `.txt` support may expose content. | Predictable paths, traversal, public/storage leakage, or unsafe text interpretation. | Use server-generated opaque IDs; never trust filenames or preserve them as paths; restrict/validate content types and attachment headers. | Traversal, Unicode name, MIME mismatch, filename spoofing, private download tests. | Open / Not fixed |
| SEC-013 | High | `backend/app/security.py:sign_offer` HMAC currently binds candidate email and compensation and does not independently prove organization identity or candidate upload comparison. `verify_offer_signature` can fail with missing keys. | HMAC validity may be misrepresented as employer-issued authenticity or external verification. | Define HMAC scope explicitly, bind offer ID/org/candidate/role/compensation/document hash, add organization/HR verification checks and explicit lifecycle/revoke/supersede fields. | Correct signature, tampered fields, unverified HR, cross-org, candidate mismatch, revocation/supersession tests. | Open / Partial |
| SEC-014 | High | `backend/app/ai_adapter.py` puts the Gemini API key in query parameters, catches broad exceptions, truncates without provenance, relies on regex PII redaction, and sends a 4000-character document excerpt plus metadata. | Credential exposure in provider/server logs/proxies, PII leakage, prompt-injection, or malformed/abused model output. | Prefer supported header-based auth if available, send only approved redacted metadata/snippets, disable external AI if privacy cannot be established, validate strict JSON, bound retries/timeout, and never allow AI decisions. | Missing key, mock success/failure/timeout, malformed JSON, prompt injection, PII forwarding, output constraint tests. | Open / Partial |
| SEC-015 | High | `.env.example` contains a placeholder DB URL and placeholder/empty secret values; `DEMO_MODE=true` is unsafe as an example default. `BLOB_READ_WRITE_TOKEN`, secrets, and key names need deployment validation. | A local or production environment may copy demo behavior or placeholder credentials; private values could be accidentally prefixed/publicly exposed. | Set demo mode to explicit opt-in/false default, add startup validation, document required variables, add secret/bundle grep tests, and update `.gitignore` for backups, DBs, uploads, cert/key/PFX/JKS files, `.vercel`, logs, temp files and local-only config. | Config startup, bundle grep, secret scan, demo production tests. | Open / Partial |
| SEC-016 | High | `.gitignore` lacks local DB/SQLite/backup variants, private upload directories, test PII fixtures, `.vercel/`, cert variants, runtime/temp dirs and local-only config variants; `.env.example.backup` may exist but is ignored via `.env.*` pattern. | Sensitive local artifacts or backups may enter Git history. | Expand exclusions while preserving `.env.example`, source, docs, and official PDF. Add staged/working-tree/history secret scan checks. | Secret scanner, status/diff review, ignore behavior tests. | Open / Partial |
| SEC-017 | High | Frontend is not implemented: no app/pages/source tree. Package script `lint: next lint` is incompatible or obsolete for the installed Next major unless Next 15 still exposes it; no production UI/API integration exists. | Judges cannot access a public dashboard or role workflows; a build may fail or expose misleading controls. | Implement the smallest coherent Next.js app routes/views; fix scripts to supported lint/typecheck/build commands; use text-only safe rendering and server-authorized API calls. | Build, typecheck, lint, public route, unauthorized UI state, XSS/sensitive fields tests. | Open / Not fixed |
| SEC-018 | High | No backend automated tests, frontend tests, or test configuration exist in the inspected source inventory. | Authentication, RBAC, uploads, race conditions, PII and public aggregation regressions are unverified. | Create pytest fixtures for synthetic SQLite test mode and mocked Blob/Gemini providers; add API and frontend build tests. | Complete test matrix in this plan and `docs/07-TEST-STRATEGY.md`. | Open / Not fixed |
| SEC-019 | Medium | Existing architecture/docs claim Neon/Supabase and hash-chain/tamper evidence but implementation, migrations, provider setup, and external guarantees are not verified. | Documentation can overstate production readiness or audit immutability. | Correct docs to distinguish application HMAC, employer verification, document match, human review, and hash-chain limitations. | Documentation review, audit-chain tests, public aggregation tests. | Open / Partial |
| SEC-020 | Medium | Public compensation dashboard behavior is not implemented; no minimum aggregation group threshold, median implementation, or API PII exclusion proof exists. | Candidate-level or small-group compensation data could enable re-identification. | Implement server-side aggregate queries with minimum group count and bounded filters; exclude candidate fields/Blob URLs; test response shape. | Public dashboard, small cohort, anonymization, PII exclusion tests. | Open / Not fixed |

## Secret and sensitive-data inspection

- Working-tree secret pattern scan found a placeholder database credential string in `.env.example` and `.env.example.backup`; no real credential value was found in the initial pattern output.
- The `.venv` tree was found locally and is ignored, but it contains dependency source text matching private-key marker text. It must not be committed.
- The initial package, module, and runtime baseline found missing Python packages in the system environment. A project virtual environment may be usable later, but no deployment or secret state was inferred from it.
- No real API key, GitHub token, private key block, or live database credential was identified in the initial tracked/untracked textual scan. This is not a guarantee; full scanner/history scans remain required.

## Implementation phases

1. **Foundation and configuration (highest priority)**: FastAPI entry point; startup config validation; production/demo rules; security middleware; SQL parameterization conventions; test fixtures.
2. **Authentication and identity**: password KDF hardening, secure sessions, logout/revocation, disabled accounts, CSRF/origin/CORS, atomic rate limiting.
3. **Database and audit**: migrations/constraints, transactions, concurrency-safe duplicate rules, serialized audit append and integrity verification.
4. **Document security**: private Blob configuration verification, opaque paths, MIME/signature/size validation, authorized streaming/download.
5. **Offer, consent, and reporting workflows**: organization verification, HR issuance, candidate comparison, consent, fraud, appeals, and admin decisions.
6. **Gemini and public experience**: truthful unavailable state, strict PII policy, constrained output, Next.js public and protected views.
7. **Build, test, secret scan, documentation, and final diff**: actual evidence only, no deployment or publication without explicit approval.

## Required test matrix

- Password hashing: valid/invalid, malformed parameters, work factor bounds
- Login/register/logout: cookies, sessions, fixation, revocation, expiry, disabled accounts
- CSRF/origin/CORS: missing/invalid CSRF, untrusted Origin, credentialed CORS
- RBAC/IDOR: unauthenticated, wrong role, cross-user, cross-org, consent denial
- Rate limits: repeated login/concurrent requests, cleanup, PII-free keys
- Upload: size, empty, extension/MIME/signature mismatch, malformed structure, duplicate/concurrency
- Private storage: missing credentials, private retrieval, owner/org/admin authorization
- Offer integrity: HMAC tamper/correctness, unverified org/HR, revocation/supersession
- Audit: concurrent append, chain verify, rewrite detection limitation
- AI: missing key, timeout, malformed output, PII/prompt injection
- Public dashboard: group threshold, aggregation, PII/Blob/ID exclusion
- Frontend: typecheck, lint, production build, public route, loading/error/unauthorized states
- Production config: known-secret rejection, missing DB/storage/signing variables, demo mode

## Final acceptance gates

Implementation is not complete until source review, focused and full tests, frontend builds, secret scan, final diff review, and documentation updates are complete. No security or deployment status is to be claimed without observed command evidence.

## 2026-11-29 implementation verification

- `SEC-001`: Partial; FastAPI `backend/main.py` and core routes now exist, but production routing/database/storage remain unverified.
- `SEC-002`: Partial; demo defaults and signing-secret validation are hardened, with live production startup validation still required.
- `SEC-003`: Pass in tested scope; malformed parameters and iteration bounds are rejected in synthetic unit coverage.
- `SEC-004`: Partial; hashed DB sessions and logout exist; password-change/disable workflows require additional API fields and tests.
- `SEC-005`: Partial; atomic/committed SQLite windowing implementation passes 9-test suite; concurrent PostgreSQL behavior remains live-untested.
- `SEC-006`: Partial; CSRF/trusted-origin middleware exists; live origin/CORS browser tests remain required.
- `SEC-007`: Partial; core role/ownership checks exist; negative matrix tests remain broader than the 7-test slice.
- `SEC-008`: Partial; synthetic schema exists; migrations, constraints/indexes, and PostgreSQL transactions need verification.
- `SEC-009`: Partial; audit append locking and test-chain verification exist; live concurrent PostgreSQL verification is pending.
- `SEC-010`: Partial; private test storage exists and live SDK configuration fails closed; live Private Blob credentials and SDK transfer are unverified.
- `SEC-011`: Partial; basic size/MIME/signature checks exist; full structure/malware validation remains absent.
- `SEC-012`: Partial; opaque uploaded paths exist for uploads; filename trust is avoided.
- `SEC-013`: Partial; HMAC binding exists; external employer identity is not implemented.
- `SEC-014`: Partial; external AI is disabled by default and raw text withheld; live provider response validation needs integration approval/tests.
- `SEC-015`: Partial; environment template and startup logic improved; live production startup validation remains pending.
- `SEC-016`: Pass for documented exclusions; `.env*`, keys, databases, backups, `.vercel`, uploads, fixtures, logs, and caches are covered.
- `SEC-017`: Partial; frontend app, public route, and role shell build; browser E2E remains pending.
- `SEC-018`: Partial; 7 backend tests and frontend build/typecheck pass; broader matrix remains.
- `SEC-019`: Partial; documentation now limits audit and HMAC guarantees.
- `SEC-020`: Partial; public aggregation applies a 5-record threshold and excludes candidate fields; live aggregate data tests remain pending.
