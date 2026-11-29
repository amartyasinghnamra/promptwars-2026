# Deployment and Operations — OfferTrust

## Hosting decision
Deploy **Next.js (TypeScript + Tailwind CSS)** + **Python FastAPI** on **Vercel**, backed by **Managed PostgreSQL (Neon or Supabase)** and **Vercel Private Blob**.
- **Routing evaluation:** Evaluate **Vercel Services** for frontend/backend routing, while retaining a **single-project fallback** (`vercel.json` routing Next.js pages + `/api/py/*` Python serverless entrypoint in one Vercel project) so cookies remain same-origin and deployments are atomic.

## Required accounts, credentials, and free-tier limitations
Do **not** introduce paid services without explicit owner approval.

| Service | Account needed | Required server-side env vars | Free-tier limitations & design mitigations |
|---|---|---|---|
| **GitHub** | Public repo owner (`amartyasinghnamra/promptwars-2026`) | GitHub Actions `GITHUB_TOKEN` (least privilege) | Public repo open to judges; never commit `.env*` or secrets. |
| **Vercel** (Hobby / Free) | Vercel account linked to GitHub repo | `APP_SIGNING_SECRET`, Vercel Blob token | Stateless functions only (no local disk/memory state); ~4.5 MB serverless request payload cap -> enforce <= 4 MB direct upload (or short-lived signed Blob upload); ~10s execution budget -> keep DB queries fast & AI timeout <= 8s; Hobby is non-commercial. |
| **Vercel Private Blob** | Enabled in Vercel project Storage | `BLOB_READ_WRITE_TOKEN` (Private store) | Must select **Private** access (never Public); verify Hobby storage/ops quota; stream or issue short-lived server-authorized downloads only. |
| **Neon or Supabase** (Free Postgres) | Neon or Supabase account + DB | `DATABASE_URL` (SSL required) | ~0.5 GB storage; Neon free compute auto-suspends after inactivity (0.5–2s cold wake) / Supabase pauses after 7d idle -> implement clean DB connection retry/pool settings (`pool_pre_ping`). |
| **Google Gemini API** (Optional / Unkeyed) | Google AI Studio key (`GEMINI_API_KEY`) | `GEMINI_API_KEY`, `AI_MODEL` | **No key currently available** -> app runs in explicit `AI Unavailable` state. Free tier enforces strict RPM/TPM limits and unreviewed free-tier terms -> **never send real candidate PII** to unreviewed free-tier AI (`SEC-005`). |

## Build and deployment
- **Local dev prerequisites (currently missing in workspace `PATH`):** Node.js LTS + `npm`/`pnpm`, Python `pip`/`uv`, and `vercel` CLI.
- **CI (`.github/workflows/ci.yml`):** Least-privilege (`contents: read`) workflow running Python `pytest` + Next.js `tsc --noEmit` & `npm run build` on push/PR.
- **Vercel deploy:** Auto-deploy from `main` (or `vercel deploy --prod` after verification).

## Public verification (populate on Milestone M4)
- URL: TBD
- Vercel deployment ID: TBD
- Commit: TBD
- Date/time: TBD
- Fresh-session smoke test: NOT RUN
- Core user journey result: NOT RUN

## Rollback
- Tag `v0.1-working-demo` at Milestone `M1` and preserve known-good tags before major changes.
- Roll back via `git revert <commit>` and/or promoting the previous known-good deployment in Vercel.

## Cloud Run readiness decision

The repository is prepared for two separate Cloud Run containers: `offertrust-backend` and `offertrust-frontend`. Backend Docker/port/startup configuration is in `backend/Dockerfile`; frontend standalone/Docker configuration is in `frontend/Dockerfile` and `frontend/next.config.ts`.

Cloud Run is not confirmed mandatory by tracked repository evidence. The official event checklist requires a public URL; Vercel and Cloud Run are both deployment options unless the authenticated Hack2Skill form requires a specific URL field.

No Cloud Run URL exists, no live database exists, no private Blob credential exists, and no deployment has been performed.

See `docs/DEPLOYMENT_DECISION.md` for exact evidence sources, required services, IAM roles, environment variables and commands.

## Current deployment status

- Deployment has not been authorized or performed.
- Local backend and frontend smoke processes were observed responding on `127.0.0.1:8000` and `127.0.0.1:3000`.
- Vercel routing and `main:app` entrypoint are implemented in source, but live Vercel/Neon/Blob credentials and a public URL are not available in this workspace.
- Do not enable `ALLOW_SQLITE_TEST`, `ALLOW_MEMORY_BLOB_TEST`, or `DEMO_MODE` in production.
- Private Blob storage must use an explicitly private store and verified SDK credentials.
