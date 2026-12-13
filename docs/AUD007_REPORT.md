# MAGO AUD-007 local implementation report — 2026-12-11

Local branch `mission6-aud007-sessions`, from `5d4b38f`. No push, merge,
deployment, training, acceptance/sealed work, external model call,
account creation, or spending.

## Decision and topology

Server-issued anonymous sessions, not full accounts. The session credential
is a 256-bit opaque token in an `HttpOnly`, `Path=/api`, `SameSite=Lax`
cookie. `Secure` is automatic when `MAGO_ENV=production` (or explicit with
`MAGO_COOKIE_SECURE=1`); `SameSite=None` always forces `Secure`. SQLite holds
only the token's SHA-256 hash. Browser JavaScript never sees the token; it
receives a derived CSRF token, kept in memory, and sends `X-CSRF-Token` on
mutations. Credentialed CORS uses exact configured origins, ignores `*`, and
mutations with a disallowed `Origin` are refused.

This works for the local topology (`localhost:3000` to `localhost:8000`, which
is same-site) and for production only when web and API are same-site (for
example subdomains of one registrable domain) or the API is reverse-proxied
under the web origin. The older deployment sketch's default Cloudflare Pages
plus Fly domains would be cross-site; third-party cookies are unreliable and
that topology is **not** production proof. A bearer token in `localStorage`
was rejected because XSS would expose the credential directly.

## Guarantees in local code

- `POST /api/session` resumes a valid session or mints a new one; new-session
  creation is IP-limited. `DELETE /api/session` revokes it and clears the
  cookie. Malformed, expired, and revoked tokens get 401.
- Default expiry is 30 days. Expired anonymous identities are deleted during
  cleanup/session creation, cascading to their conversations and quotas,
  rather than retaining inaccessible transcripts indefinitely.
- Health and models remain public. Every conversation, rewind, chat, and
  stream endpoint requires a session; mutations also require CSRF.
- Ownership is in SQLite queries, not just endpoint checks. Foreign and
  guessed conversation ids both return the same 404 body. Lists contain only
  the caller's conversations. Deleting an unknown/foreign id is now 404,
  not the old false 200.
- SQLite (stdlib, WAL, foreign keys, busy timeout, immediate write
  transactions, schema version 1) persists sessions, titles, messages,
  per-session quotas, and global usage counters across process restart.
  Runtime databases are git-ignored. Raw tokens and raw IPs are not persisted.
- Attestation behaviour and chat/SSE response shapes are preserved. The
  unavoidable contract change is authentication: clients must bootstrap a
  session, include cookies, and send CSRF on mutations. The Next.js client
  does this centrally and retries once after a 401 with a new anonymous
  session; old conversation ids then follow its disclosed context-loss path.
- Legacy in-memory conversations are not imported. They had no safe owner.

## Quota defaults

Fixed epoch windows, all configurable:

| Limit | Default |
|---|---:|
| Per-IP API mutations/chat | 20/minute, in memory |
| New sessions per IP | 20/hour, in memory |
| Provider chat/stream attempts per session | 100/day, persistent |
| Deterministic gate replies per session | 300/day, persistent |
| Conversation creations per session | 50/day, persistent |
| Provider budget alarm | 1,000 attempts/provider window |

Provider attempts count before the upstream call, including failures, so a
failing provider cannot be hammered for free. Deterministic gate replies do
not spend provider quota but have their own abuse quota. Quotas needed for a
new conversation plus a reply are consumed atomically. The budget alarm logs
once per window with counts only: no message content, token, session id, or
IP. It is a log hook, not an external alert service.

Configuration: `MAGO_DB_PATH`, `MAGO_SESSION_TTL_SECONDS`,
`MAGO_SESSION_CREATE_PER_HOUR`, `MAGO_RATE_LIMIT_PER_MIN`,
`MAGO_PROVIDER_QUOTA_LIMIT`, `MAGO_PROVIDER_QUOTA_WINDOW_SECONDS`,
`MAGO_GATE_QUOTA_LIMIT`, `MAGO_GATE_QUOTA_WINDOW_SECONDS`,
`MAGO_CONVERSATION_QUOTA_LIMIT`, `MAGO_CONVERSATION_QUOTA_WINDOW_SECONDS`,
`MAGO_PROVIDER_BUDGET_ALARM`, `MAGO_CORS_ORIGINS`, `MAGO_ENV`,
`MAGO_COOKIE_SECURE`, and `MAGO_COOKIE_SAMESITE`. See `.env.example`.

## Verification

- Full API suite: **100 passed** (90 existing through real authenticated
  fixtures plus 10 AUD-007 adversarial tests).
- AUD-007 tests cover unauthenticated protected endpoints, HttpOnly cookie
  and raw-token absence from DB/WAL, CSRF/origin, cross-session
  list/read/delete/rewind/chat/stream and guessed ids, malformed/expired/
  revoked tokens, restart persistence, stream history, provider/gate/
  conversation quotas and window reset, session-creation limit, and
  concurrent appends/quota transactions.
- Gate regression: **383/383 passed**. Gate unit tests: **23 passed**.
- Next.js production build and type check: **passed**.
- Packaged `/app/app` + `/app/corpus` + `/app/data` layout simulation:
  **passed**. Docker itself was unavailable and was not run.
- One pre-existing Starlette TestClient deprecation warning remains.

## Limits and production blockers

This closes AUD-007 in local code, not in production.

- Anonymous sessions have no recovery, cross-device history, or account
  controls. Clearing cookies, expiry, or logout makes server history
  unreachable; expired data is then cleaned up.
- SQLite is single-instance storage. Run exactly one API instance/worker with
  a persistent volume and backups. Multi-instance deployment needs shared
  Postgres/equivalent and shared IP rate limiting first.
- Per-IP limits are per-process memory and reset on restart. A reverse proxy
  must preserve the real client IP safely; do not blindly trust forwarded
  headers from the public internet.
- Production still needs same-site domains or a reverse proxy, TLS, exact
  CORS origins, `MAGO_ENV=production`, persistent volume/backup/restore proof,
  log monitoring for the budget alarm, privacy/retention copy matching this
  behaviour, and a real browser/deployment test.
- Cookie auth reduces credential theft through XSS but does not make XSS
  harmless: script on the trusted page could still act during the session.
- Acceptance proof, native-speaker review, merge/push/deployment, and
  training remain separate Ahmed decisions.

## Migration and rollback

There is no safe legacy data migration. Deploying this code starts an empty
SQLite database at `MAGO_DB_PATH`; browser transcripts remain local, while
old server ids 404 once and are recreated with disclosed context loss.
Rollback is returning to the previous commit, but that reopens AUD-007 and
cannot read the SQLite conversations, so it is an emergency code rollback,
not a data-preserving downgrade. Back up the SQLite file (with WAL checkpoint
or SQLite backup tooling) before any production change.
