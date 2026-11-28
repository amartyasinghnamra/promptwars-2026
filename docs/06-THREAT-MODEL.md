# Threat Model

## Assets
TBD

## Actors and trust boundaries
TBD

## Entry points
TBD

## Threat register
| ID | Threat/abuse case | Likelihood | Impact | Mitigation | Residual risk |
|---|---|---|---|---|---|
| TH-001 | Prompt injection or unsafe model output | TBD | TBD | Treat output as untrusted; validate and render safely | TBD |
| TH-002 | API secret exposure | Medium | High | Server-side secret storage; inspect build output | Low if verified |

## Relevant security areas
Consider access control, injection, XSS, CSRF, SSRF, file handling, rate limiting, dependency/supply-chain risks and privacy as applicable.

## Verification evidence
Record actual checks and remaining limitations.
