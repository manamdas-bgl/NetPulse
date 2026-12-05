# NetPulse Security Assessment - Iteration 9

## Scope

FastAPI backend, SQLAlchemy/SQLite persistence, React frontend, authentication, authorization,
validation, logging, CORS, secrets, and error handling.

## Findings

| Area | Classification | Result |
| --- | --- | --- |
| Authentication | Missing in earlier iterations; now confirmed protected | Argon2 password verification and expiring HS256 JWT access tokens |
| Authorization | Missing in earlier iterations; now confirmed protected | Database-backed active-user lookup; Admin and Viewer RBAC |
| Validation | Already protected and reviewed | Pydantic schemas validate device and login input |
| SQL queries | Already protected | SQLAlchemy predicates and parameters; no raw SQL interpolation |
| XSS | Already protected | React text rendering and no unsafe HTML |
| Error handling | Requires review; improved | Generic login/token errors; domain 404/409 responses; no credential details |
| Secrets | Requires review; local implementation | JWT and demo passwords are read from ignored `.env`; no secret fallback |
| Logging | Already protected | Top-level sensitive-field redaction and no token/password request logging |
| CORS | Missing in earlier iterations; now confirmed protected | Restricted to localhost and 127.0.0.1 on port 5173 |

## Controls

- Passwords use Argon2; password hashes are not returned by API schemas or logged.
- Unknown usernames use dummy Argon2 verification to reduce account enumeration.
- JWTs require `sub`, `iat`, and `exp`, use fixed HS256 validation, and expire in 30 minutes.
- Deleted or inactive users are rejected and current database role controls authorization.
- Read routes require a valid token. Device registration and status updates require Admin.
- Security headers set `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and
  `Referrer-Policy: strict-origin-when-cross-origin`.
- The React JWT and profile remain in memory only; logout and refresh behavior do not persist a token.

## Known Limitations

This lab remains local HTTP and does not include MFA, refresh tokens, server-side revocation,
password reset, or production rate limiting. HTTPS and production secret management remain required.
