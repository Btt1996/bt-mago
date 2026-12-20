import asyncio
import contextlib
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
import time
from collections import deque
from urllib.parse import urlparse

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field, field_validator

from .attestation import gate_reply
from .morphology import morphology_reply
from .store import SQLiteStore

logger = logging.getLogger("mago.aud007")


def get_provider():
    if os.environ.get("GEMINI_API_KEY"):
        from .providers.gemini import GeminiProvider; return GeminiProvider()
    if os.environ.get("HUGGINGFACE_API_TOKEN"):
        from .providers.huggingface import HuggingFaceProvider; return HuggingFaceProvider()
    if os.environ.get("OPENAI_API_KEY"):
        from .providers.openai_compatible import OpenAICompatibleProvider; return OpenAICompatibleProvider()
    from .providers.demo import DemoProvider; return DemoProvider()


def _env_int(name: str, default: int) -> int:
    try:
        value = int(os.environ.get(name, str(default)))
        return value if value > 0 else default
    except ValueError:
        return default


# AUD-001/AUD-007: credentialed CORS requires an explicit origin allowlist.
# A wildcard is ignored rather than combined with cookies. Behind the
# one-origin Next.js proxy, CORS itself is mostly bypassed, but _check_origin
# still validates the browser Origin on mutations against this same list, so
# it must hold the exact public web origin in production.
def _cors_origins(env) -> list[str]:
    production = env.get("MAGO_ENV", "").lower() == "production"
    raw = env.get("MAGO_CORS_ORIGINS")
    if raw is None or not raw.strip():
        if production:
            raise RuntimeError(
                "MAGO_ENV=production requires MAGO_CORS_ORIGINS set to the "
                "exact public https origin(s), e.g. https://mago.example")
        raw = "http://localhost:3000,http://127.0.0.1:3000"
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    if not production:
        return [o for o in origins if o != "*"]
    # Fail closed: a localhost default, wildcard, plain http or a value that
    # is not exactly an Origin header (trailing slash, path, credentials)
    # would either expose the API or 403 every real mutation. Refuse to start
    # rather than fail confusingly at request time.
    for origin in origins:
        u = urlparse(origin)
        host = (u.hostname or "").lower()
        try:
            port_ok = u.port is None or 1 <= u.port <= 65535
        except ValueError:
            port_ok = False
        if (origin == "*" or "*" in origin or not port_ok
                or any(c.isspace() for c in origin)
                or origin != f"https://{u.netloc}"
                or u.scheme != "https" or not host
                or u.username or u.password or u.path or u.query or u.fragment
                or host == "localhost" or host.endswith(".localhost")
                or host in {"127.0.0.1", "0.0.0.0", "::1"}
                or host.startswith("127.")):
            raise RuntimeError(
                "MAGO_CORS_ORIGINS in production must be exact https "
                f"origin(s) with no path or trailing slash; got {origin!r}")
    if not origins:
        raise RuntimeError("MAGO_CORS_ORIGINS in production must not be empty")
    return origins


_cors = _cors_origins(os.environ)

app = FastAPI(title="MAGO GPT API", version="0.1.0")
app.add_middleware(
    CORSMiddleware, allow_origins=_cors, allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"])
provider = get_provider()
store = SQLiteStore()

MAX_HISTORY_SENT = 20  # AUD-006: provider window; stored history stays whole
SESSION_COOKIE = "mago_session"
SESSION_TTL_SECONDS = _env_int("MAGO_SESSION_TTL_SECONDS", 30 * 24 * 60 * 60)
TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")

RATE_LIMIT_PER_MIN = _env_int("MAGO_RATE_LIMIT_PER_MIN", 20)
RATE_LIMIT_WINDOW = 60.0
SESSION_CREATE_PER_HOUR = _env_int("MAGO_SESSION_CREATE_PER_HOUR", 20)
PROVIDER_QUOTA_LIMIT = _env_int("MAGO_PROVIDER_QUOTA_LIMIT", 100)
PROVIDER_QUOTA_WINDOW = _env_int("MAGO_PROVIDER_QUOTA_WINDOW_SECONDS", 86400)
GATE_QUOTA_LIMIT = _env_int("MAGO_GATE_QUOTA_LIMIT", 300)
GATE_QUOTA_WINDOW = _env_int("MAGO_GATE_QUOTA_WINDOW_SECONDS", 86400)
CONVERSATION_QUOTA_LIMIT = _env_int("MAGO_CONVERSATION_QUOTA_LIMIT", 50)
CONVERSATION_QUOTA_WINDOW = _env_int(
    "MAGO_CONVERSATION_QUOTA_WINDOW_SECONDS", 86400)
PROVIDER_BUDGET_ALARM = _env_int("MAGO_PROVIDER_BUDGET_ALARM", 1000)

_rate_buckets: dict[tuple[str, str], deque] = {}
_rate_lock = threading.Lock()
_rate_swept_at = 0.0
RATE_BUCKET_MAX_WINDOW = 3600.0  # longest in-memory window (session create)
RATE_BUCKET_CAP = 10000
_alarm_windows: set[int] = set()


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if request.url.path.startswith("/api/"):
        # setdefault: SSE sets its own "no-store, no-transform".
        response.headers.setdefault("Cache-Control", "no-store")
    return response


def _provider_window(hist: list[dict]) -> list[dict]:
    return hist[-MAX_HISTORY_SENT:]


def _sweep_rate_buckets(now: float):
    """Bound memory on a 0.5 GB service; caller holds _rate_lock.

    Drop buckets idle past the longest window, then, if a flood of distinct
    keys still exceeds the cap, the least recently used ones. Buckets reset
    on restart anyway; persistent SQLite quotas are the durable limit.
    """
    global _rate_swept_at
    if now - _rate_swept_at < 60.0 and len(_rate_buckets) <= RATE_BUCKET_CAP:
        return
    _rate_swept_at = now
    for key in [k for k, q in _rate_buckets.items()
                if not q or now - q[-1] >= RATE_BUCKET_MAX_WINDOW]:
        del _rate_buckets[key]
    if len(_rate_buckets) > RATE_BUCKET_CAP:
        oldest = sorted(_rate_buckets, key=lambda k: _rate_buckets[k][-1])
        for key in oldest[:len(_rate_buckets) - RATE_BUCKET_CAP]:
            del _rate_buckets[key]


def _sliding_limit(request: Request, kind: str, limit: int, window: float):
    """Per-IP in-memory abuse limit. Raw IPs are never persisted.

    Behind the one-origin proxy every browser arrives as the proxy's private
    IP (no forwarded-IP header is trusted), so these buckets are shared:
    single-tester proof only. Persistent session/global quotas still apply.
    """
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with _rate_lock:
        _sweep_rate_buckets(now)
        q = _rate_buckets.setdefault((kind, ip), deque())
        while q and now - q[0] >= window:
            q.popleft()
        if len(q) >= limit:
            retry = max(1, int(window - (now - q[0])) + 1)
            raise HTTPException(
                429, "rate limit exceeded — please retry shortly",
                headers={"Retry-After": str(retry)})
        q.append(now)


def rate_limit(request: Request):
    _sliding_limit(request, "api", RATE_LIMIT_PER_MIN, RATE_LIMIT_WINDOW)


def _check_origin(request: Request):
    origin = request.headers.get("origin")
    if origin and origin not in _cors:
        raise HTTPException(403, "origin not allowed")


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _csrf_token(token: str) -> str:
    # The browser JS receives this derived value, never the HttpOnly cookie.
    # Knowing it does not reveal the 256-bit session token.
    return hashlib.sha256(b"mago-csrf-v1\0" + token.encode()).hexdigest()


def _session_from_request(request: Request) -> tuple[dict, str] | None:
    token = request.cookies.get(SESSION_COOKIE, "")
    if not TOKEN_RE.fullmatch(token):
        return None
    session = store.session_by_token_hash(_token_hash(token))
    if (not session or session["revoked_at"] is not None
            or session["expires_at"] <= store.clock()):
        return None
    return session, token


def require_session(request: Request) -> dict:
    found = _session_from_request(request)
    if not found:
        raise HTTPException(401, "anonymous session required")
    session, token = found
    request.state.session_token = token  # request memory only; never logged
    return session


def require_csrf(request: Request, session: dict = Depends(require_session)) -> dict:
    _check_origin(request)
    supplied = request.headers.get("x-csrf-token", "")
    if not hmac.compare_digest(supplied, _csrf_token(request.state.session_token)):
        raise HTTPException(403, "CSRF token required")
    return session


def _cookie_settings() -> dict:
    same_site = os.environ.get("MAGO_COOKIE_SAMESITE", "lax").lower()
    if same_site not in {"lax", "strict", "none"}:
        same_site = "lax"
    secure_env = os.environ.get("MAGO_COOKIE_SECURE")
    secure = (secure_env.lower() in {"1", "true", "yes"} if secure_env is not None
              else False)
    if os.environ.get("MAGO_ENV", "").lower() == "production":
        secure = True  # production is HTTPS at the edge; no env can undo this
    if same_site == "none":
        secure = True
    return {"httponly": True, "secure": secure, "samesite": same_site,
            "path": "/api"}


def _budget_alarm(counts: dict):
    """Log once per provider window; no content, token, session or IP."""
    total = counts.get("_global", {}).get("provider")
    if total is None or total < PROVIDER_BUDGET_ALARM:
        return
    window = int(store.clock() // PROVIDER_QUOTA_WINDOW) * PROVIDER_QUOTA_WINDOW
    if window not in _alarm_windows:
        _alarm_windows.add(window)
        logger.warning(
            "MAGO provider budget alarm: %s attempts in current window "
            "(threshold %s)", total, PROVIDER_BUDGET_ALARM)


def _consume(session: dict, quotas: list[tuple[str, int, int]]):
    allowed, retry, counts = store.consume_quotas(session["id"], quotas)
    if not allowed:
        raise HTTPException(
            429, "session quota exceeded — please retry later",
            headers={"Retry-After": str(retry)})
    _budget_alarm(counts)
    return counts


def _provider_error(e: Exception) -> HTTPException:
    if isinstance(e, httpx.HTTPStatusError) and e.response.status_code == 429:
        return HTTPException(429, "model provider rate limit reached — please retry shortly")
    return HTTPException(502, "model provider error — please retry")


ALLOWED_LANGUAGES = {"auto", "derja", "arabic", "french", "english"}


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: str | None = Field(default=None, max_length=128)
    language: str = "auto"

    @field_validator("language")
    @classmethod
    def _lang(cls, v: str) -> str:
        if v not in ALLOWED_LANGUAGES:
            raise ValueError(f"language must be one of {sorted(ALLOWED_LANGUAGES)}")
        return v


class ConvIn(BaseModel):
    title: str = Field(default="New conversation", max_length=200)


@app.get("/health")
def health():
    """Liveness only: the process is up. No database, no provider call."""
    return {"status": "ok", "service": "mago-gpt", "provider": provider.name}


@app.get("/readyz")
def readyz():
    """Readiness: the SQLite database answers a read. No writes."""
    try:
        store.ping()
    except Exception:
        return JSONResponse({"status": "unavailable", "database": "error"},
                            status_code=503)
    return {"status": "ok", "database": "ok"}


# Railway closes a public request after ~5 minutes without data, and other
# intermediaries have shorter idle cutoffs. A comment frame every ~20s keeps
# the stream visibly alive; the web client only parses "data: " lines.
SSE_HEARTBEAT_SECONDS = float(_env_int("MAGO_SSE_HEARTBEAT_SECONDS", 20))


async def _with_heartbeats(source, interval: float | None = None):
    """Yield source items, with ": keepalive" comments during quiet gaps.

    One persistent task races each __anext__ against the interval. A timeout
    must never cancel that task (asyncio.wait_for would): cancelling a
    provider's __anext__ can abort the upstream request mid-answer.
    """
    if interval is None:
        interval = SSE_HEARTBEAT_SECONDS
    iterator = source.__aiter__()
    task = asyncio.ensure_future(iterator.__anext__())
    try:
        while True:
            done, _ = await asyncio.wait({task}, timeout=interval)
            if not done:
                yield ": keepalive\n\n"
                continue
            try:
                item = task.result()
            except StopAsyncIteration:
                return
            yield item
            task = asyncio.ensure_future(iterator.__anext__())
    finally:
        if not task.done():  # client went away: stop the provider stream
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, StopAsyncIteration):
                await task


@app.get("/api/models")
def models():
    return {"provider": provider.name, "models": [
        {"id": "demo", "label": "MAGO Demo (offline)"},
        {"id": os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"), "label": "Gemini 3.5 Flash-Lite via Google AI Studio free tier (needs GEMINI_API_KEY)"},
        {"id": os.environ.get("HF_MODEL", "Qwen/Qwen2.5-7B-Instruct"), "label": "Qwen2.5-7B-Instruct via HF (needs token + paid credits — HF inference is no longer free)"}]}


@app.post("/api/session")
def create_or_resume_session(request: Request):
    """Bootstrap/resume an anonymous browser session.

    A valid cookie is resumed without minting another identity.  New
    identities are IP-limited in memory.  The raw token exists only in the
    HttpOnly cookie and request memory; SQLite holds its SHA-256 hash.
    """
    _check_origin(request)
    found = _session_from_request(request)
    if found:
        session, token = found
        return {"authenticated": True, "csrf_token": _csrf_token(token),
                "expires_at": session["expires_at"]}
    _sliding_limit(request, "session", SESSION_CREATE_PER_HOUR, 3600.0)
    token = secrets.token_urlsafe(32)  # 256 bits
    session = store.create_session(_token_hash(token), SESSION_TTL_SECONDS)
    response = JSONResponse({
        "authenticated": True, "csrf_token": _csrf_token(token),
        "expires_at": session["expires_at"]})
    response.set_cookie(
        SESSION_COOKIE, token, max_age=SESSION_TTL_SECONDS,
        **_cookie_settings())
    return response


@app.delete("/api/session")
def logout(request: Request, session: dict = Depends(require_csrf)):
    store.revoke_session(session["id"])
    response = JSONResponse({"authenticated": False})
    response.delete_cookie(SESSION_COOKIE, **_cookie_settings())
    return response


@app.post("/api/conversations")
def create_conv(request: Request, body: ConvIn = ConvIn(),
                session: dict = Depends(require_csrf)):
    rate_limit(request)
    _consume(session, [("conversation", CONVERSATION_QUOTA_LIMIT,
                        CONVERSATION_QUOTA_WINDOW)])
    cid = store.create_conversation(session["id"], body.title)
    return {"id": cid, "title": body.title}


@app.post("/api/conversations/{cid}/rewind")
def rewind_conv(cid: str, request: Request,
                session: dict = Depends(require_csrf)):
    rate_limit(request)
    result = store.rewind(session["id"], cid)
    if result is None:
        raise HTTPException(404, "conversation not found")
    removed, count = result
    return {"id": cid, "removed": removed, "messages": count}


@app.get("/api/conversations")
def list_convs(session: dict = Depends(require_session)):
    return store.list_conversations(session["id"])


@app.get("/api/conversations/{cid}")
def get_conv(cid: str, session: dict = Depends(require_session)):
    messages = store.get_messages(session["id"], cid)
    if messages is None:
        raise HTTPException(404, "conversation not found")
    return {"id": cid, "messages": messages}


@app.delete("/api/conversations/{cid}")
def del_conv(cid: str, request: Request,
             session: dict = Depends(require_csrf)):
    rate_limit(request)
    if not store.delete_conversation(session["id"], cid):
        raise HTTPException(404, "conversation not found")
    return {"deleted": cid}


def _prepare_chat(request: Request, body: ChatIn, session: dict):
    rate_limit(request)
    # Decide deterministic local replies first so table/cited/uncertain
    # replies do not consume provider budget. They have their own persistent
    # abuse quota. Explicit morphology goes first because the lexical
    # gate's identity pattern would otherwise misread e.g. "What is the
    # imperative of ja in Derja?" as an identity question; morphology
    # declines meaning/translation cues and any text without a morphology
    # cue, so explicit lexical requests still reach the attestation gate.
    # Explicit Derja morphology abstains locally rather than falling
    # through to a provider that could invent forms.
    deterministic = morphology_reply(body.message, body.language)
    if deterministic is None:
        deterministic = gate_reply(body.message, body.language)
    quotas = [("gate", GATE_QUOTA_LIMIT, GATE_QUOTA_WINDOW)
              if deterministic is not None else
              ("provider", PROVIDER_QUOTA_LIMIT, PROVIDER_QUOTA_WINDOW)]
    if body.conversation_id is not None:
        hist = store.get_messages(session["id"], body.conversation_id)
        if hist is None:  # unknown and foreign ids are indistinguishable
            raise HTTPException(404, "conversation not found")
        cid = body.conversation_id
    else:
        quotas.append(("conversation", CONVERSATION_QUOTA_LIMIT,
                       CONVERSATION_QUOTA_WINDOW))
        cid, hist = None, []
    _consume(session, quotas)
    if cid is None:
        cid = store.create_conversation(session["id"], "New conversation")
    user_message_id = store.append_message(
        session["id"], cid, "user", body.message)
    if user_message_id is None:
        raise HTTPException(404, "conversation not found")
    return cid, hist + [{"role": "user", "content": body.message}], deterministic, user_message_id


@app.post("/api/chat")
async def chat(request: Request, body: ChatIn,
               session: dict = Depends(require_csrf)):
    cid, hist, reply, user_message_id = _prepare_chat(request, body, session)
    if reply is None:
        try:
            reply = await provider.chat(_provider_window(hist), body.language)
        except Exception as e:
            store.delete_message(session["id"], cid, user_message_id)
            raise _provider_error(e)
    store.append_message(session["id"], cid, "assistant", reply)
    from .language import detect_language
    return {"conversation_id": cid, "reply": reply,
            "language": detect_language(body.message),
            "provider": provider.name}


@app.post("/api/chat/stream")
async def chat_stream(request: Request, body: ChatIn,
                      session: dict = Depends(require_csrf)):
    cid, hist, deterministic, user_message_id = _prepare_chat(request, body, session)

    async def gen():
        if deterministic is not None:
            store.append_message(session["id"], cid, "assistant", deterministic)
            yield f"data: {json.dumps({'token': deterministic})}\n\n"
            yield f"data: {json.dumps({'done': True, 'conversation_id': cid})}\n\n"
            return
        full = ""
        try:
            async for tok in provider.stream(_provider_window(hist), body.language):
                full += tok
                yield f"data: {json.dumps({'token': tok})}\n\n"
        except Exception:
            if not full:
                store.delete_message(session["id"], cid, user_message_id)
            yield f"data: {json.dumps({'error': 'model provider error — please retry'})}\n\n"
            return
        store.append_message(session["id"], cid, "assistant", full)
        yield f"data: {json.dumps({'done': True, 'conversation_id': cid})}\n\n"

    return StreamingResponse(
        _with_heartbeats(gen()), media_type="text/event-stream",
        headers={"Cache-Control": "no-store, no-transform",
                 "X-Accel-Buffering": "no"})
