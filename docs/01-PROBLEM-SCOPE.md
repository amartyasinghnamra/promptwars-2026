# Problem and Scope — OfferTrust

Official brief: [PromptWars_2026_Problem_Statement_OfferTrust.pdf](PromptWars_2026_Problem_Statement_OfferTrust.pdf)

## Problem statement
Candidates frequently receive multiple job offers while HR professionals and placement teams lack a centralized, trustworthy mechanism to verify whether an offer letter is authentic or whether a candidate holds competing verified offers. This enables forged offer letters, inflated salary claims, undisclosed duplicate offers, and opaque recruitment practices without accountability.

## Target users
1. **Candidates / Students:** Register, upload received offer letters, track offer lifecycle (`Offered`, `Accepted`, `Declined`, `Withdrawn`, `Joined`), compare verified compensation, receive notifications, and control HR visibility via explicit consent.
2. **HR Professionals & Companies:** Register and undergo organization verification, issue cryptographically verifiable official offer letters, verify candidate-submitted letters, check competing-offer existence and authorized compensation (subject to candidate consent), and update offer status.
3. **Placement Coordinators & Platform Admins:** Verify participating companies/HR accounts, review fraud reports and evidence before any blacklisting, handle appeals with recorded decisions, and monitor anonymized placement analytics.
4. **Public Visitors / Hackathon Judges:** View the landing page, anonymized **Transparency Dashboard**, and clearly labeled demo workflows without a login wall.

## User pain / context
- HR teams cannot distinguish authentic offer letters from doctored PDFs/images or fabricated CTC claims.
- Candidates lack a single verified record to compare fixed/variable/CTC breakdowns and safeguard privacy around competing offers.
- Placement cells and recruiters lack an evidence-backed fraud reporting and appeals system that prevents unreviewed blacklisting.

## Desired outcome
A secure, stateless, full-stack web application (**OfferTrust**) built with **Next.js + TypeScript + Tailwind CSS** and **Python + FastAPI** on **Vercel**, backed by **Managed PostgreSQL** and **Vercel Private Blob**, delivering complete offer verification, consent-gated compensation sharing, anonymized transparency analytics, and human-reviewed fraud/blacklist governance.

## Goals
- Deliver a complete end-to-end offer verification vertical slice early and deploy publicly before `2026-11-29 17:00 IST`.
- Enforce strict server-side RBAC, candidate consent, CSRF/session security, and server-authorized private document access.
- Separate deterministic integrity checks from the server-side Gemini AI adapter; show an explicit **AI-unavailable** state when no API key is configured, and never send real candidate PII to an unreviewed free-tier AI service.
- Ensure every fraud/blacklist decision is evidence-backed and human-reviewed, with a working appeal path.

## Non-goals
- Native mobile apps (deliver responsive Next.js web app).
- Paid services or paid tiers without explicit owner approval (design for free/hobby tiers first).
- Automated AI blacklisting without Admin evidence review.
- Public blockchain mainnet integration (use server-side HMAC-SHA256 verification proofs + hash-chained audit table in PostgreSQL).
- Real external email/SMS delivery (use in-app notifications + audit trail for MVP).

## Constraints and assumptions
- **CON-001 (Deadline):** Hard Hack2Skill submission deadline `2026-11-29 17:00 IST` (public GitHub repo + public working URL without login).
- **CON-002 (Approved Architecture):**
  - Frontend: Next.js + TypeScript + Tailwind CSS.
  - Backend: Python + FastAPI deployed on Vercel Python runtime (evaluate Vercel Services routing, retain single-project fallback), **stateless** handlers (no process-memory sessions or local filesystem persistence).
  - Persistence: Managed PostgreSQL (Neon or Supabase) + Vercel Private Blob for sensitive documents.
  - AI: Server-side Gemini API adapter only (currently **no API key** available -> explicit AI-unavailable state).
- **CON-003 (Local Tooling Gap):** `Python 3.14.4` and `git 2.53.0` are installed, while `node`, `npm`/`pnpm`, `pip`/`pip3`/`uv`, and `vercel` CLI are not currently in `PATH`. Must be installed/resolved (with user approval) before local build/dev testing.
- **ASSUMPTION-001:** Judges can inspect the public Transparency Dashboard without login and use clearly labeled `"Demo Data — Non-Production"` accounts (or register fresh accounts) to test Candidate, HR, and Admin portals.
- **OPEN QUESTION-001:** Confirm PostgreSQL provider choice (**Neon** vs. **Supabase**), Vercel account/team setup, and whether Vercel Services is available on the target Vercel plan vs. single-project `vercel.json` routing.

## Judging criteria
1. Problem understanding and idea
2. Functionality and working implementation
3. AI tools and technology stack
4. Features and innovation
5. Overall implementation and execution

## MVP boundary
1. Public visitor views OfferTrust landing + anonymized **Transparency Dashboard** (PostgreSQL aggregates, zero PII).
2. Verified HR issues official offer -> unique `OFR` ID + `HMAC-SHA256` signature + `SHA-256` hash.
3. Candidate uploads offer letter -> validated & stored in **Vercel Private Blob** (server-authorized access only) -> deterministic verifier checks duplicate/hash/CTC math, while Gemini adapter runs if enabled (or displays explicit AI-unavailable state).
4. Candidate updates offer status & sets HR consent -> HR competing-offer check strictly enforces consent on server.
5. User files fraud report -> Admin reviews evidence, decides dismissal or documented blacklist -> blacklisted party can file an appeal.
