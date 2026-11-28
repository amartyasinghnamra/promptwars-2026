# Deployment and release rule

First determine whether the project is static or needs server-side functionality.

## GitHub Pages
Suitable for static HTML/CSS/JS and static frontend build output. It does not host persistent backend processes, database servers, private API keys or arbitrary server code.

If static:
- configure GitHub Actions to build and deploy;
- use least-privilege workflow permissions;
- avoid secrets in frontend build artifacts;
- verify base paths, routing, assets and HTTPS;
- open the public URL in a fresh/private browser session;
- test the primary user journey on the deployed site.

If backend/server-side secrets are required:
- deploy backend separately to an appropriate service;
- keep credentials in its server-side secret store;
- restrict CORS, rate limits and access;
- document service dependencies and costs/limits;
- Pages may host the frontend only.

Never claim deployment success based solely on a local build or a workflow trigger. Verify the workflow result and actual public URL. Record deployment commit, timestamp, URL and smoke-test evidence in `PROJECT_PROGRESS.md`. Preserve a known-good release and rollback procedure.
