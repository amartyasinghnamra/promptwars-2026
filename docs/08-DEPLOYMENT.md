# Deployment and Operations

## Hosting decision
Explain whether the project is static or requires server-side services.

## GitHub Pages suitability
Pages hosts static assets only. It cannot run a private backend, database server or hold private API keys.

## Build and deployment
Document actual GitHub Actions workflow, permissions, build command and artifact path.

## Configuration and secrets
Document variable names, not secret values. Keep private credentials in server-side hosting secrets.

## Public verification
- URL:
- Workflow run:
- Commit:
- Date/time:
- Fresh-session smoke test:
- Core user journey result:

## Rollback
Identify known-good commit/tag and exact safe rollback steps. Prefer revert commits for shared history.

## Operations and limitations
Document quotas, external service dependencies, rate limits and failure behavior.
