"""Railway one-origin proof: production fail-closed config, readiness,
SSE heartbeats and bounded rate buckets. Local only, demo/fake providers."""
import asyncio
import os
import sys
import time
from collections import deque

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.main as M  # noqa: E402
from app.main import app  # noqa: E402
from conftest import authenticate  # noqa: E402


# -- production origin validation -------------------------------------------

def test_production_requires_explicit_origins():
    with pytest.raises(RuntimeError):
        M._cors_origins({"MAGO_ENV": "production"})
    with pytest.raises(RuntimeError):
        M._cors_origins({"MAGO_ENV": "production", "MAGO_CORS_ORIGINS": "  "})


@pytest.mark.parametrize("bad", [
    "*",
    "https://*.up.railway.app",
    "http://mago.up.railway.app",          # plain http
    "https://localhost:3000",
    "https://127.0.0.1",
    "https://mago.up.railway.app/",        # trailing slash never matches Origin
    "https://mago.up.railway.app/api",
    "https://user@mago.up.railway.app",
    "mago.up.railway.app",
    "https://mago.up.railway.app,http://localhost:3000",  # one bad spoils all
])
def test_production_rejects_unsafe_origins(bad):
    with pytest.raises(RuntimeError):
        M._cors_origins({"MAGO_ENV": "production", "MAGO_CORS_ORIGINS": bad})


def test_production_accepts_exact_https_origins():
    assert M._cors_origins({
        "MAGO_ENV": "production",
        "MAGO_CORS_ORIGINS": "https://mago.up.railway.app, https://mago.example:8443",
    }) == ["https://mago.up.railway.app", "https://mago.example:8443"]


def test_dev_defaults_unchanged_and_wildcard_ignored():
    assert M._cors_origins({}) == ["http://localhost:3000", "http://127.0.0.1:3000"]
    assert M._cors_origins({"MAGO_CORS_ORIGINS": "*,http://localhost:3000"}) == [
        "http://localhost:3000"]


def test_production_forces_secure_cookie(monkeypatch):
    monkeypatch.setenv("MAGO_ENV", "production")
    monkeypatch.setenv("MAGO_COOKIE_SECURE", "0")  # cannot undo production
    settings = M._cookie_settings()
    assert settings["secure"] is True
    assert settings["httponly"] is True and settings["path"] == "/api"


# -- health / readiness ------------------------------------------------------

def test_health_liveness_and_readyz_database():
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    r = c.get("/readyz")
    assert r.status_code == 200 and r.json() == {"status": "ok", "database": "ok"}


def test_readyz_503_when_database_unavailable(monkeypatch):
    def boom():
        raise RuntimeError("disk gone")
    monkeypatch.setattr(M.store, "ping", boom)
    c = TestClient(app, raise_server_exceptions=False)
    assert c.get("/readyz").status_code == 503
    assert c.get("/health").status_code == 200  # liveness stays up


# -- SSE heartbeats ----------------------------------------------------------

def test_heartbeat_does_not_cancel_slow_provider():
    cancelled = []

    async def slow():
        try:
            await asyncio.sleep(0.22)
            yield "data: one\n\n"
            await asyncio.sleep(0.01)
            yield "data: two\n\n"
        except asyncio.CancelledError:
            cancelled.append(True)
            raise

    async def collect():
        return [item async for item in M._with_heartbeats(slow(), interval=0.05)]

    items = asyncio.run(collect())
    assert cancelled == []  # a timeout must not abort the provider __anext__
    assert [i for i in items if i.startswith("data:")] == ["data: one\n\n", "data: two\n\n"]
    assert items.count(": keepalive\n\n") >= 2
    assert items[0] == ": keepalive\n\n"  # heartbeat before the first token


def test_chat_stream_heartbeats_and_headers(monkeypatch):
    class SlowProvider:
        name = "fake-slow"

        async def stream(self, messages, language="auto"):
            await asyncio.sleep(0.18)
            yield "hello"

    monkeypatch.setattr(M, "provider", SlowProvider())
    monkeypatch.setattr(M, "SSE_HEARTBEAT_SECONDS", 0.05)
    M._rate_buckets.clear()
    c = authenticate(TestClient(app, client=("10.9.0.1", 50000),
                                raise_server_exceptions=False))
    r = c.post("/api/chat/stream",
               json={"message": "tell me a long story about the sea",
                     "language": "english"})
    assert r.status_code == 200, r.text
    assert ": keepalive" in r.text and '"token": "hello"' in r.text
    assert r.headers["cache-control"] == "no-store, no-transform"
    assert r.headers["x-accel-buffering"] == "no"
    M._rate_buckets.clear()


# -- bounded rate buckets ----------------------------------------------------

def test_rate_bucket_sweep_drops_idle_and_caps(monkeypatch):
    monkeypatch.setattr(M, "RATE_BUCKET_CAP", 5)
    now = time.monotonic()
    with M._rate_lock:
        saved = dict(M._rate_buckets)
        M._rate_buckets.clear()
        M._rate_buckets[("api", "idle")] = deque([now - 7200])
        M._rate_buckets[("api", "empty")] = deque()
        for i in range(8):  # all recent, distinct keys: cap must evict oldest
            M._rate_buckets[("api", f"10.0.0.{i}")] = deque([now - 100 + i])
        M._rate_swept_at = 0.0
        M._sweep_rate_buckets(now)
        keys = set(M._rate_buckets)
        M._rate_buckets.clear()
        M._rate_buckets.update(saved)
    assert ("api", "idle") not in keys and ("api", "empty") not in keys
    assert len(keys) == 5
    assert ("api", "10.0.0.7") in keys and ("api", "10.0.0.0") not in keys
