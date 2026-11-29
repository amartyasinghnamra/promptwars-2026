# Software Requirements Specification — OfferTrust

## 1. Purpose and scope
Define verifiable MVP requirements for **OfferTrust**, built on **Next.js + TypeScript + Tailwind CSS**, **Python + FastAPI** (stateless Vercel Python runtime), **Managed PostgreSQL**, **Vercel Private Blob**, and a **server-side Gemini AI adapter**.

## 2. Users and operating environment
- **Roles:** `candidate`, `hr`, `admin` (placement coordinator/platform admin), plus unauthenticated public visitor (Transparency Dashboard + code verifier metadata only).
- **Runtime constraints:** Serverless stateless FastAPI handlers; all persistent state stored in PostgreSQL; all sensitive files stored in Vercel Private Blob (zero local disk state or in-memory session reliance).

## 3. Functional requirements
| ID | Requirement | Priority | Acceptance criteria | Verification |
|---|---|---|---|---|
| FR-001 | Role-based registration, login, and stateless session auth (`candidate`, `hr`, `admin`) | MUST | Candidate/HR register (HR org starts `pending`); login issues signed/DB-backed `HttpOnly` session cookie + CSRF token; unauthorized requests return `401`/`403`. | FastAPI `TestClient` + pytest |
| FR-002 | Admin organization verification and verified HR official offer issuance | MUST | Admin approves/rejects HR orgs (`403` for non-admin). Verified HR issues offer with unique `offer_code`, `SHA-256` digest, `HMAC-SHA256` proof, and `Verified` status. Unverified HR gets `403`. | FastAPI integration test |
| FR-003 | Candidate offer upload to Vercel Private Blob and verification pipeline | MUST | Candidate uploads `.pdf`/`.png`/`.jpg`/`.txt` (<= 5 MB); backend validates type/size, stores in Private Blob via server-authorized or short-lived signed upload, runs deterministic integrity checks, invokes Gemini adapter if configured, and records `Pending Verification` or `Verified` (if cryptographically matched). | Upload & mock-Blob test |
| FR-004 | Deterministic duplicate-offer and compensation-consistency detection | MUST | Detects duplicate active offers (same candidate + company + role or matching document `SHA-256`) and flags `fixed + variable != ctc` or official-record discrepancy as deterministic signals (clearly labeled as deterministic, not AI). | Unit tests |
| FR-005 | Candidate offer status tracking and in-app notifications | MUST | Candidate updates own offer status (`Offered`, `Accepted`, `Declined`, `Withdrawn`, `Joined`); HR/Admin update verification status (`Verified`, `Pending Verification`, `Rejected`, `Expired`); transitions create notifications and audit logs. | API state-transition test |
| FR-006 | Consent-based sharing of verified compensation | MUST | Candidate sets consent (`none`, `existence_only`, `full_comp_verified_hr`, `allowlist`). Server-side `/api/hr/candidate-check` enforces policy: returns `403`/denied when `none`, count/boolean only when `existence_only`, and verified CTC/fixed/variable only when authorized. | RBAC + consent matrix test |
| FR-007 | Public & role-specific Transparency Dashboards | MUST | Public dashboard aggregates verified offers by company and role (count, min/median/max CTC) with zero candidate PII or private document links. Candidate compares own verified offers; Admin sees operational metrics. | API schema PII-exclusion test |
| FR-008 | Evidence-backed fraud reporting, Admin investigation, blacklisting, and appeals | MUST | Authenticated users submit fraud reports (`under_review`); **no automated blacklisting**. Admin inspects evidence and records decision (`dismissed` or `blacklisted` with mandatory reason); blacklisted user can file an appeal and Admin records outcome (`upheld`/`overturned`). | End-to-end moderation test |
| FR-009 | Tamper-evident digital audit trail | SHOULD | Key mutations append an `audit_logs` row in PostgreSQL with `prev_hash` and `SHA-256` `entry_hash`. | Hash-chain unit test |
| FR-010 | Server-authorized private document downloads | MUST | No public Blob URL is ever returned to UI or unauthenticated users; downloads stream or issue short-lived server-authorized access only after verifying caller is owner, verified HR of that org, or Admin. | Negative auth download test |

## 4. Non-functional requirements
| ID | Requirement | Priority | Acceptance criteria | Verification |
|---|---|---|---|---|
| NFR-001 | Responsive, accessible Next.js + Tailwind UI | MUST | Clear landing page, responsive mobile/desktop layouts, keyboard focus, semantic HTML, loading/empty/error states across all portals. | Build + browser check |
| NFR-002 | Honest Gemini AI adapter & explicit AI-unavailable state | MUST | When `GEMINI_API_KEY` is missing/disabled or fails (timeout <= 15s), UI and API report `"AI Analysis Unavailable (Deterministic Checks Only)"` and **never** present deterministic checks as generative AI. | Adapter unit tests (mocked Gemini + missing key) |
| NFR-003 | Stateless serverless compatibility | MUST | Zero dependency on local filesystem or in-process global dictionaries for sessions, rate limits, or uploads; all state lives in PostgreSQL + Vercel Private Blob. | Multi-worker / cold-start test |

## 5. Security requirements
| ID | Requirement | Priority | Acceptance criteria | Verification |
|---|---|---|---|---|
| SEC-001 | Zero client-side secrets or committed credentials | MUST | `GEMINI_API_KEY`, `DATABASE_URL`, `BLOB_READ_WRITE_TOKEN`, and `APP_SIGNING_SECRET` are server-only env vars; `NEXT_PUBLIC_*` never holds secrets; `.env*` gitignored. | Repo/bundle grep check |
| SEC-002 | Secure stateless/DB-backed sessions, PBKDF2/Argon2 hashing, and CSRF protection | MUST | Passwords hashed with strong KDF + salt; `HttpOnly`, `Secure` (prod), `SameSite=Lax` cookies; state-changing endpoints validate `X-CSRF-Token`; DB-backed login rate-limiting. | Auth & CSRF negative tests |
| SEC-003 | Strict server-side RBAC, IDOR, and consent enforcement | MUST | All protected FastAPI routes enforce role & resource ownership via dependency guards; cross-tenant/unconsented queries return `403`. | Negative authorization suite |
| SEC-004 | Upload validation & safe private document processing | MUST | Enforce <= 5 MB limit, allowlist extensions (`.pdf`, `.png`, `.jpg`, `.txt`) + magic-byte inspection, UUID Blob keys, `X-Content-Type-Options: nosniff`, `Content-Disposition: attachment`. | Malicious upload test suite |
| SEC-005 | No real candidate PII sent to unreviewed free-tier AI | MUST | Gemini adapter is blocked from receiving real candidate PII (names, emails, phones, raw unredacted PII docs) unless explicitly configured/approved; prompts isolate untrusted text and validate strict JSON output; UI renders safely (no `dangerouslySetInnerHTML`). | Adapter PII-redaction + XSS tests |
| SEC-006 | Parameterized SQL & security headers | MUST | Parameterized PostgreSQL queries only (`psycopg` placeholders); responses set `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, and strict CSP. | Header & code audit |

## 6. Integrations
| ID | System / Provider | Data exchanged | Failure / Unavailable behavior |
|---|---|---|---|
| INT-001 | Google Gemini API (server-side adapter) | Anonymized/PII-stripped offer structure prompt -> JSON risk signals | If key unset or call fails, return `ai_status: "unavailable"` with deterministic checks clearly labeled separately. |
| INT-002 | Managed PostgreSQL (Neon or Supabase) | Users, orgs, sessions, offers, consent, reports, blacklist, appeals, audit logs | Return `503` cleanly without leaking DB connection string/stack trace. |
| INT-003 | Vercel Private Blob | Encrypted/private uploaded offer files (UUID paths) | Reject upload/download gracefully (`502`/`503`) if Blob token missing or transfer fails; never fall back to public URLs. |

## 7. Primary user journey
1. Visitor opens OfferTrust Next.js UI -> inspects live anonymized **Transparency Dashboard** without login.
2. Verified HR issues an official offer -> unique `offer_code` + `HMAC-SHA256` recorded in PostgreSQL.
3. Candidate logs in -> uploads offer letter -> validated & stored in **Vercel Private Blob** -> deterministic verifier runs (and Gemini adapter if configured, else explicit AI-unavailable state).
4. Candidate updates offer status & sets HR consent -> verified HR queries candidate competing offers and receives strictly consent-authorized fields.
5. User reports suspected fake offer -> Admin reviews evidence -> issues documented blacklist decision -> blacklisted entity submits appeal -> Admin records appeal decision.

## 8. Error, empty, loading and permission states
All Next.js views render explicit loading skeletons, empty-state CTAs, accessible validation errors, `AI Unavailable` badges when applicable, and clear permission explanations (e.g., `Org Verification Pending` or `Consent Required`).

## 9. Assumptions, constraints and open questions
- `OPEN QUESTION`: Confirm Neon vs. Supabase for PostgreSQL and Vercel Services vs. single-project `vercel.json` routing.
- `ASSUMPTION`: Demo accounts will be clearly labeled `"Demo Data — Non-Production"` and contain synthetic PII only.

## 10. Traceability
All `FR-001`..`FR-010`, `NFR-001`..`NFR-003`, and `SEC-001`..`SEC-006` map to `US-001`..`US-008` and backend/frontend test suites (`TC-001`..`TC-011`).
