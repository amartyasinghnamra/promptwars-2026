# Architecture and Product Decisions — OfferTrust

Record decisions chronologically. Do not silently reverse a decision; add a new entry explaining why.

## ADR-001 — Next.js + TypeScript + Tailwind CSS Frontend & Python + FastAPI Backend on Vercel
- Date: 2026-11-29
- Status: ACCEPTED (human architecture decision)
- Context: Need rapid, responsive UI across 4 interfaces (Public, Candidate, HR, Admin) plus Python FastAPI backend deployable cleanly on Vercel Python runtime.
- Decision: Use Next.js + TypeScript + Tailwind CSS for the frontend and stateless Python + FastAPI on Vercel's Python runtime for the backend. Evaluate Vercel Services routing while retaining a single-project `vercel.json` rewrite fallback.
- Alternatives: Zero-dependency Python stdlib server (`ADR-001` draft, superseded before implementation).
- Consequences: Modern TypeScript UI and FastAPI OpenAPI/Pydantic validation; requires installing Node.js/npm/Next.js and Python FastAPI/DB/Blob dependencies before `M1`.
- Related requirements: `FR-001`..`FR-010`, `NFR-001`, `NFR-003`.

## ADR-002 — Stateless Serverless Handlers + Managed PostgreSQL + Vercel Private Blob
- Date: 2026-11-29
- Status: ACCEPTED (human architecture decision)
- Context: Vercel serverless Python functions are ephemeral and stateless; offer letters contain sensitive PII/compensation.
- Decision: Persist all sessions, rate-limit buckets, offers, consent policies, reports, appeals, and audit logs in Managed PostgreSQL (**Neon** free tier, confirmed 2026-11-29), and store uploaded documents exclusively in Vercel Private Blob with server-authorized reads/short-lived signed ops.
- Alternatives: In-memory sessions, local SQLite, or local disk uploads (incompatible with Vercel serverless).
- Consequences: Horizontally stateless and cold-start safe; requires `DATABASE_URL` and `BLOB_READ_WRITE_TOKEN` configured on Vercel.
- Related requirements: `NFR-003`, `SEC-002`, `SEC-004`.

## ADR-003 — Server-Side Gemini Adapter with Explicit AI-Unavailable State & Strict PII Policy
- Date: 2026-11-29
- Status: ACCEPTED (human architecture decision)
- Context: No Gemini API key is currently available, and real candidate PII must not be sent to an unreviewed free-tier AI service; deterministic checks must never be misrepresented as AI.
- Decision: Implement a server-side Gemini provider adapter cleanly separated from deterministic integrity checks (`HMAC`, `SHA-256`, duplicates, CTC math). When `GEMINI_API_KEY` is unset, expose an explicit `AI Unavailable` state in API and UI. Never auto-blacklist from AI or deterministic flags.
- Alternatives: Faking AI output with heuristics (prohibited by constitution and owner).
- Consequences: Honest, resilient UX offline/unkeyed and ready to enable Gemini instantaneously when a compliant key is added.
- Related requirements: `FR-003`, `FR-004`, `NFR-002`, `SEC-005`.

## ADR-005 — External AI Disabled by Default
- Date: 2026-11-29
- Status: ACCEPTED
- Context: Candidate documents can contain PII and are untrusted prompt-injection inputs.
- Decision: Gemini external analysis remains unavailable unless a server operator explicitly sets `AI_EXTERNAL_ANALYSIS=true` and provides `GEMINI_API_KEY`. The current implementation also withholds raw document text and candidate identity from the provider; API-key authentication uses the provider header field supported by the adapter.
- Consequences: Accurate AI-unavailable behavior is the default. External analysis is not required for deterministic or human review workflows.

## ADR-004 — Public Transparency Dashboard + Clearly Labeled Demo Mode
- Date: 2026-11-29
- Status: ACCEPTED (consistent with approved M1 vertical-slice plan)
- Context: Judging requires a public URL without login while OfferTrust enforces strict RBAC and confidentiality.
- Decision: Keep the Landing Page, anonymized Transparency Dashboard, and offer-code validity check public without login; provide clearly badged `"Demo Data — Non-Production"` synthetic accounts for quick judge evaluation alongside real registration.
- Alternatives: Login-only app (blocks unauthenticated judging).
- Consequences: Judges can test every portal immediately with zero real PII risk.
- Related requirements: `FR-007`, `NFR-001`, `SEC-006`.
