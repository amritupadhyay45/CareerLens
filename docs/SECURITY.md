# Security notes

What CareerLens defends against, how, and what it does not cover. Each control below has
an automated test (backend `tests/test_auth_security.py`, `tests/test_security_config.py`,
and the e2e `security.spec.ts`).

## Threats and controls

| Threat | Control |
| --- | --- |
| Password guessing | bcrypt hashing; per-address, per-account and per-account-and-address limits on login with `Retry-After`; wrong passwords on account deletion count as failed logins |
| Account enumeration | Identical error for unknown email and wrong password; unknown emails still spend a bcrypt check so response time does not leak existence. Registration still reports a duplicate email (needed for a usable sign-up form); it is rate limited |
| Token forgery | Algorithm pinned to HS256 (an `alg: none` or other-algorithm token is rejected); `exp` and `sub` are required, so a token without an expiry is invalid; wrong key, tampered, expired and non-UUID subjects are rejected |
| Silent password truncation | bcrypt reads 72 bytes. The API rejects longer passwords by byte length and never truncates when verifying |
| Weak production secrets | The app refuses to start in `ENVIRONMENT=production` with a short, low-entropy or placeholder `SECRET_KEY`, a `*` CORS origin or an http origin |
| Cross-user data access | Every query is scoped to the signed-in user; other users get 404, not 403, so ids cannot be probed |
| Stored XSS | React renders text, never HTML; AI output goes through a formatter that builds elements; job links accept only absolute `http(s)` URLs (server and client) and open with `rel="noopener noreferrer"` |
| Malicious uploads | Content type, `%PDF-` magic bytes, 5 MB cap while reading, 20-page cap, server-generated file names, files stored outside the web root; rejected files are not kept |
| Oversized requests | Requests declaring a body over 6 MB are rejected with 413 before the body is read |
| Abuse of expensive endpoints | Per-user hourly limits on uploads, analyses, chat messages and optimizer runs |
| Prompt injection | Resume and job text are passed as delimited untrusted data; the model never computes scores; every claim in the optimizer is verified against the resume server-side |
| Clickjacking, MIME sniffing, caching of private data | `X-Frame-Options: DENY`, `nosniff`, strict CSP, `Cache-Control: no-store`, HSTS in production |
| Browser cross-origin abuse | CORS limited to configured origins, explicit methods and headers |
| Vulnerable dependencies | `pip-audit` and `npm audit`; see below |

## Dependency audit

Run on 2026-12-23. The original pins were stale: 9 Python packages had known advisories,
including the request-handling stack (Starlette), the PDF parser (pypdf, 104 advisories),
PyJWT and python-multipart. All were upgraded and the full test suites re-run.
`transformers` and `sentence-transformers` jumped a major version, so embeddings were
compared before and after (largest difference 2e-16), keeping stored vectors valid.

Remaining: `pillow` 13.0.0, one advisory with no fixed release, reached only through
`fpdf2` and `sentence-transformers`. CareerLens never opens or generates images, so the
vulnerable code is not reachable. Revisit when a fix is published. The frontend has no
known vulnerabilities (`npm audit`).

## Known limits

- **Rate limits are per process.** With several workers or instances each counts separately.
  A shared store such as Redis would be needed for exact limits. Behind a proxy set
  `TRUST_PROXY_HEADERS=true` only if exactly one trusted proxy sets `X-Forwarded-For`.
- **Targeted lockout.** The per-account limit across all addresses (20 failures per hour) stops
  a distributed guess, but also lets someone deliberately lock a known account out of logging
  in for up to an hour. That trade-off is accepted for a small app.
- **Access tokens live in `localStorage`.** Any script running on the page could read them, so
  an XSS bug would expose sessions. httpOnly cookies with CSRF protection are the stricter
  alternative. Tokens last 24 hours and there is no server-side revocation list.
- **No email verification or password reset.** Anyone can register an address they do not own.
- **No multi-factor authentication.**
- **Uploaded PDFs are parsed in the API process.** There is a size and page limit, but no
  sandbox or per-file parsing timeout.
- **A request body without a `Content-Length` header** (chunked) is not stopped by the size
  middleware; the upload route separately caps what it reads.
- **Security headers on the frontend depend on how it is hosted.** The Docker image
  (`frontend/nginx/default.conf.template`) sends a Content-Security-Policy, `X-Frame-Options`,
  `nosniff`, `Referrer-Policy` and `Permissions-Policy`. The policy allows inline styles only as
  attributes (`style-src-attr`), because Recharts and React set them. If the static files are
  served some other way (for example Vercel), the same headers must be configured there.
  There is no HSTS on the nginx image because it serves plain http; terminate TLS in front of it
  and send HSTS there.
- **The compose stack is for local use.** It defaults to `ENVIRONMENT=development` with a fixed
  demo `SECRET_KEY`, so it must not be exposed to the internet as it is. Set `ENVIRONMENT=production`,
  a generated `SECRET_KEY` and https `CORS_ORIGINS` first; the backend refuses to start otherwise.
- **Passwords are checked for length only**, not against lists of breached passwords.

## Reporting

This is a portfolio project. Report problems by opening an issue on the repository.
