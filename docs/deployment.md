# MAGO GPT — Deployment Preparation

> **Superseded for the current hosting proof (2026-12-12):** see
> `docs/RAILWAY_PROOF.md`. The browser now calls relative `/api/*` on one
> Next.js origin and the server-only `MAGO_API_INTERNAL_URL` points at
> FastAPI; `NEXT_PUBLIC_API_URL` no longer exists, SQLite sessions exist, and
> the API honours `PORT`. The document below is kept as the dated 2026-12-06
> preparation record and must not be used as current deployment instructions.

**Status: PREPARATION ONLY — nothing in this document has been deployed, and
nothing here authorises a deployment.** Prepared 2026-12-06 (Mission 4, Phase 6)
against the code as it exists on the current branch. Every claim about the code
below was verified by reading/grepping the source (`apps/api/app/`,
`apps/web/app/`), not by copying README/BUILD_REPORT claims. Where this document
proposes something that does **not** exist in the code, it is marked
**[PROPOSED]**.

**Current production verdict (from `AUDIT_REPORT.md` §5, unchanged by this
document): NOT READY for public users.** The blockers are the open half of
AUD-007 (authentication / conversation ownership / quota monitoring), AUD-020
(privacy), persistent storage, and a real deployment pass. This document is the
plan for closing them — it does not close any of them.

**Alignment with existing docs:** `docs/architecture.md` (provider selection,
in-memory store, `DATABASE_URL` ignored), `docs/model-strategy.md` (Gemini free
tier is the live brain; HF inference is not free), and `docs/roadmap.md` M5
(HF Spaces / Render / Cloudflare Pages free tiers) all agree with this document.
Overlaps and stale points in those docs are listed in §11 instead of silently
contradicted.

---

## 1. Target architecture (free tier)

### 1.1 The one distinction that drives everything

**Hosting ≠ inference.** No free hosting tier in this plan provides the model.
The model is, and stays, **Gemini via the Google AI Studio free tier**, reached
by the API server over HTTPS with `GEMINI_API_KEY` (see §3). This follows the
verified correction in `docs/model-strategy.md` and `.env.example`:

- **Hugging Face Inference Providers is no longer free** — free HF accounts get
  zero inference credits (HTTP 402 until credits are bought). HF may still be
  used as a *host* (Spaces) and as a model/dataset *hub*; it must not be
  budgeted as free inference.
- The `huggingface` provider in the code additionally points at the retired
  `api-inference.huggingface.co` endpoint (AUD-013) — do not plan a launch on it.

### 1.2 Options considered

**Web — `apps/web` (Next.js 14, App Router; the only page is a client
component, `apps/web/app/page.tsx`)**

| Option | Fit | Constraints (honest) |
|---|---|---|
| **Cloudflare Pages** | Recommended — see §1.3 | Next.js on Pages is not a plain static upload: it needs the Cloudflare Next.js adapter/build path, or a static export. The app is a single `'use client'` page with no server components, API routes or server data-fetching in source, so a static export is *plausible* — but `next.config.js` is currently empty (`module.exports = {}`), no export/adapter config exists, and **this has not been built or tested**. Treat "make the web build work on Pages" as a real task, not a given. `NEXT_PUBLIC_API_URL` is inlined at build time (AUD-023) — the production API URL must be present at build, not set afterwards. |
| HF Spaces (static) | Viable fallback | Requires a static export of the Next app (same untested step as above). Couples the public web presence to the HF account; no advantage over Pages for a static site. |
| Render (free web service / static site) | Viable fallback | Static-site hosting is straightforward, but then web and API free-tier sleep behaviour and quotas are spent in one provider; free web services spin down (see API row). |

**API — `apps/api` (FastAPI + uvicorn; `apps/api/Dockerfile` runs a single
uvicorn process on port 8000)**

| Option | Fit | Constraints (honest) |
|---|---|---|
| **Fly.io** | Recommended — see §1.3 | Free allowances are limited and have changed over time — **re-check the current allowance at deploy time; this document does not verify today's Fly pricing**. The deciding feature is a persistent **volume**, which the SQLite persistence plan (§5) needs. A single small machine also matches the code: the rate limiter and (today) the conversation store are per-process in-memory (`apps/api/app/main.py`), so **exactly one instance / one uvicorn worker** must run — horizontal scaling silently breaks rate limiting and conversation ownership until those move to a shared store. Always-on vs. auto-stop: if the machine auto-stops when idle, expect cold starts (see §1.4). |
| HF Spaces (Docker) | Viable for a demo, not for the persistence plan | The repo already has a Dockerfile shape Spaces can use. But Spaces' filesystem is ephemeral across restarts/sleeps, so a SQLite file on it is lost — pairing Spaces with §5 would require an external DB instead. Free Spaces also sleep when idle → cold start + total loss of today's in-memory conversations. Acceptable only while the store is still in-memory and data loss on sleep is an accepted, disclosed behaviour. |
| Render (free web service) | Viable fallback | Free web services **spin down after inactivity** and take a noticeable cold start on the next request; the filesystem is ephemeral on the free tier, so the same SQLite caveat as Spaces applies. Spin-down also wipes the in-memory conversation store and the in-memory rate-limit buckets. |

**Database — only relevant once §5 is implemented; today there is no database
in the running code at all (see §5.1)**

| Option | Fit | Constraints (honest) |
|---|---|---|
| **SQLite file on a persistent volume** | Recommended first step — see §5 | Zero cost, zero new accounts, stdlib (`sqlite3`) — matches the codebase's stdlib-only pattern (the rate limiter was deliberately built the same way). Single-writer, single-instance only; backups are a file copy (§5.4). Dies with any host whose disk is ephemeral — which is why the API host choice above is Fly.io. |
| Neon (free Postgres) | Later step, if multi-instance or external access is ever needed | Free tier exists as an option class; adds network latency, a connection string secret, and a Postgres driver dependency the codebase does not currently have (`requirements.txt`: fastapi, uvicorn, pydantic, httpx, pytest — no DB driver). Also note AUD-018: Python deps are unpinned with no lockfile. |
| Supabase (free Postgres) | Later step, same reasoning as Neon | Same driver/dependency cost; its auth product is one candidate for the *later* full-accounts step in §4.3, which is the only reason to prefer it over Neon — decide then, not now. |

### 1.3 Recommended combination (one concrete pick)

> **Web: Cloudflare Pages · API: Fly.io (single machine, single uvicorn
> worker, small persistent volume) · DB: SQLite file on that volume (once §5
> is implemented) · Brain: Gemini AI Studio free tier via `GEMINI_API_KEY`
> set only in Fly's secret store.**

Why: it is the only combination above in which every layer is free **and** the
SQLite file survives a restart; it keeps the single-process assumption the
current rate limiter already makes; it adds no new runtime dependency; and it
keeps hosting fully separate from inference, so a hosting change never touches
the model key arrangement. The known price is Fly free-allowance limits and
possible cold starts (§1.4) — accepted and disclosed, not hidden.

If Fly's allowance at deploy time no longer fits, the fallback is HF Spaces
(API) + Neon (DB), accepting the extra dependency and latency — **not** HF
Spaces + SQLite-on-ephemeral-disk.

### 1.4 Free-tier sleep / cold-start realities (state these to users, don't hide them)

- Any free tier that sleeps or auto-stops will make the first request after
  idle slow (container start + Python/Node start, realistically seconds to
  tens of seconds). The web UI currently shows only "MAGO is thinking…" while
  waiting (`page.tsx`) — a cold start is indistinguishable from a slow answer.
- With today's in-memory store, **every** API sleep, restart or redeploy
  deletes all server-side conversations. The UI already detects the resulting
  404 and tells the user a fresh conversation was started (AUD-005 fix) — on a
  sleeping free tier that notice will be routine, not exceptional, until §5
  lands.
- Gemini free tier is a **rate window, not a guarantee** (`docs/model-strategy.md`):
  the API maps provider 429s to a clean client 429 (AUD-003), and the app's own
  per-IP limiter defaults to 20 req/min/IP (`MAGO_RATE_LIMIT_PER_MIN`). A small
  number of heavy users can still exhaust the shared free quota for everyone —
  that is the product's operating budget (AUD-007), and there is currently **no
  quota alarm** (§6).
- Free-tier terms, model line-ups and allowances change without notice
  (AUD-024 already records one model disappearing). Re-probe `GEMINI_MODEL` and
  re-check each platform's free terms on deploy day.

---

## 2. Environment-variable inventory (grep-verified)

Method: `grep -rn 'os.environ / os.getenv / process.env'` over
`apps/api/app/**` and `apps/web/app/**` on 2026-12-06. **14 variables are
actually read by the application code** (13 API + 1 web). Provider selection is
by *presence*, in this order (`apps/api/app/main.py:get_provider()`, evaluated
once at import — changing any of these requires an API restart, AUD-021):
`GEMINI_API_KEY` → `HUGGINGFACE_API_TOKEN` → `OPENAI_API_KEY` → demo.

### 2.1 API (`apps/api`)

| Variable | Read in | Purpose | Required? | Set where (target arch.) |
|---|---|---|---|---|
| `GEMINI_API_KEY` | `main.py` (selection), `providers/gemini.py` | Selects the Gemini provider and authenticates to Google AI Studio | **Required for live answers**; unset ⇒ demo provider | Fly secret store only (§3). Never in repo, never in web env |
| `GEMINI_MODEL` | `providers/gemini.py`, `main.py` (`/api/models`) | Gemini model id; default `gemini-3.5-flash-lite` | Optional | Fly env (non-secret config) |
| `GEMINI_MAX_TOKENS` | `providers/gemini.py` | `maxOutputTokens`; default `2048`; invalid value falls back to 2048 | Optional | Fly env |
| `GEMINI_TEMPERATURE` | `providers/gemini.py` | Generation temperature; default `0.4`; invalid value falls back to 0.4 | Optional | Fly env |
| `HUGGINGFACE_API_TOKEN` | `main.py` (selection), `providers/huggingface.py` | Selects HF provider if set (and Gemini unset) | Optional — **do not set in the recommended deployment** (HF inference is not free; provider endpoint stale, AUD-013) | Nowhere in prod |
| `HF_MODEL` | `providers/huggingface.py`, `main.py` (`/api/models`) | HF model id; default `Qwen/Qwen2.5-7B-Instruct` | Optional | Nowhere in prod |
| `OPENAI_API_KEY` | `main.py` (selection), `providers/openai_compatible.py` | Selects the OpenAI-compatible provider if set (and the two above unset) — this is also the documented, **untested** Groq preset path in `.env.example` | Optional alternative brain only | Fly secret store, only if the brain is ever switched |
| `OPENAI_BASE_URL` | `providers/openai_compatible.py` | Base URL for that provider; default `https://api.openai.com/v1` | Optional | Fly env, only with the row above |
| `OPENAI_MODEL` | `providers/openai_compatible.py` | Model for that provider; default `gpt-4o-mini` | Optional | Fly env, only with the row above |
| `MAGO_CORS_ORIGINS` | `main.py` | Comma-separated CORS allowlist; default `http://localhost:3000,http://127.0.0.1:3000` | **Required in production** — the default allows only localhost, so the deployed web origin must be set here or every browser call is blocked | Fly env; value = the exact Cloudflare Pages origin |
| `MAGO_RATE_LIMIT_PER_MIN` | `main.py` | Per-IP sliding-window limit on chat + conversation creation; default `20`; invalid value falls back to 20 | Optional (set explicitly in prod so the value is a decision, not a default) | Fly env |
| `MAGO_RETRIEVAL` | `app/retrieval.py` | Corpus retrieval kill-switch: `0` disables, anything else (incl. unset) enables | Optional | Fly env |
| `MAGO_CORPUS_DIR` | `app/retrieval.py` | Overrides corpus location; default is the repo layout relative to `retrieval.py` | Optional — **deployment-relevant**: the API Docker image (`apps/api/Dockerfile`) copies only `app/` and `requirements.txt`, **not `corpus/`**, so in a container deployment retrieval silently finds no files unless the corpus is copied into the image or this variable points at a mounted copy. (Retrieval failure is swallowed by design in `providers/base.py`, so the symptom is "no grounding", not an error.) | Fly env + image change, or leave unset and accept no retrieval |

### 2.2 Web (`apps/web`)

| Variable | Read in | Purpose | Required? | Set where (target arch.) |
|---|---|---|---|---|
| `NEXT_PUBLIC_API_URL` | `apps/web/app/page.tsx` | Base URL the browser calls; default `http://localhost:8000` | **Required in production** | Cloudflare Pages **build-time** environment — Next.js inlines `NEXT_PUBLIC_*` at build time; setting it at runtime does nothing (AUD-023). `docker-compose.yml` currently sets it as a runtime variable, which only appears to work because the baked default coincides with the local API port |

### 2.3 Listed in `.env.example` / compose but **not read by any code**

| Variable | Where it appears | Reality |
|---|---|---|
| `DATABASE_URL` | `.env.example`, `docker-compose.yml` (api service) | **Ignored.** Its only occurrence in Python is a comment in `main.py` ("DATABASE_URL accepted for future Postgres path" — the comment overstates it; nothing parses it). Compose also uses it to give the API a Postgres password (`mago_dev_only_change_me`, hardcoded and committed — AUD-023) for a database the API never connects to. It becomes a real variable only if the Neon/Supabase route in §1.2 is ever taken **[PROPOSED use]**. |
| `PORT` | `.env.example` | **Not read.** The API port is fixed by the uvicorn command (`apps/api/Dockerfile`: `--port 8000`; README run instructions likewise). If the chosen host requires the app to bind a host-assigned port, that is a Dockerfile/start-command change at deploy time, not an env setting that already works. |

### 2.4 [PROPOSED] variables — do not exist in code today

These appear in the plans below and must not be set expecting an effect until
the corresponding change is implemented: `MAGO_DB_PATH` (§5, SQLite location),
`MAGO_OWNER_TOKEN_TTL_DAYS` (§4, token expiry), `SENTRY_DSN` (§6, error
tracking). Any future variable must be added to this inventory and to
`.env.example` in the same change that makes code read it.

---

## 3. Secrets handling

**What exists today (verified):** keys come from environment variables only;
`.env` and `.env.*` are git-ignored (`.gitignore`, with `!.env.example` as the
sole exception and it carries no real values); the audit's full-history secret
scan was clean; `providers/gemini.py` states the key is "never hardcoded, never
logged" and the code honours that (no logging exists at all — §6). AUDIT §5
rates secrets handling "Ready (for MVP scope)" — the only Ready row.

**Local development — the connector pattern, and why it does not transfer:**
during development/verification, the Gemini credential was supplied **in-session
only** through the `custom.google-ai-studio` connector's `dynamic_credentials`
mechanism — never written to a file, never committed, never printed (see
AUDIT_REPORT §8). That mechanism is a property of this local agent session.
**It does not exist on a deployed server.** Nothing in `apps/api` knows how to
fetch a credential dynamically; the providers read `os.environ[...]` at
construction and will raise if the variable is absent.

**Production replacement (the whole design):**

1. Ahmed creates/uses the AI Studio key **himself** in his own Google account
   and pastes it **himself** into the hosting platform's secret store
   (Fly: app secrets; equivalently the env/secret UI of whichever host in §1.2
   is used). The key is never sent through chat, never given to the agent, and
   never typed by anyone else.
2. The platform injects it as the `GEMINI_API_KEY` environment variable at
   process start. That is the only interface the code needs — no code change.
3. The key must exist **only** in: Google AI Studio (origin) and the API host's
   secret store. Never in: the repo (including `.env.example`, issues, docs),
   the web tier (it is server-side only; `NEXT_PUBLIC_*` variables are shipped
   to browsers and must never carry a secret), Docker image layers, or logs.
4. **Rotation:** because the key is env-only and the provider is constructed at
   import, rotation = set the new key in the platform secret store → restart
   the API → verify `/health` reports `provider: gemini` and one live reply →
   revoke the old key in AI Studio. No redeploy of code is needed.
   Rotate before first public launch (the current key has been used across
   development sessions), after any suspected exposure, and on a calendar
   cadence Ahmed chooses.
5. **Blast radius:** this single key is the product's entire inference budget
   (AUD-007). Until §6's quota monitoring exists, a leaked key = free Gemini
   usage for whoever holds it, at the owner's quota. Treat it accordingly.
6. The same pattern applies to `OPENAI_API_KEY` if that provider is ever used.
   `HUGGINGFACE_API_TOKEN` is not part of the recommended deployment (§2.1).

---

## 4. AUD-007 completion plan — authentication & conversation ownership

**This is a plan. No auth is implemented by this document, and none exists in
the code today.**

### 4.1 The gap, exactly as it stands in code

Endpoints in `apps/api/app/main.py` and their current protection:

| Endpoint | Rate-limited today? | Auth / ownership today? |
|---|---|---|
| `GET /health` | Exempt (by design) | None — public, returns provider name |
| `GET /api/models` | Exempt (by design) | None — public |
| `POST /api/conversations` | ✅ (AUD-007 partial fix) | None — anyone can create |
| `POST /api/chat` | ✅ | None — a known `conversation_id` is used, no ownership check (`_resolve_conversation` checks existence only) |
| `POST /api/chat/stream` | ✅ | None — same |
| `POST /api/conversations/{cid}/rewind` | ❌ **not covered** by the limiter | None |
| `GET /api/conversations` | ❌ | None — **lists every conversation id on the server** |
| `GET /api/conversations/{cid}` | ❌ | None — anyone with the id reads the full transcript |
| `DELETE /api/conversations/{cid}` | ❌ | None — anyone with the id deletes it; also returns `200 {"deleted": cid}` even for a nonexistent id (AUD-017) |

Conversation ids are `uuid4` (unguessable in practice), so the realistic
threats are: ids leaked via the unauthenticated list endpoint (which makes
*every* conversation readable/deletable by *anyone* — this is worse than
"learns a UUID"), shared/screenshot/logs, and quota abuse by scripted callers
who need no id at all. Per-IP rate limiting (done) slows abuse; it does not
provide isolation.

### 4.2 Option A — anonymous device token + conversation ownership token **[RECOMMENDED as the launch gate]**

Design:

- **Device token:** on first API contact the client generates a random
  device secret (≥128-bit, `crypto.randomUUID()` × 2 or equivalent), stores it
  in `localStorage` next to the existing `mago-convs` record, and sends it as
  a header on every API call. **[PROPOSED header: `X-MAGO-Device`]** It is an
  identifier for continuity/rate-limiting, **not** a credential by itself —
  possession of a conversation still requires the ownership token below.
- **Conversation ownership token:** `POST /api/conversations` additionally
  returns a one-time-shown random `owner_token`. The server stores only a
  **hash** of it (e.g. SHA-256; stdlib `hashlib`) alongside the conversation.
  Every later operation on that conversation — `GET`, `DELETE`, `rewind`, and
  `chat`/`chat/stream` with that `conversation_id` — must present the token
  **[PROPOSED header: `X-MAGO-Conversation-Token`]**, compared in constant
  time (`hmac.compare_digest`). Missing/wrong token ⇒ `404` (not `403`, so the
  endpoint does not confirm that an id exists to non-owners).
- **Expiry:** conversations and tokens expire after a TTL **[PROPOSED:
  `MAGO_OWNER_TOKEN_TTL_DAYS`, e.g. 30 days of inactivity]**; expired records
  are refused and purgeable. (With today's in-memory store, expiry is
  incidental — restart wipes all. TTL becomes meaningful with §5.)
- **List endpoint:** `GET /api/conversations` is scoped to conversations whose
  stored device identifier matches the caller's device token, or removed from
  the public API entirely — the web UI keeps its own list in `localStorage`
  and does not call this endpoint today (verified in `page.tsx`), so scoping
  or removing it costs the product nothing.
- **CORS change required:** `main.py` currently sets
  `allow_headers=["Content-Type"]`. The two new headers must be added there or
  browsers will block every authenticated call.
- **UI changes:** `page.tsx` stores `ownerToken` per conversation (extending
  the existing `serverId` mechanism from the AUD-005 fix — same record, same
  lifecycle, including the recreate-on-404 path, which must obtain a *new*
  token and surface the same "context lost" notice it already shows).

Exact API changes required (implementation task, not done here):

1. `main.py`: conversation store value changes from `list[dict]` to a record
   `{messages, owner_hash, device_id, created_at, last_seen_at}` — this is the
   same store change §5 specifies, so do them together.
2. `main.py`: a `require_owner(cid, header)` dependency used by
   `GET/DELETE /api/conversations/{cid}`, `rewind`, and both chat endpoints
   when `conversation_id` is present; `_resolve_conversation` gains the check.
3. `main.py`: `POST /api/conversations` response gains `owner_token` (once);
   no other endpoint ever returns it.
4. `main.py`: add the rate-limit dependency to `rewind`, `GET` and `DELETE`
   conversation endpoints (or a lighter limit tier for reads).
5. `main.py`: `allow_headers` gains the two new headers.
6. `main.py`: `DELETE` on an unknown/unauthorised id returns `404` (also
   closes AUD-017).
7. `page.tsx`: persist and send both tokens; handle `404`-as-unauthorised
   identically to the existing server-id-loss path.
8. Tests: extend `apps/api/tests/` — owner can read/delete/rewind/chat;
   non-owner gets 404 for each; list endpoint leaks no foreign ids; token
   never appears in any response after creation; CORS preflight allows the
   new headers.

**Effort estimate (planning estimate, not a commitment):** ~1–2 focused days
including tests — the surface is one file on the API side plus the send path
on the web side, and the AUD-005 `serverId` plumbing is the template.

**Limits, stated plainly:** tokens in `localStorage` are readable by any script
running on the page (XSS = token theft) and by anyone with the device; there
is no recovery if a user clears site data (their server conversations become
unreachable and expire — acceptable for anonymous chat); this stops casual and
scripted cross-user access, it is **not** an account system and must not be
described as "login" or "security accounts" in any public copy.

### 4.3 Option B — full accounts via an auth provider (later step, not the launch gate)

Design sketch only: delegate identity to an external provider (e.g. Supabase
Auth, Clerk, Firebase Auth, or an OIDC provider — **none is connected or
configured today**), the web app obtains a session/JWT, the API verifies the
JWT per request and keys conversations by user id. Gains: cross-device
history, recovery, real deletion/account controls, a path to quotas per user.
Costs: a new vendor + its free-tier limits, JWT verification dependency in the
API (today: none), sign-up friction for a casual chat product, privacy-policy
and data-processing surface grows (the provider now processes account data),
and every endpoint + the store schema changes again.

**Recommendation:** ship Option A as the pre-launch gate (§9); adopt Option B
only when a concrete need appears (cross-device history is the most likely
one), and design §5's schema with a nullable `owner_id` column so B does not
require a second migration.

### 4.4 Also in AUD-007, not covered by either option

- **Quota/budget alarm on the AI Studio key** — still required; see §6.3.
  Neither auth option substitutes for it: authenticated users can still burn
  quota.
- The limiter is per-process in-memory: the recommended architecture runs
  **one** API process, which keeps it correct. Any move to multiple
  workers/instances re-opens this and needs a shared store first.

---

## 5. Persistence plan — SQLite-backed conversation store

**Design only. No code is changed by this document.**

### 5.1 Current state (code-evidenced)

- `apps/api/app/main.py`: `conversations: dict[str, list[dict]] = {}` — a
  module-level dict, values are bare message lists (`{"role", "content"}`).
  Titles are **not** stored server-side (`POST /api/conversations` accepts a
  `title` and returns it in the create response, but discards it — the store
  keeps only the message list; `GET /api/conversations` returns id + message
  count only). There are no timestamps, no owner field, no expiry.
- All state is lost on process restart/sleep/redeploy. The web UI compensates
  (404 → recreate once + user notice, AUD-005 fix) and keeps its own full
  transcript in browser `localStorage` (§7), so today the *user-visible*
  history survives an API restart but the *model's context* does not.
- Operations the store must support (enumerated from `main.py`): create,
  append user message, append assistant message, pop last message (provider
  failure rollback in `chat`; partial-stream handling in `chat_stream`), rewind
  (pop trailing assistant + user), get full history, list ids + counts, delete,
  existence check (`_resolve_conversation`). The provider window
  (`_provider_window`, last 20 messages, AUD-006) is applied at read time and
  stays unchanged.

### 5.2 Design

- **Interface first:** introduce a `ConversationStore` protocol in a new module
  **[PROPOSED: `apps/api/app/store.py`]** with exactly the operations above.
  Ship an `InMemoryStore` that wraps today's dict unchanged, then a
  `SQLiteStore` behind the same interface, selected by **[PROPOSED env
  `MAGO_DB_PATH`]** (unset ⇒ in-memory, preserving all current behaviour and
  tests). `main.py` then holds no direct dict access.
- **Engine:** stdlib `sqlite3`, WAL journal mode, one connection per request
  (or a small connection pool guarded by a lock — the existing rate limiter
  already establishes the threading-lock pattern in this file). No new
  dependency (keeps AUD-018 from getting worse).
- **Schema:**

```sql
CREATE TABLE conversations (
  id            TEXT PRIMARY KEY,          -- uuid4, as today
  title         TEXT,                      -- nullable; accepted today, stored from now on
  owner_hash    TEXT,                      -- §4.2 token hash; NULL until AUD-007 lands
  owner_id      TEXT,                      -- NULL; reserved for §4.3 accounts
  device_id     TEXT,                      -- §4.2 device token identifier, nullable
  created_at    TEXT NOT NULL,             -- ISO-8601 UTC
  updated_at    TEXT NOT NULL,
  expires_at    TEXT                       -- §4.2 TTL; NULL = no expiry (pre-auth rows)
);
CREATE TABLE messages (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
  seq             INTEGER NOT NULL,        -- per-conversation order, 0-based
  role            TEXT NOT NULL CHECK (role IN ('user','assistant')),
  content         TEXT NOT NULL,           -- ≤8000 chars enforced by API validation (AUD-002)
  created_at      TEXT NOT NULL,
  UNIQUE (conversation_id, seq)
);
CREATE INDEX idx_messages_conv ON messages(conversation_id, seq);
CREATE INDEX idx_conversations_expiry ON conversations(expires_at);
```

- **What changes in `main.py`:** the `conversations` dict declaration is
  replaced by a store instance; `_resolve_conversation` returns
  `(cid, store.get_messages(cid))` semantics change to store calls at each use
  site (create / append / pop / rewind / get / list / delete — seven call
  sites, all in this one file); rollback-on-provider-failure becomes
  `store.pop_last(cid)` inside a transaction so a crash mid-chat cannot leave
  the orphan-user-message shape AUD-003 fixed (and the AUD-027
  disconnect-cancellation case gets the same treatment if that fix is taken).
  Nothing else changes: endpoints, response shapes, the 404 contract, the
  rate limiter and `_provider_window` are untouched.
- **Concurrency/atomicity:** append user + append assistant are separate
  writes today (in-memory appends); in SQLite, wrap the provider-call
  outcome (assistant append, or user pop on failure) in a transaction.
  Streaming keeps its current semantics: assistant message written once, at
  stream completion.

### 5.3 Migration outline (from in-memory)

There is **nothing to migrate**: the in-memory store is volatile by definition,
so no existing server-side data can or should be carried over. The migration
is a deployment switch, not a data conversion:

1. Land `store.py` with `InMemoryStore`; all existing tests pass unchanged
   (they are the interface contract).
2. Land `SQLiteStore` + tests mirroring `test_conversation_memory.py` and
   `test_audit.py` history assertions against a temp-file DB.
3. Deploy with `MAGO_DB_PATH` unset (in-memory) → smoke test → set
   `MAGO_DB_PATH` to the volume path → restart → verify create/chat/rewind/
   delete and that a second restart preserves a conversation.
4. Rollback is setting the variable back / restarting — at the cost of the
   conversations written since the switch, which is why the switch happens
   before public users, not after.
5. Browser-side `localStorage` transcripts are unaffected throughout; their
   `serverId`s from before the switch will 404 once and be recreated by the
   existing UI path.

### 5.4 Risks

- **Single-instance lock-in:** SQLite + one writer is correct only while the
  API is one process on one machine with the volume attached. Scaling out
  before moving to Postgres (Neon/Supabase, §1.2) corrupts assumptions, not
  necessarily data (WAL + locking will serialise, badly).
- **Async blocking:** `sqlite3` is synchronous; calls are short (≤8000-char
  rows, windowed reads), but a slow disk stalls the event loop. Acceptable at
  MVP scale; the escape hatch is running store calls in a threadpool executor.
- **Backups:** a live SQLite file must be backed up with the SQLite backup
  API / `.backup`, not a raw copy of a WAL-mode file. Minimum plan: scheduled
  `.backup` snapshot to a second location + a tested restore before launch
  (§9). Without this, persistence converts "data lost on restart" into "data
  lost on volume failure" — better, not solved.
- **Data-protection weight:** the moment conversations persist server-side,
  §7's retention/deletion duties become real (a stored transcript is stored
  personal data in a way a volatile dict arguably was not). Persistence and
  the privacy policy (§8/`docs/legal/`) must land together.
- **Corpus path interaction:** none — retrieval reads repo files, not the DB.

---

## 6. Logging & monitoring (free tiers)

### 6.1 What exists now (code-evidenced)

- **Application logging: none.** `grep` for `logging`, `logger`, `print(` over
  `apps/api/app/**/*.py` finds no logging calls at all (the one `print(` match
  is inside a demo-provider canned string). Errors are handled (sanitised
  429/502, stream error frames — AUD-003) but recorded nowhere.
- **Platform logging by default:** uvicorn's own startup/access output exists
  wherever the process runs (host-dependent format, retention set by the
  host's free tier), and FastAPI/uvicorn are launched with no log config in
  `apps/api/Dockerfile`. Do not mistake this for an observability plan.
- **Health endpoint:** `GET /health` returns
  `{"status": "ok", "service": "mago-gpt", "provider": provider.name}` — real
  and usable for uptime checks today. It does **not** check the provider
  upstream, the store, or quota; a green `/health` means "process up", nothing
  more.
- **Metrics/alerts/error tracking: none.** AUD-020/AUD-007 both record that
  abuse or quota exhaustion would currently be invisible.

### 6.2 Minimal plan (all free-tier, in priority order)

1. **Structured request logs (code change, stdlib only):** a FastAPI
   middleware emitting one JSON line per request — timestamp, method, path
   template, status, duration ms, conversation id (never message content,
   never tokens, never the API key), client IP hashed or truncated. Python
   `logging` with a JSON formatter to stdout; the host's log drain is the
   storage. Log provider errors (sanitised class + upstream status) and
   rate-limit rejections as distinct events.
2. **Uptime check on `/health`:** a free-tier external monitor (e.g.
   UptimeRobot free) polling `/health` every 5 min with an alert to Ahmed.
   This also keeps a sleeping free tier's behaviour *measured* (cold-start
   frequency becomes data, §1.4).
3. **Error tracking:** a free-tier error tracker (e.g. Sentry free tier) wired
   to the API **[PROPOSED env: `SENTRY_DSN`]** — or, if adding the SDK
   dependency is declined (AUD-018 argues for restraint), the structured logs
   in (1) plus the uptime alert are the minimum viable substitute. Decide
   explicitly; "neither" is not an option for a public launch.
4. **Web side:** no error tracking exists in `apps/web` either; the UI already
   surfaces API errors to the user (visible error box in `page.tsx`). A
   client-side tracker is optional at launch; server-side is not.

### 6.3 Quota monitoring (AUD-007 remainder)

There is no code path that reports Gemini usage. Minimum viable plan: a daily
manual/automated check of usage in Google AI Studio / Google Cloud console by
Ahmed, a calendar reminder to do it, and the rate limiter (§2.1) tuned so
worst-case burn between checks is acceptable. If the platform later exposes a
usage API for the key, alerting on it becomes a small script — until then, do
not claim quota is "monitored"; it is "checked on a cadence", and §9 words it
that way.

---

## 7. Privacy — what the app actually does with user data today

Code-evidenced inventory (AUD-020 is the governing finding):

| Data | Where it goes / lives | For how long | Notes |
|---|---|---|---|
| Message text the user types | Browser → API → **Google's Gemini API** (when the Gemini provider is active) as `contents` plus a system prompt that may include up to 2 retrieved corpus records | Google's side: governed by Google AI Studio / Gemini API terms — **outside this project's control and not verified by this document**; the draft policy in `docs/legal/privacy-policy.md` says so | The last-20-messages window (AUD-006) is what is sent per call, not just the new message |
| Conversation history (server) | API process memory (`conversations` dict) | Until process restart/sleep/redeploy, or `DELETE` | No disk, no backup, no logging of content |
| Conversation history (browser) | `localStorage`, key `mago-convs`, in `page.tsx`: full message text, titles, local ids and server ids, written on every change | **Indefinitely**, until the user clears site data — there is **no delete-conversation or delete-all control in the UI** (verified: `page.tsx` has no delete handler; the API `DELETE` endpoint is never called by the web app) | Shared-device risk: anyone opening the browser on that device sees all past conversations |
| Client IP address | API rate limiter: in-memory per-IP timestamp buckets (`_rate_buckets`) | In-memory; entries age out of the 60 s window; dict keys persist for the process lifetime | Used for abuse prevention only; not written to disk or logged (there is no logging, §6) |
| Language selection, UI state | Browser memory / sent per request as `language` | Session | No accounts exist; no name/email is ever collected by the code |
| Cookies / analytics / trackers | **None found in source** — no analytics, tracking or cookie code exists in `apps/web/app/` or `apps/api/app/` | — | The hosting platforms' own logs (Cloudflare/Fly) are a separate layer the final policy must acknowledge once hosts are chosen |

**What must change before public users** (all are §9 gates): publish the
privacy policy and terms (`docs/legal/`, currently drafts); add a
delete-all-conversations control in the UI that clears `localStorage` **and**
calls the API `DELETE` for each server id; state a server retention rule and
implement it (today: "until restart" — after §5: the §4.2 TTL); decide and
disclose the Google-processing fact prominently (it is the single most
material fact for users); add the §6 logging with its no-content rule, since
logging changes the privacy picture the moment it lands.

---

## 8. Mobile responsiveness checklist

Source audit of `apps/web/app/` (`page.tsx`, `layout.tsx`, `globals.css`,
`tailwind.config.js`) on 2026-12-06. Status terms: **code-evidenced** = the
source demonstrably does this; **not evidenced** = nothing in the source does
this. **Runtime behaviour in a real browser is UNVERIFIED — there is no live
browser in this environment, no device testing was performed, and a passing
`npm run build` (AUD-008/009/026 record the same limit) does not verify layout
behaviour.**

| # | Item | Status | Evidence / gap |
|---|---|---|---|
| 1 | Viewport meta | **Not evidenced in app source** | `layout.tsx` exports `metadata` with only `title`/`description`; there is no `viewport` export or manual `<meta name="viewport">`. Any viewport tag would come from a Next.js framework default — not verified in source or at runtime |
| 2 | Full-height app layout | Code-evidenced | Root container `flex h-screen` (`page.tsx`) |
| 3 | Sidebar collapses on small screens | Code-evidenced | `hidden md:flex w-64` on the `<aside>` |
| 4 | New conversation / history access on mobile | **Not evidenced — known gap (AUD-019)** | The sidebar in item 3 is the *only* place with "+ New conversation" and the history list; on mobile there is no drawer, menu or alternative — a phone user cannot start a new conversation or reopen an old one |
| 5 | Compact header on mobile | Code-evidenced | Header shows an `md:hidden` "MAGO GPT" label; language `<select>` remains visible at all sizes |
| 6 | Message column width | Code-evidenced | `max-w-3xl w-full mx-auto`, bubbles `max-w-[90%]` |
| 7 | Long-content handling | Code-evidenced (partially) | Message list is `flex-1 overflow-auto`; sidebar list `overflow-auto flex-1`. No evidenced handling for very long unbroken words/code blocks inside bubbles beyond the markdown `prose` classes |
| 8 | RTL per message | Code-evidenced | `dir` is set per message wrapper and bubble from an Arabic-script regex (`isArabic`, U+0600–U+06FF); user bubbles get `text-right` on the wrapper |
| 9 | Document-level RTL / language | **Not evidenced** | `<html lang="en">` is fixed in `layout.tsx`; there is no `dir` on `<html>`/`<body>` and no UI-language switching — RTL exists only inside message bubbles, and the bubble's inner content div also carries `text-left` unconditionally, which interacts with RTL text in ways only runtime testing can settle |
| 10 | Input ergonomics on mobile | Code-evidenced (basic) | Single-line `<input>` + Send button in a flex row, Enter-to-send. **Not evidenced:** multi-line/textarea input, auto-resize, safe-area padding, on-screen-keyboard handling |
| 11 | Touch targets | **Not evidenced as designed** | Buttons use padding classes (`px-3 py-2`, `px-5 py-3`) but no minimum touch-target sizing is specified anywhere; Copy/Regenerate are small `text-xs` text buttons |
| 12 | Responsive breakpoints beyond `md:` | **Not evidenced** | Only `md:` variants appear in `page.tsx`; no `sm:`/`lg:` rules, no responsive typography |
| 13 | Streaming/loading feedback on mobile | Code-evidenced (same as desktop) | "MAGO is thinking…", error and notice boxes render in the message column at all sizes — relevant because free-tier cold starts (§1.4) will most often be felt on phones |

**Bottom line:** the layout is a desktop-first flex layout with a collapsing
sidebar; item 4 (AUD-019) is a functional blocker for a phone-first audience,
items 1 and 9 need a source fix + runtime check, and **all of it needs a real
device/browser pass before launch** (§9).

---

## 9. Pre-launch gate checklist (ordered — all must be true, in this order)

Deployment happens only on Ahmed's explicit approval after every box is
checked with evidence, not intention.

**A. Isolation & abuse (AUD-007)**
- [ ] §4.2 Option A implemented and tested: ownership token required on read /
      delete / rewind / chat-by-id; non-owner gets 404; list endpoint scoped
      or removed; new headers in CORS allowlist; rate limit also covers
      rewind / read / delete.
- [ ] `MAGO_RATE_LIMIT_PER_MIN` set deliberately for production and verified
      live against the deployed API (burst → 429 + `Retry-After`).
- [ ] `MAGO_CORS_ORIGINS` set to exactly the production web origin(s);
      preflight from a foreign origin returns no allow header.

**B. Persistence (§5)**
- [ ] SQLite store implemented behind the store interface; existing + new
      tests pass; restart-preservation verified on the real host + volume.
- [ ] Backup snapshot taken with the SQLite backup method and a restore
      actually rehearsed once.

**C. Secrets & config (§2, §3)**
- [ ] Fresh `GEMINI_API_KEY` created by Ahmed, entered by Ahmed into the
      host's secret store only; the development-era key revoked after the new
      one verifies (`/health` shows `provider: gemini`, one live Derja reply).
- [ ] `NEXT_PUBLIC_API_URL` present at web **build** time and the built site
      demonstrably calls the production API (not localhost).
- [ ] Corpus available to the deployed API (image includes `corpus/` or
      `MAGO_CORPUS_DIR` set) — or retrieval knowingly disabled via
      `MAGO_RETRIEVAL=0` and the difference recorded.
- [ ] No secret exists in the repo, image, web bundle or logs (grep + bundle
      check as evidence); `docker-compose.yml`'s hardcoded DB password not
      used anywhere in the deployment path.

**D. Privacy & legal (§7, `docs/legal/`)**
- [ ] Privacy policy and terms finalised from the drafts in `docs/legal/`
      (all `[TODO]` placeholders resolved by Ahmed), published at stable URLs,
      and linked from the web UI.
- [ ] Delete-all-conversations control in the UI (clears `localStorage` +
      calls API `DELETE` per conversation) and the stated retention rule
      implemented (TTL from §4.2 once persistence exists).
- [ ] The "messages are processed by Google's Gemini API" disclosure present
      in the policy **and** visible in-product at first use.

**E. Observability (§6)**
- [ ] Structured request logs flowing (no message content, no tokens, no key)
      and retained per the host's free tier.
- [ ] External uptime monitor on `/health` alerting Ahmed; Gemini quota check
      cadence (§6.3) scheduled and recorded.

**F. Product & platform verification**
- [ ] Mobile: AUD-019 fixed (new conversation + history reachable on a phone)
      and §8 items 1/9 resolved; a real-browser/real-device pass done and
      recorded (this environment cannot do it).
- [ ] `npm audit` run where the registry endpoint is reachable and findings
      triaged (AUD-018 — frontend CVE status is currently *unverified*);
      Python dependencies pinned/locked for the deployed build.
- [ ] Free-tier terms and allowances for every chosen platform re-checked on
      deploy day, and `GEMINI_MODEL` re-probed live (AUD-024).
- [ ] Cold-start behaviour measured on the deployed stack and the numbers
      recorded in this document's §1.4 (replace estimates with measurements).
- [ ] Rollback plan written: previous build/config restorable, and the
      in-memory fallback (`MAGO_DB_PATH` unset) understood.

**G. Approval**
- [ ] Ahmed reviews A–F evidence and gives explicit deployment approval.
      Nothing in this document is that approval.

---

## 10. What this document deliberately does not do

- No deployment, no account creation, no platform configuration, no DNS.
- No code changes: §4 and §5 are designs with exact change lists for a later,
  separately approved implementation task.
- No legal advice: `docs/legal/` contains drafts only (see their banners).

## 11. Contradictions & stale points found while preparing this document

Recorded here rather than silently papered over (cf. AUD-014's pattern):

1. **`.env.example` lists `DATABASE_URL` and `PORT`, but no code reads
   either** (§2.3). A reader would reasonably believe persistence and port
   configuration already work. `docker-compose.yml` compounds it by injecting
   `DATABASE_URL` into the API service.
2. **`docker-compose.yml` sets `NEXT_PUBLIC_API_URL` as a runtime variable**,
   which cannot work for a build-time-inlined variable (AUD-023) — it only
   appears to work locally because the baked default matches the local port.
3. **Compose ships a Postgres service and a hardcoded password for a database
   nothing connects to** (AUD-023). If compose is ever used beyond local dev,
   both the service and the password are traps.
4. **`README.md` roadmap marks Milestone 2 ✅ while `AUDIT_REPORT.md` §5 rates
   the product NOT READY and the README's own status line says "tested
   locally"** (AUD-014(d), still open). The ✅ means "MVP features exist", not
   "deployable" — this document follows the audit's meaning.
5. **`docs/roadmap.md` M5 lists "rate limiting" as future work**, but the
   AUD-007 partial fix already shipped per-IP rate limiting (documented in
   `AUDIT_REPORT.md` §8 and in `main.py`). M5 is stale in the optimistic
   direction elsewhere too: it names the same free hosts as §1 without their
   sleep/ephemeral-disk constraints.
6. **The API Docker image cannot serve retrieval**: `apps/api/Dockerfile`
   copies `app/` only, while `retrieval.py` resolves the corpus by repo
   layout — in the image, the corpus is absent and retrieval silently returns
   nothing (§2.1, `MAGO_CORPUS_DIR` row). Local runs mask this completely.
7. **`/api/models` advertises all providers' models regardless of the active
   provider** (AUD-021) — any deployment-time smoke test that trusts it will
   misread which brain is live; `/health`'s `provider` field is the reliable
   signal.
8. **`main.py`'s comment claims `DATABASE_URL` is "accepted"** — it is not
   parsed, accepted or rejected; it is ignored. The comment should be
   corrected in the §5 implementation task.
