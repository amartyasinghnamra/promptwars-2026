# OfferTrust

OfferTrust is a recruitment offer integrity portal for candidates, HR teams, placement administrators, and public visitors. It separates deterministic verification, application HMAC integrity, external AI advisory signals, and human review.

## Demo

- Public local URL: `http://127.0.0.1:3000`
- Public deployment: DEPLOYED AS A CANDIDATE
- Live URL: https://promptwars-2026-eight.vercel.app
- API status: `/api/health` reports degraded; database-backed `/api/transparency` returns 503 until production environment variables are configured.

## Implemented

- Public anonymized compensation dashboard with a 5-record minimum cohort
- Candidate, HR, and admin authentication surfaces
- Candidate offer upload validation and private in-memory test Blob storage
- Official offer issuance for verified HR organizations
- Candidate consent policies
- Fraud report, blacklist, and appeal workflows
- Hash-chained audit-log append and verification
- Explicit Gemini `AI Unavailable` state; external AI is disabled unless separately enabled

## Not yet production-verified

- Real Neon/PostgreSQL and Vercel Private Blob credentials
- Production deployment and live smoke testing
- Full PDF/image structure validation and malware scanning
- External organization identity verification
- A final audit/monitoring and moderation operations UI

## Architecture

Next.js 15 serves the public and role workspaces. FastAPI provides same-origin `/api` routes. PostgreSQL is the production persistence target; isolated SQLite and memory Blob backends are test-only. See `docs/04-ARCHITECTURE.md`.

## Run locally

```bash
# Backend
cd backend
OFFERTRUST_TEST=1 ALLOW_SQLITE_TEST=1 ALLOW_MEMORY_BLOB_TEST=1 PYTHONPATH=. ../.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000

# Frontend
cd frontend
npm run dev -- --hostname 127.0.0.1 --port 3000
```

The test-only SQLite and memory Blob modes must never be enabled in Vercel or production.

## Configuration

Copy `.env.example` and supply server-side values. Required server-only variables include `DATABASE_URL`, `APP_SIGNING_SECRET`, `BLOB_READ_WRITE_TOKEN`, `GEMINI_API_KEY`, and `AI_MODEL`. Optional test/local variables must remain disabled in production. Never add `NEXT_PUBLIC_*` secrets.

## Security and AI limits

- Password hashes use bounded PBKDF2-SHA256 verification.
- Sessions are database-backed and store only token hashes.
- State-changing routes require a session cookie and CSRF token plus trusted-origin checks.
- Documents remain private and require resource authorization.
- Gemini external analysis is opt-in and receives no raw document text or candidate identity in the current adapter.
- AI output is advisory only and cannot blacklist or reject an account automatically.
- HMAC proves application-record integrity; it does not prove that an employer genuinely issued an offer or external employer identity.
- The audit hash chain detects many accidental or ordinary tampering changes but is not tamper-proof against a privileged database administrator.

## Testing

```bash
OFFERTRUST_TEST=1 ALLOW_SQLITE_TEST=1 ALLOW_MEMORY_BLOB_TEST=1 PYTHONPATH=backend .venv/bin/python -m pytest -q backend/tests/test_security.py
cd frontend && npm run typecheck && npm run build
```

Latest observed result: 29 backend tests passed; frontend lint, typecheck, and production build passed; linked Vercel build passed locally.

## Status

See `PROJECT_PROGRESS.md` and `docs/SECURITY_REMEDIATION_PLAN.md`. This repository is not claimed production-secure or deployed.

Vercel is the selected deployment target. The exact official PromptWars × Codex Monarch page requires a public GitHub repository and a working project link that opens without login; it does not mandate Cloud Run or another provider. No Vercel deployment, live database, private Blob store, or public URL exists yet. See `docs/DEPLOYMENT_DECISION.md`.
