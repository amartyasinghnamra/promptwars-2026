# OfferTrust Deployment Decision

**Decision date:** 2026-11-29
**Status:** Pre-deployment; no deployment performed

## Event requirement conclusion

The tracked official OfferTrust problem/scope records require:

- A public GitHub repository.
- A public project URL that opens without login.
- A working deployed core journey.
- No deployment URL provider is named as mandatory in the tracked repository evidence.

Evidence:

- [PromptWars event mode](https://github.com/amartyasinghnamra/promptwars-2026/blob/main/PROMPTWARS_EVENT_MODE.md) - public URL and submission checklist.
- [OfferTrust problem scope](https://github.com/amartyasinghnamra/promptwars-2026/blob/main/docs/01-PROBLEM-SCOPE.md) - public URL requirement.
- [Official tracked problem statement PDF](https://github.com/amartyasinghnamra/promptwars-2026/blob/main/docs/PromptWars_2026_Problem_Statement_OfferTrust.pdf) - offered as the official brief.
- [Hack2Skill PromptWars page](https://www.hack2skill.com/hackathons/promptwars) - submission portal to verify form fields when authenticated.

Cloud Run is therefore **not confirmed as mandatory** by the repository evidence. The official PDF and tracked event instructions require a public URL, not specifically Cloud Run. The submission form itself must be checked only after authentication because it may contain a Cloud Run-specific field that is not present in the tracked files.

## Deployment decision

Use two separate Google Cloud Run services:

1. `offertrust-backend`: Python FastAPI container.
2. `offertrust-frontend`: Next.js standalone container.

The frontend receives the backend Cloud Run URL in `BACKEND_URL` and proxies `/api/*` server-side. This preserves same-origin browser cookies and avoids browser CORS credentials.

Do not deploy the frontend only. Do not use SQLite or memory Blob modes. Do not assume Vercel Blob credentials are available outside Vercel; live SDK credentials and private transfer behavior must be verified.

## Cloud Run architecture

```text
Public browser
  -> offertrust-frontend.run.app
       -> server-side /api/* rewrite
       -> offertrust-backend.run.app
  -> Neon/Supabase PostgreSQL
  -> Vercel Private Blob or approved private Blob provider
```

Cloud Run container requirements:

- Frontend port: `8080`.
- Backend port: `${PORT:-8080}`.
- Backend health route: `/api/health`.
- Public access: `--allow-unauthenticated` on both services.
- Cookies: `HttpOnly`, `SameSite=Lax`, `Secure` in production, explicit path `/`.
- Private documents: server-authorized read/download only.
- AI: external Gemini disabled unless explicitly enabled and privacy-approved.

## Container files

- `backend/Dockerfile`: Python FastAPI image.
- `frontend/Dockerfile`: Next.js standalone image.
- `.dockerignore`: excludes secrets, environments, dependencies, build output, databases and private data.

## Required Google Cloud setup

Account action required:

- Google Cloud account sign-in.
- Billing account association if Cloud Run or Artifact Registry is billed for usage. Cloud Run free-tier/service limits may apply, but actual quota and billing must be confirmed in the Google Cloud project.
- Project selection and region selection.
- Permission to enable APIs and deploy Cloud Run services.

Required APIs:

- Cloud Run Admin API.
- Artifact Registry API or Cloud Build API.
- Secret Manager API if secrets are stored in Secret Manager.

IAM roles for the deployer:

- Cloud Run Developer.
- Service Account User.
- Artifact Registry Writer/Reader where container build or pull is used.
- Secret Manager Secret Accessor for deployed secrets where Secret Manager is used.

Official source:

- [Cloud Run deployment guide](https://docs.cloud.google.com/run/docs/deploying)
- [Cloud Run public access](https://docs.cloud.google.com/run/docs/securing/authenticating#service-to-service)
- [Cloud Run pricing/free tier](https://cloud.google.com/run/pricing)
- [Google Cloud free trial and free program](https://cloud.google.com/free)

## Required environment variables

Backend:

- `ENVIRONMENT=production`
- `DATABASE_URL=postgresql://...?...sslmode=require`
- `APP_SIGNING_SECRET=<secret, 32+ characters>`
- `BLOB_READ_WRITE_TOKEN=<private Blob credential>`
- `TRUSTED_ORIGINS=https://offertrust-frontend-...run.app`
- `GEMINI_API_KEY=<only if external AI is separately approved>`
- `AI_EXTERNAL_ANALYSIS=false` by default
- `AI_MODEL=gemini-2.5-flash`
- `DEMO_MODE=false`
- `ALLOW_SQLITE_TEST=0`
- `ALLOW_MEMORY_BLOB_TEST=0`

Frontend:

- `BACKEND_URL=https://offertrust-backend-...run.app`
- `NODE_ENV=production`

No `NEXT_PUBLIC_*` private secret is permitted.

## Pre-deployment commands

```bash
cd /home/amartya/promptwars-engineering-kit

gcloud auth login
gcloud config set project PROJECT_ID

gcloud services enable run.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com

# One-time repository setup, if not already provisioned
gcloud artifacts repositories create offertrust \
  --repository-format=docker \
  --location=REGION

# Build and push backend
gcloud builds submit backend --tag REGION-docker.pkg.dev/PROJECT_ID/offertrust/backend:latest

gcloud run deploy offertrust-backend \
  --image REGION-docker.pkg.dev/PROJECT_ID/offertrust/backend:latest \
  --region REGION \
  --allow-unauthenticated \
  --port 8080 \
  --set-env-vars "ENVIRONMENT=production,DEMO_MODE=false,AI_EXTERNAL_ANALYSIS=false,ALLOW_SQLITE_TEST=0,ALLOW_MEMORY_BLOB_TEST=0" \
  --set-secrets "DATABASE_URL=DATABASE_URL:latest,APP_SIGNING_SECRET=APP_SIGNING_SECRET:latest,BLOB_READ_WRITE_TOKEN=BLOB_READ_WRITE_TOKEN:latest"

# Record the backend URL
BACKEND_URL=$(gcloud run services describe offertrust-backend --region REGION --format='value(status.url)')

# Build and push frontend
gcloud builds submit frontend --tag REGION-docker.pkg.dev/PROJECT_ID/offertrust/frontend:latest

gcloud run deploy offertrust-frontend \
  --image REGION-docker.pkg.dev/PROJECT_ID/offertrust/frontend:latest \
  --region REGION \
  --allow-unauthenticated \
  --port 8080 \
  --set-env-vars "BACKEND_URL=$BACKEND_URL,NODE_ENV=production"

FRONTEND_URL=$(gcloud run services describe offertrust-frontend --region REGION --format='value(status.url)')

gcloud run services update offertrust-backend \
  --region REGION \
  --set-env-vars "ENVIRONMENT=production,TRUSTED_ORIGINS=$FRONTEND_URL,DEMO_MODE=false,AI_EXTERNAL_ANALYSIS=false,ALLOW_SQLITE_TEST=0,ALLOW_MEMORY_BLOB_TEST=0"
```

These commands require explicit account authentication and do not run without credentials. They may incur Cloud Run, Artifact Registry, Secret Manager, database or Blob charges. No such resources are created by this repository preparation.

## Free-tier and billable risks

Free or low-cost possibilities:

- Cloud Run may have usage allowances, but quota, region and billing status must be confirmed in the user's account.
- Artifact Registry storage and operations may be billed after allowances.
- Secret Manager has usage limits and may be billed.
- Managed PostgreSQL must be provisioned outside this repository; Neon/Supabase free tiers can change and may require account approval.
- Vercel Blob private storage may require an external Vercel account or may not be a suitable Cloud Run storage dependency; use only after live SDK verification.
- Gemini free-tier analysis is disabled by default and must not receive real PII.

Potentially billable:

- Cloud Run compute beyond free allowance.
- Artifact Registry storage.
- Cloud Build/container build resources.
- Managed database compute/storage/egress.
- Private Blob storage/egress.
- External Gemini usage.

## Deployment blockers

1. No Google Cloud project or billing account is verified in this workspace.
2. No live PostgreSQL URL is available.
3. No live private Blob credential is verified for Cloud Run.
4. No Cloud Run URLs exist.
5. No LinkedIn post URL exists.
6. Exact submission-form Cloud Run field requirement remains unconfirmed until the authenticated Hack2Skill form is inspected.
7. Cloud Run deployment requires explicit user approval and account login.
