# ADR 0006 — Loopback security hardening

Status: accepted (2026-12-04).

## Context
The app has access to private events and can update Calendar descriptions.
Its React UI and FastAPI backend run locally, not as an authenticated SaaS.

## Decision
- Only localhost/127.0.0.1 Host names are trusted, plus testserver for tests.
- Unsafe JSON API requests require a custom header; Origin and cross-site
  Fetch Metadata requests are checked and permissive CORS is not enabled.
- CSP, frame denial, no-sniff, no-referrer and no-store response headers.
- OAuth consent keeps state in a signed session and uses PKCE.
- Store tokens and goals/sync state with atomic mode-0600 file replacement.
- Remote font imports are removed; run the backend with --no-access-log.
- Keep all network listeners bound to loopback; no public authentication added.

## Consequences
Normal local React requests work with the new header. External websites
cannot submit privileged browser writes by simple HTML forms. Existing
CLI tools that POST JSON must include X-Tool-Calendar-Request: 1.
Local processes under the same operating-system account are still trusted.
No live Google account is accessed by automated tests.
