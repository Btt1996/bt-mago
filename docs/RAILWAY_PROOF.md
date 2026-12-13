# MAGO Railway proof — phone-only runbook

**Status: local preparation only. Nobody has signed up, deployed, pushed this
commit, entered a key, or called a live model for this proof.** Railway is a
single-tester experiment, not a public beta and not production assurance.

The shape is two services and one public origin:

```text
phone browser
  -> https://<web domain>/            Next.js (public)
  -> https://<web domain>/api/*       Next.js route-handler proxy
       -> http://<api private domain>:8000   FastAPI (private, 1 replica)
            -> /app/data/mago.sqlite3        SQLite on the one volume
```

The browser never learns the API address. `MAGO_API_INTERNAL_URL` is read only
by the Next.js server at request runtime; there is no `NEXT_PUBLIC_API_URL`.
A route handler is used instead of Next rewrites because the Next 14.2.5
rewrite proxy timeout is unsuitable for SSE, and the handler can stream the
body, preserve each `Set-Cookie`, cap request bodies at 128 KB, and fail
closed when production configuration is missing.

## Before Ahmed starts

1. **This code must reach GitHub first, by a separate explicit decision.**
   The proof commit is local and unpushed. Railway cannot deploy it until the
   chosen branch on GitHub contains it.
2. **Ahmed creates the Railway account himself.** Tunisia eligibility and a
   card-free signup were not positively confirmed in the hosting check. If
   Railway asks for a card, payment, or verification Ahmed does not want to
   give, stop; do not work around it.
3. Deploy **without a Gemini key first**. The demo provider proves routing,
   cookies, streaming and persistence without risking a key or quota.
4. Treat trial data as disposable. The hosting check found a 30-day one-time
   $5 trial, services that sleep after roughly 5–10 minutes without outbound
   traffic, possible first-request 502s, and trial volumes deleted 30 days
   after credit expiration. Credit exhaustion can stop the services until the
   next cycle. Limited trial outbound access also means Gemini HTTPS must be
   proved, not assumed.

No `railway.toml` or `railway.json` is provided. Railway's official docs say
Config as Code is deprecated, new services cannot opt into it, and existing
files stop being read on 2027-01-01; its replacement is CLI-managed
Infrastructure as Code, which is not a phone-only path:
<https://docs.railway.com/infrastructure-as-code>. Enter the settings below in
the dashboard instead.

## Exact dashboard settings

Name the services exactly `web` and `api`; reference variables depend on the
names. Use the same GitHub repository and the branch containing this proof for
both. If an automatic first deployment starts before the variables and volume
exist and fails, that is expected — finish the settings, then redeploy.

### `api` service (private)

| Setting | Value |
|---|---|
| Root directory | repository root (`/` or blank, as the dashboard shows it) |
| Builder | Dockerfile |
| Dockerfile path | `apps/api/Dockerfile` |
| Public networking / domain | **none** |
| Private networking | enabled |
| Replicas | `1` |
| Volume | one volume mounted at `/app/data` |
| Healthcheck path | `/readyz` |
| Sleep/serverless | on, if the dashboard offers the toggle |
| Start command | leave empty; the image runs `python -m app.serve` |

The API must build from the repository root because its image includes the
same corpus gate and lexicon as local development. One replica and one uvicorn
worker are mandatory for SQLite WAL on one volume.

Variables on `api`:

```text
PORT=8000
MAGO_ENV=production
MAGO_DB_PATH=/app/data/mago.sqlite3
MAGO_CORS_ORIGINS=https://${{web.RAILWAY_PUBLIC_DOMAIN}}
```

Do not set `GEMINI_API_KEY` during the first demo deployment.

**Verify the reference, do not trust this page blindly.** Use the dashboard's
variable-reference autocomplete and inspect the resolved preview. It must be
exactly one origin such as `https://something.up.railway.app`: `https`, the
web host, no path and **no trailing slash**. If the syntax, service name or
resolved value is different, use the manual fallback: copy the generated web
domain and set `MAGO_CORS_ORIGINS=https://<that exact host>`. Production
startup deliberately refuses missing, wildcard, localhost, plain-http or
path-bearing origins. If the web domain later changes, update this variable or
chat/session mutations will correctly return 403.

### `web` service (the only public service)

| Setting | Value |
|---|---|
| Root directory | `apps/web` |
| Builder | Dockerfile |
| Dockerfile path | `Dockerfile` |
| Public networking | generate one Railway domain |
| Private networking | enabled |
| Replicas | `1` |
| Volume | none |
| Healthcheck path | `/` |
| Sleep/serverless | on, if the dashboard offers the toggle |
| Start command | leave empty; the standalone image runs `node server.js` |

Leave `PORT` unset so the standalone server honours Railway's injected port.
Only if the dashboard demands a target port it cannot detect, set `PORT=3000`
on `web` and use target port `3000` consistently.

Variable on `web`:

```text
MAGO_API_INTERNAL_URL=http://${{api.RAILWAY_PRIVATE_DOMAIN}}:8000
```

Again, verify the reference with dashboard autocomplete and inspect the
resolved preview: plain `http` is correct only on Railway's private network,
the host must be the `api` private domain, and the port must be `8000`. There
is no public fallback. Production web returns a clean 500 for `/api/*` if this
variable is missing or malformed.

No provider key, database path or CORS variable belongs on `web`.

## Suggested phone sequence

1. Create the project and both services, named `web` and `api`, from the same
   repository and branch.
2. Set root directories, Dockerfile paths, one replica each, and private
   networking. Attach the volume to `api` at `/app/data` before relying on any
   data. Do not give `api` a public domain.
3. Generate the `web` public domain.
4. Enter the variables above, checking both resolved references. Use the
   manual exact web origin on `api` if the public-domain reference is not
   exactly right.
5. Redeploy `api`, wait for `/readyz` to pass, then redeploy `web`.
6. Open only the web domain on the phone. Confirm the page says the provider
   is `demo`, send a message, watch it stream, reload, and confirm the same
   conversation is still there.
7. Redeploy or restart `api` once and confirm the conversation survives. That
   is the first real volume test; local restart persistence does not prove
   Railway mounted the volume where expected.
8. Leave it idle long enough to sleep. The first health request is retried
   while the API wakes; a mutation can still receive a clean 502 saying the
   assistant is waking up. Press send again yourself. Chat, conversation
   creation, rewind and session creation are never blindly replayed by the
   proxy — session creation is not idempotent, because a request that did
   arrive can mint a session and consume the session-create limit.
9. Check memory and credit use in the dashboard before calling the proof
   viable. Two awake 0.5 GB services can consume the $5 usage credit; sleep
   is part of the design, so do not add uptime pingers or polling.

## Adding Gemini later

Only after the demo proof passes:

1. Ahmed creates or chooses the Google AI Studio key himself.
2. Ahmed pastes it himself as a **sealed** `GEMINI_API_KEY` variable on `api`
   only. Never put it on `web`, in the repo, in chat, in a build argument or
   in logs. The images build without it.
3. Redeploy `api`, send one short message, and confirm one live reply and the
   provider name. Trial outbound access is unproven until this works.
4. Watch quota and credit. Persistent per-session and global SQLite quotas
   still apply. Rotation is: create a new key, replace the sealed API
   variable, redeploy, verify one reply, then revoke the old key.

## Single-tester limit: client IPs collapse

The proxy does **not** forward `X-Forwarded-For`, and the API trusts no proxy
IP headers. An unverifiable forwarded header is spoofable, and private IPs are
not a stable allowlist. Therefore FastAPI sees the Next.js proxy as the client
for every browser: its in-memory per-IP rate buckets are shared by everyone
and reset on restart. That is acceptable for Ahmed testing alone. Persistent
per-session and global SQLite quotas remain in force. A multi-user beta needs
a verified client-IP channel first; do not fix this by blindly trusting
forwarded headers.

## Backup and restore, honestly

The API image contains stdlib scripts using SQLite's online backup API and
`PRAGMA integrity_check`:

```bash
python scripts/backup_db.py --out /app/data/backup-YYYY-MM-DD.sqlite3
python scripts/restore_db.py \
  --backup /app/data/backup-YYYY-MM-DD.sqlite3 \
  --out /app/data/mago-restored-YYYY-MM-DD.sqlite3
```

Both refuse an existing destination. There is deliberately **no overwrite
flag**: backup never destroys an earlier backup, and restore only creates a
new file, never touches a live database or its WAL/SHM sidecars, and never
swaps files in place. To put a restored copy into service, stop the API,
point `MAGO_DB_PATH` at the restored filename (preferred, because the old
database remains untouched), start the API, check `/readyz`, and read a known
conversation back.

A backup left on the same Railway volume is not an external backup. The file
is unencrypted and contains transcripts: **encrypt it yourself before external
storage and keep the encryption key separate**. Executing these scripts and
downloading a volume file may require Railway CLI or shell access rather than
the phone dashboard; verify the current dashboard/CLI route when needed. Until
an encrypted copy exists off Railway and a restore has been read back, trial
data must be treated as disposable.

## What was proved locally on 2026-12-12

- API suite, gate regression, scorer/gate unit tests, TypeScript and the
  Next.js production build passed; exact counts are in the commit report.
- Real FastAPI plus the Next.js standalone server, demo provider and a
  throwaway SQLite database: page and dedicated health through the web origin,
  foreign-Origin 403, HttpOnly `Path=/api` cookie, CSRF 403, 128 KB body cap,
  conversation creation, and SSE whose first chunk arrived well before the end
  despite `Accept-Encoding: gzip`.
- The same session and conversation survived an API restart. A backup and a
  restore to a new file passed `integrity_check`, existing destinations were
  refused, and the restored file served the known session through the web
  origin.
- Headless Chromium loaded the page and rendered `Provider: demo` through the
  proxy. This was a page-load check, not a full phone interaction test.
- Production API startup failed without exact origins; with an exact HTTPS
  origin its cookie was `Secure; HttpOnly; Path=/api; SameSite=lax`.
  Production web failed closed without `MAGO_API_INTERNAL_URL`. A down API
  produced clean JSON 502s.
- Measured bind behaviour: plain `uvicorn --host ::` was IPv6-only locally
  (`[::1]` answered, `127.0.0.1` refused), so `app/serve.py` binds `::` with
  `IPV6_V6ONLY` cleared and an IPv4 fallback. Both families answered locally.

## Not proved

- **Docker images were not built in the sandbox: Docker is absent.**
  `.github/workflows/docker-proof.yml` is a local, unrun workflow file that
  builds both images, runs the one-origin compose stack, restarts the API on
  the same volume, and exercises backup/restore once the code is on GitHub.
- Railway signup, Tunisia/card eligibility, dashboard labels, reference
  variable syntax, private DNS, volume ownership, sleep timing, cold-start
  behaviour, memory, credit burn, Gemini egress and live SSE buffering are all
  unproven until Ahmed's own deployment.
- The API image runs as root for this proof because Railway volumes are
  root-mounted and non-root volume writes are unproven here. The web image is
  non-root. Do not claim the API is hardened.
- Next compression is off to protect SSE in the proof; page assets are larger
  on the wire. Revisit only with a live unbuffered-streaming test.
- No public beta, multi-user rate limiting, external backup automation,
  encryption, or data-retention promise is made by this runbook.
