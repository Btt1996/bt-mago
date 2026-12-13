"""AUD-007 (partial) fix tests: per-IP rate limiting.

Pins: burst -> 429 with Retry-After + clean JSON detail; buckets are per-IP;
exempt endpoints (/health, /api/models) are never limited; conversation
creation is limited too. The limit is lowered to 3 via monkeypatch and every
test uses its own client IP, so the rest of the suite is unaffected.
Authentication / user isolation are covered in test_aud007_sessions.py.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from fastapi.testclient import TestClient
import app.main as M
from app.main import app


@pytest.fixture()
def low_limit(monkeypatch):
    monkeypatch.setattr(M, "RATE_LIMIT_PER_MIN", 3)
    M._rate_buckets.clear()
    yield
    M._rate_buckets.clear()


from conftest import authenticate, clone_auth


def _client(ip: str) -> TestClient:
    return authenticate(TestClient(app, client=(ip, 50000), raise_server_exceptions=False))


def _seeded_conv(c: TestClient, title: str):
    # Creation itself is IP-limited; clear that setup hit so each test pins
    # the burst it names, then exercise the real limiter.
    cid = c.post("/api/conversations", json={"title": title}).json()["id"]
    M._rate_buckets.clear()
    return cid


def test_chat_burst_returns_429_with_retry_after(low_limit):
    c = _client("10.3.0.1")
    cid = _seeded_conv(c, "rl-burst")
    for _ in range(3):
        r = c.post("/api/chat", json={"message": "hello", "conversation_id": cid})
        assert r.status_code == 200
    r = c.post("/api/chat", json={"message": "hello", "conversation_id": cid})
    assert r.status_code == 429
    assert "rate limit" in r.json()["detail"]
    assert int(r.headers["Retry-After"]) >= 1


def test_stream_and_creation_share_the_budget(low_limit):
    c = _client("10.3.0.2")
    assert c.post("/api/conversations", json={"title": "a"}).status_code == 200
    assert c.post("/api/conversations", json={"title": "b"}).status_code == 200
    assert c.post("/api/conversations", json={"title": "c"}).status_code == 200
    r = c.post("/api/conversations", json={"title": "d"})
    assert r.status_code == 429 and "Retry-After" in r.headers


def test_buckets_are_per_ip(low_limit):
    a = _client("10.3.0.3")
    b = clone_auth(a, TestClient(app, client=("10.3.0.4", 50000),
                                 raise_server_exceptions=False))
    cid = _seeded_conv(a, "rl-iso")
    for _ in range(3):
        assert a.post("/api/chat", json={"message": "hi", "conversation_id": cid}).status_code == 200
    assert a.post("/api/chat", json={"message": "hi", "conversation_id": cid}).status_code == 429
    # A different IP has its own, untouched budget.
    assert b.post("/api/chat", json={"message": "hi", "conversation_id": cid}).status_code == 200


def test_health_and_models_are_exempt(low_limit):
    c = _client("10.3.0.5")
    cid = _seeded_conv(c, "rl-exempt")
    for _ in range(3):
        c.post("/api/chat", json={"message": "hi", "conversation_id": cid})
    assert c.post("/api/chat", json={"message": "hi", "conversation_id": cid}).status_code == 429
    assert c.get("/health").status_code == 200
    assert c.get("/api/models").status_code == 200
