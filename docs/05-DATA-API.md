# Data Model and API Contracts — OfferTrust

## Data classification
- **Public:** Aggregated/anonymized Transparency Dashboard stats (company, role, verified count, min/median/max CTC — zero candidate PII), public offer-code authenticity status (company/role/validity only, no compensation or candidate identity).
- **Internal:** Organization verification records, offer status transitions, anonymized fraud decision records.
- **Confidential:** Individual offers, compensation breakdowns (`ctc`, `fixed_pay`, `variable_pay`), Vercel Private Blob document keys, candidate consent settings, fraud report evidence, notifications, audit logs.
- **Restricted / Secrets:** Password hashes (`PBKDF2-SHA256` or `Argon2`), session token hashes, `DATABASE_URL`, `BLOB_READ_WRITE_TOKEN`, `APP_SIGNING_SECRET`, `GEMINI_API_KEY`. Never sent to browser or Next.js `NEXT_PUBLIC_*` env vars.

## PostgreSQL schema (Managed Neon / Supabase)
- `users`: `id` (UUID PK), `email` (unique), `full_name`, `role` (`candidate` | `hr` | `admin`), `password_hash`, `org_id` (FK nullable), `is_blacklisted` (bool), `created_at`
- `organizations`: `id` (UUID PK), `name`, `domain`, `verification_status` (`pending` | `verified` | `rejected`), `reviewed_by` (FK), `review_note`, `created_at`
- `sessions`: `token_hash` (PK, SHA-256 of cookie token), `user_id` (FK), `csrf_token`, `expires_at`, `created_at`
- `rate_limits`: `bucket_key` (PK, e.g., `login:<ip>:<email_hash>`), `attempt_count`, `window_reset_at` (stateless serverless rate-limiting)
- `offers`: `id` (UUID PK), `offer_code` (unique `OFR-YYYY-XXXX`), `candidate_id` (FK nullable), `candidate_email`, `org_id` (FK), `company_name`, `issued_by_hr_id` (FK nullable), `source_type` (`hr_issued` | `candidate_uploaded`), `role_title`, `ctc` (numeric), `fixed_pay` (numeric), `variable_pay` (numeric), `verification_status` (`Verified` | `Pending Verification` | `Rejected` | `Expired`), `candidate_status` (`Offered` | `Accepted` | `Declined` | `Withdrawn` | `Joined`), `blob_pathname` (nullable private Blob path), `doc_mime`, `doc_sha256`, `hmac_signature`, `deterministic_flags_json`, `ai_status` (`unavailable` | `completed` | `failed`), `ai_findings_json`, `duplicate_of_offer_id`, `expires_at`, `created_at`, `updated_at`
- `consent_policies`: `candidate_id` (PK/FK), `mode` (`none` | `existence_only` | `full_comp_verified_hr` | `allowlist`), `allowed_org_ids` (JSONB), `updated_at`
- `notifications`: `id` (UUID PK), `user_id` (FK), `message`, `is_read` (bool), `created_at`
- `fraud_reports`: `id` (UUID PK), `reporter_id` (FK), `target_type` (`offer` | `user` | `organization`), `target_id` (UUID), `reason`, `evidence_summary`, `status` (`under_review` | `dismissed` | `action_taken`), `reviewed_by` (FK), `decision_note`, `created_at`, `reviewed_at`
- `blacklist_entries`: `id` (UUID PK), `entity_type` (`user` | `organization`), `entity_id` (UUID), `fraud_report_id` (FK), `reason`, `status` (`active` | `overturned`), `created_by` (FK), `created_at`
- `appeals`: `id` (UUID PK), `blacklist_id` (FK), `appellant_id` (FK), `explanation`, `status` (`pending` | `upheld` | `overturned`), `reviewed_by` (FK), `decision_note`, `created_at`, `reviewed_at`
- `audit_logs`: `id` (BIGSERIAL PK), `actor_id` (UUID), `action`, `entity_type`, `entity_id`, `details_json` (JSONB), `prev_hash`, `entry_hash`, `created_at`

## FastAPI endpoints (`/api/py/*`; `HttpOnly` cookie + `X-CSRF-Token` on mutations)
| Endpoint | Method | AuthZ | Input / limits | Output / behavior | Errors |
|---|---|---|---|---|---|
| `/api/py/health` | GET | Public | — | `{status, db_ok, blob_configured, ai_status}` | `503` |
| `/api/py/transparency` | GET | Public | `?company=&role=` | Aggregated verified stats only (zero PII / Blob URLs) | `400` |
| `/api/py/auth/register` | POST | Public | `email`, `full_name`, `password` (>= 8), `role` (`candidate`/`hr`), `org_name`, `org_domain` | Creates user (`hr` org starts `pending`), DB session + CSRF token | `400`, `409`, `429` |
| `/api/py/auth/login` | POST | Public | `email`, `password` (or labeled demo role login if `DEMO_MODE=true`) | Sets `HttpOnly` cookie + returns `user` + `csrf_token` | `401`, `403`, `429` |
| `/api/py/auth/logout` | POST | Any auth | CSRF token | Deletes DB session row & clears cookie | `401`, `403` |
| `/api/py/auth/me` | GET | Any auth | — | Current user, org status, unread notifications | `401` |
| `/api/py/candidate/offers` | GET | `candidate` | — | Candidate offers + deterministic/AI verification fields | `401`, `403` |
| `/api/py/candidate/offers/upload` | POST | `candidate` | `multipart/form-data` (<= 5 MB: `.pdf`/`.png`/`.jpg`/`.txt` + fields) | Validates bytes, uploads to Private Blob, runs deterministic checks + Gemini adapter (or `ai_status: unavailable`) | `400`, `413`, `415` |
| `/api/py/candidate/offers/{id}/status` | PATCH | `candidate` (owner) | `{candidate_status}` | Updates offer lifecycle + notification + audit row | `400`, `403`, `404` |
| `/api/py/candidate/consent` | PUT | `candidate` | `{mode, allowed_org_ids}` | Updates `consent_policies` + audit row | `400`, `403` |
| `/api/py/hr/offers` | GET / POST | `hr` (verified org) | POST: `candidate_email`, `role_title`, `ctc`, `fixed_pay`, `variable_pay`, optional file | Issues `Verified` offer w/ `offer_code`, `HMAC-SHA256`, `doc_sha256` | `400`, `403`, `409` |
| `/api/py/hr/offers/{id}/verify` | PATCH | `hr` (verified org) | `{verification_status, note}` | Verifies/rejects candidate-submitted letter for HR's org | `403`, `404` |
| `/api/py/hr/candidate-check` | GET | `hr` (verified org) | `?email=` | Evaluates `consent_policies` in DB before returning existence or comp | `400`, `403` |
| `/api/py/offers/{id}/document` | GET | Owner / verified HR of org / Admin | — | Server-authorized download from Private Blob (`nosniff`, `attachment`) | `403`, `404` |
| `/api/py/offers/verify-code` | GET | Public / Any auth (rate-limited) | `?offer_code=` | Returns authentic org, role, status & HMAC check (zero PII/comp) | `404`, `429` |
| `/api/py/fraud-reports` | GET / POST | Any auth (GET scoped) | `target_type`, `target_id`, `reason`, `evidence_summary` | Creates `under_review` report; never auto-blacklists | `400`, `403`, `404` |
| `/api/py/admin/organizations/{id}` | PATCH | `admin` | `{verification_status, review_note}` | Approves/rejects HR org | `400`, `403`, `404` |
| `/api/py/admin/fraud-reports/{id}/decide` | PATCH | `admin` | `{decision, reason, blacklist_target}` | Dismisses or creates `blacklist_entries` with written reason | `400`, `403`, `404` |
| `/api/py/appeals` | POST / PATCH | Blacklisted user (POST) / `admin` (PATCH) | `blacklist_id`, `explanation` / `{status, decision_note}` | Files appeal or updates status (`upheld`/`overturned`) | `400`, `403`, `404` |
| `/api/py/admin/audit-logs` | GET | `admin` | — | Returns hash-chained audit logs + chain validity boolean | `403` |

## Validation and AI PII policy
- **Numeric & length bounds:** `ctc > 0`, `fixed_pay >= 0`, `variable_pay >= 0`, text notes <= 500 chars, file <= 5 MB (note Vercel Serverless body limit: keep uploads <= 4 MB via direct FastAPI upload, or use server-authorized signed client-to-Blob upload if > 4 MB).
- **AI PII protection:** Candidate email, phone, full name, and raw unredacted documents must **never** be sent to an unreviewed Gemini free-tier endpoint. When Gemini is enabled, send only PII-redacted structural metadata/snippets unless explicit approved enterprise configuration is present.
