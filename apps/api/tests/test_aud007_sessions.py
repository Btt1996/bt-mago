"""AUD-007 adversarial tests: anonymous sessions, ownership, persistence."""
import itertools
import os
import sys
import threading

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

import app.main as M  # noqa: E402
from app.main import app  # noqa: E402
from app.store import SQLiteStore  # noqa: E402
from conftest import authenticate  # noqa: E402

_ips = itertools.count(1)


class Provider:
    name = "recording"

    def __init__(self):
        self.calls = 0

    async def chat(self, messages, language="auto"):
        self.calls += 1
        return "provider reply"

    async def stream(self, messages, language="auto"):
        self.calls += 1
        yield "provider stream"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    clock = [1_700_000_000.0]
    path = str(tmp_path / "mago.sqlite3")
    monkeypatch.setattr(M, "store", SQLiteStore(path, clock=lambda: clock[0]))
    provider = Provider()
    monkeypatch.setattr(M, "provider", provider)
    M._rate_buckets.clear()
    M._alarm_windows.clear()
    yield clock, path, provider
    M._rate_buckets.clear()


def client(auth=True):
    c = TestClient(app, client=(f"10.7.0.{next(_ips)}", 50000),
                   raise_server_exceptions=False)
    return authenticate(c) if auth else c


def test_unauthenticated_protected_endpoints_are_401(env):
    c = client(auth=False)
    checks = [
        c.get("/api/conversations"),
        c.post("/api/conversations", json={"title": "x"}),
        c.get("/api/conversations/anything"),
        c.delete("/api/conversations/anything"),
        c.post("/api/conversations/anything/rewind"),
        c.post("/api/chat", json={"message": "hello"}),
        c.post("/api/chat/stream", json={"message": "hello"}),
        c.delete("/api/session"),
    ]
    assert [r.status_code for r in checks] == [401] * len(checks)
    assert c.get("/health").status_code == 200
    assert c.get("/api/models").status_code == 200


def test_cookie_is_httponly_and_raw_token_is_not_in_database(env):
    _clock, path, _provider = env
    c = client(auth=False)
    r = c.post("/api/session")
    assert r.status_code == 200
    cookie = r.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert "Path=/api" in cookie
    raw = c.cookies.get("mago_session")
    assert raw and raw not in r.text
    stored = b""
    for suffix in ("", "-wal", "-shm"):
        if os.path.exists(path + suffix):
            stored += open(path + suffix, "rb").read()
    assert raw.encode() not in stored


def test_csrf_and_origin_are_required_for_mutations(env):
    c = client()
    csrf = c.headers.pop("X-CSRF-Token")
    assert c.post("/api/conversations", json={"title": "x"}).status_code == 403
    c.headers["X-CSRF-Token"] = "wrong"
    assert c.post("/api/conversations", json={"title": "x"}).status_code == 403
    c.headers["X-CSRF-Token"] = csrf
    assert c.post("/api/conversations", json={"title": "x"},
                  headers={"Origin": "https://evil.example"}).status_code == 403
    assert c.post("/api/conversations", json={"title": "x"}).status_code == 200


def test_cross_session_access_is_indistinguishable_404(env):
    a, b = client(), client()
    cid = a.post("/api/conversations", json={"title": "private"}).json()["id"]
    assert a.post("/api/chat", json={
        "message": "secret ordinary question", "conversation_id": cid}).status_code == 200
    assert b.get("/api/conversations").json() == []
    for response in [
        b.get(f"/api/conversations/{cid}"),
        b.delete(f"/api/conversations/{cid}"),
        b.post(f"/api/conversations/{cid}/rewind"),
        b.post("/api/chat", json={"message": "hello", "conversation_id": cid}),
        b.post("/api/chat/stream", json={"message": "hello", "conversation_id": cid}),
        b.get("/api/conversations/00000000-0000-4000-8000-000000000000"),
    ]:
        assert response.status_code == 404
        assert response.json() == {"detail": "conversation not found"}
    assert len(a.get(f"/api/conversations/{cid}").json()["messages"]) == 2


def test_malformed_expired_and_revoked_tokens(env):
    clock, _path, _provider = env
    malformed = client(auth=False)
    malformed.cookies.set("mago_session", "not-a-token")
    assert malformed.get("/api/conversations").status_code == 401

    expired = client()
    clock[0] += M.SESSION_TTL_SECONDS + 1
    assert expired.get("/api/conversations").status_code == 401

    revoked = client()
    assert revoked.delete("/api/session").status_code == 200
    assert revoked.get("/api/conversations").status_code == 401


def test_persistence_across_store_restart_and_stream_history(env, monkeypatch):
    clock, path, _provider = env
    c = client()
    cid = c.post("/api/conversations", json={"title": "durable"}).json()["id"]
    with c.stream("POST", "/api/chat/stream", json={
            "message": "ordinary stream", "conversation_id": cid}) as r:
        assert '"done": true' in "".join(r.iter_text())
    # A new store object on the same file is the process-restart boundary.
    monkeypatch.setattr(M, "store", SQLiteStore(path, clock=lambda: clock[0]))
    assert [m["content"] for m in c.get(
        f"/api/conversations/{cid}").json()["messages"]] == [
            "ordinary stream", "provider stream"]
    assert c.get("/api/conversations").json() == [{"id": cid, "messages": 2}]


def test_provider_quota_window_and_gate_does_not_spend_it(env, monkeypatch):
    clock, _path, provider = env
    monkeypatch.setattr(M, "PROVIDER_QUOTA_LIMIT", 1)
    monkeypatch.setattr(M, "PROVIDER_QUOTA_WINDOW", 100)
    monkeypatch.setattr(M, "GATE_QUOTA_LIMIT", 2)
    monkeypatch.setattr(M, "GATE_QUOTA_WINDOW", 100)
    c = client()
    cid = c.post("/api/conversations", json={"title": "q"}).json()["id"]
    for _ in range(2):
        assert c.post("/api/chat", json={
            "message": "What does barcha mean in Tunisian Derja?",
            "conversation_id": cid}).status_code == 200
    assert provider.calls == 0
    assert c.post("/api/chat", json={
        "message": "What does barcha mean in Tunisian Derja?",
        "conversation_id": cid}).status_code == 429  # gate abuse quota
    assert c.post("/api/chat", json={
        "message": "ordinary", "conversation_id": cid}).status_code == 200
    blocked = c.post("/api/chat", json={
        "message": "ordinary again", "conversation_id": cid})
    assert blocked.status_code == 429 and "Retry-After" in blocked.headers
    assert provider.calls == 1
    clock[0] += 100
    assert c.post("/api/chat", json={
        "message": "next window", "conversation_id": cid}).status_code == 200


def test_conversation_quota_is_per_session(env, monkeypatch):
    monkeypatch.setattr(M, "CONVERSATION_QUOTA_LIMIT", 1)
    a, b = client(), client()
    assert a.post("/api/conversations", json={"title": "one"}).status_code == 200
    assert a.post("/api/conversations", json={"title": "two"}).status_code == 429
    assert b.post("/api/conversations", json={"title": "own"}).status_code == 200


def test_session_creation_ip_limit(env, monkeypatch):
    monkeypatch.setattr(M, "SESSION_CREATE_PER_HOUR", 2)
    ip = f"10.7.9.{next(_ips)}"
    clients = [TestClient(app, client=(ip, 50000), raise_server_exceptions=False)
               for _ in range(3)]
    assert [c.post("/api/session").status_code for c in clients] == [200, 200, 429]


def test_concurrent_appends_and_quota_are_transaction_safe(env):
    c = client()
    cid = c.post("/api/conversations", json={"title": "race"}).json()["id"]
    with M.store._connect() as conn:
        owner = conn.execute(
            "SELECT session_id FROM conversations WHERE id=?", (cid,)).fetchone()[0]
    results = []

    def work(i):
        results.append(M.store.consume_quotas(owner, [("race", 5, 100)])[0])
        assert M.store.append_message(owner, cid, "user", f"m{i}") is not None

    threads = [threading.Thread(target=work, args=(i,)) for i in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results.count(True) == 5
    assert len(c.get(f"/api/conversations/{cid}").json()["messages"]) == 12
