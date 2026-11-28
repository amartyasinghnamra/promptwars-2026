# Security and privacy rule

Threat-model features according to their risk. Treat user input, uploaded files, external data and model output as untrusted.

## Secrets
- Never hardcode API keys, passwords, tokens or private keys.
- Anything delivered to browser JavaScript is public. Do not put private credentials in frontend bundles or GitHub Pages.
- Use server-side environment variables or secret managers for server credentials.
- Commit `.env.example` with placeholders only; ignore real `.env` files.
- If a secret leaks, notify the human, revoke/rotate it immediately and inspect Git history/logs. Deleting it from the latest tree does not neutralize exposure.

## Application controls
- Validate and constrain input on the server.
- Enforce authorization server-side for every protected operation.
- Use parameterized database access or safe ORM APIs.
- Use maintained authentication, password hashing and cryptographic libraries; never invent security algorithms.
- Apply protections against relevant XSS, CSRF, injection, SSRF, path traversal, insecure uploads, open redirects, broken access control and abuse/rate-limit attacks.
- Render model-generated text safely. Validate structured model output. Never execute model output as code or HTML.
- Minimize personal data and document retention/deletion behavior.
- Use HTTPS in production and appropriate security headers where supported.
- Avoid logging secrets, credentials, sensitive prompts or unnecessary personal data.

## Dependencies
- Add only necessary, reputable, maintained dependencies.
- Review licenses, maintenance, transitive dependencies and known vulnerabilities.
- Use ecosystem lockfiles and supported audit tools.
- Do not blindly pipe remote scripts into a root shell.
- Record residual risks. A clean scanner report is not proof of security.

For meaningful features, record assets, actors, entry points, trust boundaries, abuse cases, likelihood, impact, mitigations and residual risks in `docs/06-THREAT-MODEL.md`.
