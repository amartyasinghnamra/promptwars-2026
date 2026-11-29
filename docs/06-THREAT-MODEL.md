# Threat Model — OfferTrust

## Assets
1. **Authentication & session state** (`password_hash`, PostgreSQL `sessions`, `APP_SIGNING_SECRET`).
2. **Confidential offer data & Private Blob documents** (`ctc`, `fixed_pay`, `variable_pay`, uploaded offer PDFs/images).
3. **Verification & consent integrity** (`consent_policies`, `offers.verification_status`, `hmac_signature`, `audit_logs` hash chain).
4. **Accountability / reputation records** (`fraud_reports`, `blacklist_entries`, `appeals`).
5. **External service secrets** (`DATABASE_URL`, `BLOB_READ_WRITE_TOKEN`, `GEMINI_API_KEY`).

## Actors and trust boundaries
- **Actors:** Unauthenticated visitor, Candidate, Verified HR, Unverified HR, Admin/Coordinator, Malicious user/attacker, External Gemini API.
- **Trust boundaries:**
  1. Next.js Browser Client <-> Stateless FastAPI Backend (all cookies, headers, query params, payloads, and uploaded files are untrusted).
  2. FastAPI Backend <-> Managed PostgreSQL & Vercel Private Blob (least-privilege server credentials only).
  3. FastAPI Backend <-> Gemini API (prompt-injection risk on untrusted offer text + PII leakage risk on unreviewed free-tier AI).

## Entry points
Auth routes, multipart/signed upload endpoints, HR candidate check, offer-code lookup, fraud/appeal routes, public `/api/py/transparency`.

## Threat register
| ID | Threat / abuse case | Likelihood | Impact | Mitigation | Residual risk |
|---|---|---|---|---|---|
| TH-001 | **Real candidate PII sent to unreviewed free-tier AI / Prompt injection** | High | High | Redact/block real candidate PII before Gemini adapter call; isolate untrusted text in delimiters; validate JSON schema; render safely in React (no `dangerouslySetInnerHTML`); show explicit `AI Unavailable` state when unkeyed. | Low (when AI disabled, zero external data leaves server). |
| TH-002 | **Vercel Blob public exposure of sensitive offer letters** | Medium | High | Store strictly in **Vercel Private Blob** (`access: "private"`); never expose direct Blob URLs to public/UI; gate `/api/py/offers/{id}/document` behind server-side auth + RBAC + `Content-Disposition: attachment` + `nosniff`. | Low. |
| TH-003 | **IDOR / Candidate consent bypass by HR** | High | High | Enforce `consent_policies` and verified-org check strictly inside FastAPI service/SQL layer before returning count or compensation; return `403` otherwise. | Low. |
| TH-004 | **Secret exposure in Next.js bundle or Git** | Medium | High | Keep `DATABASE_URL`, `BLOB_READ_WRITE_TOKEN`, `APP_SIGNING_SECRET`, `GEMINI_API_KEY` server-only (never `NEXT_PUBLIC_*`); ignore `.env*`; scan diffs before commit. | Low. |
| TH-005 | **Malicious file upload / path traversal / serverless payload DoS** | Medium | High | Enforce <= 4 MB serverless request cap (or signed Blob upload <= 5 MB), validate extension + magic bytes, ignore client filenames (UUID Blob keys), validate PDF/image headers. | Low (full AV scanning out of hackathon scope — document). |
| TH-006 | **Unverified HR company impersonation** | Medium | High | New HR orgs start `pending`; only `admin` can approve `verified`; unverified HR receives `403` on offer issuance & candidate lookup. | Low. |
| TH-007 | **Automated / weaponized blacklisting without due process** | Medium | High | Zero auto-blacklisting; fraud reports enter `under_review`; Admin review with mandatory written reason required; `appeals` workflow supported. | Low-Medium (Admin judgment). |
| TH-008 | **PII leak on Public Transparency Dashboard** | Medium | High | `/api/py/transparency` queries strict SQL aggregates (`COUNT`, `MIN`, `AVG/MEDIAN`, `MAX` grouped by `company_name`, `role_title` only) and validates output schema. | Low. |
| TH-009 | **CSRF, SQL injection, brute-force login, or stateless session forgery** | Medium | High | Parameterized PostgreSQL queries; `HttpOnly` `SameSite=Lax` cookies + `X-CSRF-Token` validation; PostgreSQL-backed `rate_limits` (`429`) instead of ephemeral memory. | Low. |
| TH-010 | **False representation of deterministic rules as AI** | Medium | Medium | Separate `deterministic_flags` and `ai_status`/`ai_findings` fields in API and UI; badge deterministic checks accurately. | Low. |

## Verification evidence and guarantees

- Current code enforces server-side role checks for implemented HR/Admin/Candidate routes, and public aggregation excludes candidate fields and private Blob paths.
- The audit hash chain should be described as integrity verification for ordinary row consistency, not tamper-proof storage. A privileged database administrator can rewrite both rows and hashes.
- An application HMAC proves that a stored record matches its application-generated signature. It does not prove external employer identity or actual employment issuance.
- Deterministic checks and exact document hashes are not evidence of a visually edited or semantically similar document.
- External Gemini analysis is disabled by default and the adapter does not transmit raw document text or candidate identity.
- Remaining verification evidence: PostgreSQL concurrency tests, live Private Blob authorization, malware/PDF structure scanning, full browser journey, deployment smoke test, and a dedicated secret scanner.
