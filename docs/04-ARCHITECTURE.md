# Architecture — OfferTrust

## Context and constraints
- **Time-box:** Submit working public GitHub repo + public URL before `17:00 IST` (`2026-11-29`).
- **Locked Stack:**
  - **Frontend:** Next.js (App Router) + TypeScript + Tailwind CSS.
  - **Backend:** Python + FastAPI deployed on Vercel's Python runtime.
  - **Routing:** Evaluate Vercel Services for frontend/backend routing; retain a single-project fallback (`vercel.json` routing Next.js frontend + `/api/py/*` FastAPI serverless entry point in one Vercel project).
  - **Stateless Execution:** Request handlers must rely on **zero** process memory (no in-memory session dict or in-memory rate-limit counters) and **zero** local filesystem persistence.
  - **Data & Storage:** Managed PostgreSQL (**Neon** or **Supabase**) + **Vercel Private Blob** for sensitive documents.
  - **AI:** Server-side **Gemini API** adapter only (no API key currently available -> explicit AI-unavailable state).

## Architecture overview
```
Browser (Next.js + TypeScript + Tailwind CSS)
   │  HTTPS (Same-origin /api/py/* via Vercel Services or single-project rewrite)
   │  HttpOnly SameSite=Lax Session Cookie + X-CSRF-Token
   ▼
Stateless Python + FastAPI Backend (Vercel Python Serverless Runtime)
   ├── Auth, CSRF & DB-Backed Rate Limiter (PostgreSQL `sessions` & `rate_limits`)
   ├── RBAC & Consent Gate (`candidate`, `hr` [verified org], `admin`)
   ├── Offer Verification Engine
   │     ├── Deterministic Verifier (SHA-256 hash match, HMAC-SHA256 proof,
   │     │                         duplicate active offer check, CTC math check)
   │     └── Gemini Provider Adapter (server-side only, PII-redacted input,
   │                                  explicit `ai_status: unavailable` if unconfigured)
   ├── Fraud Reports, Admin Review, Blacklist & Appeals Service (no auto-blacklist)
   └── Hash-Chained Audit Logger (PostgreSQL `audit_logs`)
   │
   ├── Managed PostgreSQL (Neon / Supabase — parameterized queries)
   └── Vercel Private Blob (private access only; server-authorized read/download)
```

## Components and responsibilities
| Component | Responsibility | Technology |
|---|---|---|
| Frontend (`frontend/` or root Next.js app) | Responsive Candidate, HR/Company, Admin, and Public Transparency Dashboards; loading/empty/error states | Next.js + TypeScript + Tailwind CSS |
| Backend (`api/` FastAPI app) | Stateless REST API, RBAC, consent policy enforcement, verification pipeline, CSRF/session checks | Python + FastAPI + Pydantic |
| Persistence | Users, orgs, sessions, rate-limit buckets, offers, consent, fraud reports, blacklist, appeals, audit logs | Managed PostgreSQL (Neon or Supabase) |
| Sensitive Document Vault | Private storage of uploaded offer letters (`.pdf`, `.png`, `.jpg`, `.txt`, <= 5 MB) with zero public URLs | Vercel Private Blob (`access: "private"`) |
| AI Provider Adapter | Server-side Gemini integration for structured anomaly hints; explicit `AI Unavailable` state when unkeyed | `google-genai` / `httpx` server-side adapter (`GEMINI_API_KEY`) |

## Deterministic checks vs. Generative AI (Strict Separation)
- **Deterministic Integrity Engine (Always active, labeled `"Deterministic Verification"`):**
  1. Unique `offer_code` (`OFR-YYYY-XXXX`) + `HMAC-SHA256` signature verification for HR-issued offers.
  2. Document `SHA-256` matching against official HR records.
  3. Duplicate active offer detection (same candidate + company + role or duplicate document digest).
  4. Compensation math validation (`fixed_pay + variable_pay == ctc`, bounds checks) and verified-organization check.
- **Gemini AI Adapter (`INT-001`, labeled `"Gemini AI Risk Assist"` only when active):**
  - Currently **no API key** -> returns `ai_status: "unavailable"` with clear UI banner (`"AI Analysis Unavailable — showing deterministic integrity checks only"`).
  - **Never** label deterministic checks as generative AI.
  - **PII Guard (`SEC-005`):** Never transmit real candidate PII (full name, email, phone, address, Aadhaar/PAN, raw unredacted files) to an unreviewed AI free tier. Strip/redact PII before sending anonymized structural text, or restrict live Gemini calls to synthetic/redacted snippets when configured.
  - **No auto-blacklisting:** Neither deterministic flags nor AI risk scores can blacklist a user or organization; Admin evidence review is mandatory.

## Consent-based compensation & Private Blob handling
- **Consent gate:** `consent_policies` evaluated in PostgreSQL/FastAPI inside `/api/hr/candidate-check` before returning existence or compensation fields.
- **Upload flow:** Client uploads <= 5 MB file to FastAPI (or via short-lived server-issued Blob upload token scoped to validated MIME/size), backend verifies magic bytes & computes `SHA-256`, stores under UUID key in **Vercel Private Blob**, and never exposes direct Blob URLs.
- **Download flow:** `/api/offers/{id}/document` verifies session + ownership/verified-HR/Admin authorization, then streams bytes with `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff` (or redirects/returns short-lived server-authorized read token strictly to the verified caller).

## Deployment topology (Vercel Services vs. Single-Project Fallback)
- **Primary Evaluation:** Vercel Services routing Next.js frontend and Python FastAPI service cleanly under one domain.
- **Single-Project Fallback (Guaranteed Working Path):** One Vercel project containing Next.js (`app/`), Python FastAPI entrypoint (`api/index.py` or `api/py/*`), and `vercel.json` rewrites routing `/api/py/:path*` -> FastAPI so cookies remain same-origin and deploy atomically with zero CORS issues.
