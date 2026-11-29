# OfferTrust Vercel Deployment Decision

**Status:** Vercel preflight complete; no deployment performed
**Decision date:** 2026-11-29

## Official submission evidence

The exact official event page is:
- https://hack2skill.com/event/promptwars-x-codex-monarch/?sectionid=6ab9ee62b74a2f2e655b6b0d

The page explicitly requires:
- A public GitHub repository link.
- A working project link that opens without login.
- A short description of what was built and how AI was used.
- Both links for evaluation; private repositories or non-working links may not be evaluated.
- Generative AI use is mandatory.

The exact page does not require Google Cloud Run or name Vercel. It requires a publicly accessible working project link, so Vercel is a valid target unless the authenticated submission form later imposes an additional provider restriction.

Official Vercel evidence:
- https://vercel.com/docs/frameworks/backend/fastapi
- https://vercel.com/docs/functions/runtimes/python
- https://vercel.com/docs/project-configuration

## Selected deployment model

Use one Vercel project with Vercel Services:

- Next.js frontend service rooted at `frontend/`.
- FastAPI backend service rooted at `backend/` with `main:app`.
- Shared public domain and `/api/*` rewrites.
- Server-only environment variables.
- Managed PostgreSQL outside Vercel.
- Vercel Private Blob for documents.

This is preferred over a separate standalone backend deployment because the repository already has same-origin `/api/*` routing and Vercel Services bindings designed for a frontend/backend project.

A single FastAPI-only Vercel function is not sufficient for the Next.js UI. A separate backend Vercel project is possible but is unnecessary if Vercel Services is available for the account/project. The current `vercel.json` uses Vercel Services and must be validated in an actual Vercel deployment.

## Existing routing

- `vercel.json` defines frontend root `frontend/` and framework `nextjs`.
- `vercel.json` defines backend root `backend/`, framework `fastapi`, and entrypoint `main:app`.
- `/api` and `/api/(.*)` are routed to the backend service.
- The remaining routes are routed to the frontend.
- `frontend/next.config.ts` supports `BACKEND_URL` rewrites for local and separate-backend configurations.

For Vercel Services, the frontend should receive `BACKEND_URL` from the service binding rather than a manually copied public URL. Cookies remain same-origin to the shared Vercel domain if the rewrite/service binding is successful.

## Backend deployment readiness

The FastAPI entrypoint exists at `backend/main.py` and defines `app`.

Required runtime behavior:
- `ensure_schema()` initializes/updates the schema at startup.
- The production database must be PostgreSQL.
- SQLite test mode is rejected when `ENVIRONMENT=production` or `VERCEL=1`.
- Memory Blob test mode is rejected in production.
- `DEMO_MODE=true` is rejected in production.
- `APP_SIGNING_SECRET` must be at least 32 characters and not use a development default.
- `BLOB_READ_WRITE_TOKEN` is required for private document storage in production.

Potential serverless issue:
- Direct FastAPI upload is capped at 4 MB by application validation.
- Vercel function payload and execution limits remain account/runtime dependent.
- Long request or provider calls may require a `functions` entry in `vercel.json` to set `maxDuration`.

## PostgreSQL readiness

Production requires `DATABASE_URL` beginning with `postgres://` or `postgresql://`.

Recommended provider:
- Neon free tier is the least complex current project decision.

Required validation:
- SSL-compatible connection string.
- Connection retry/cold-start behavior.
- Migration of existing `users` columns.
- PostgreSQL-only constraints and indexes.
- Transaction and concurrent audit-log testing against a real database.

Neon/Supabase free-tier availability and quotas can change. Any upgraded paid tier is optional and requires owner approval.

## Private document storage readiness

Vercel Private Blob requires:
- A private Blob store enabled in the Vercel project.
- `BLOB_READ_WRITE_TOKEN` in server environment variables.
- Private `access="private"` upload and retrieval operations.
- Server-authorized document download only.

The implementation currently has a private test backend and the Vercel SDK adapter. Live SDK credentials and private transfer operations are not verified. Missing credentials fail closed in application configuration and Blob calls.

No public Blob URL should be returned by API responses.

## Gemini and PII readiness

Gemini is optional.
- Default state: unavailable.
- `GEMINI_API_KEY` and `AI_EXTERNAL_ANALYSIS=true` are required for external analysis.
- Raw document text is not currently transmitted.
- AI output remains advisory and cannot decide fraud or blacklist status.

No Gemini key is required to deploy the public MVP. Missing-key behavior should remain enabled by default.

## Environment variables

Set server-side variables only:

```text
ENVIRONMENT=production
VERCEL=1
DATABASE_URL=postgresql://...sslmode=require
APP_SIGNING_SECRET=<random 32+ character secret>
BLOB_READ_WRITE_TOKEN=<Vercel Private Blob token>
TRUSTED_ORIGINS=https://<deployed-vercel-domain>
DEMO_MODE=false
ALLOW_SQLITE_TEST=0
ALLOW_MEMORY_BLOB_TEST=0
AI_EXTERNAL_ANALYSIS=false
AI_MODEL=gemini-2.5-flash
GEMINI_API_KEY=<optional approved key>
```

Do not use `NEXT_PUBLIC_*` for private values.

For Vercel Services, also use the generated `BACKEND_URL` binding if the deployment model exposes it. It may be unnecessary for same-project rewrites, but the Next configuration supports it.

## Deployment commands

Account authentication and project linking require user action:

```bash
vercel login
vercel link
vercel env add DATABASE_URL production
vercel env add APP_SIGNING_SECRET production
vercel env add BLOB_READ_WRITE_TOKEN production
vercel env add TRUSTED_ORIGINS production
vercel env add ENVIRONMENT production
vercel env add DEMO_MODE production
vercel env add ALLOW_SQLITE_TEST production
vercel env add ALLOW_MEMORY_BLOB_TEST production
vercel env add AI_EXTERNAL_ANALYSIS production
```

Preview build:

```bash
vercel build
vercel dev
```

Deployment is prohibited until the user explicitly approves it:

```bash
vercel --prod
```

## Deployment blockers

- `vercel build --yes` stopped because the local Vercel token is invalid.
- No Vercel account login or project link is available in this workspace.
- Docker and Google Cloud tooling are irrelevant to the Vercel target and are not required.
- No live managed PostgreSQL URL exists.
- No live Vercel Private Blob store/token exists.
- No Vercel account/project link is confirmed in this session.
- `TRUSTED_ORIGINS` requires the final public Vercel domain.
- Live Vercel Services routing, Python runtime packaging, cold-start startup, Blob SDK transfer, and paid/usage limits are unverified.
- The public URL and LinkedIn post URL do not exist.

## Production build findings

Frontend lint, typecheck, and production build pass in the current workspace.

Backend tests pass in synthetic SQLite/memory-Blob mode.

The production build does not prove:
- Vercel routing.
- FastAPI runtime packaging.
- PostgreSQL connectivity.
- Blob credentials.
- Public cookies or CORS behavior.
- Live private document transfer.

## Not deployed

No Vercel project, Neon database, Blob store, domain, secret, paid resource, public URL, or cloud credential was created or changed by this preflight.
