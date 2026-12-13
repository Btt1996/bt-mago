"""AUD-005 fix tests: multi-turn memory in the real product path.

The audit proved the web UI never sent conversation_id, so the model answered
every message context-free and the API's server-side history was dead code.
These tests pin the corrected API contract that the UI now relies on:

- an explicit conversation_id must exist (unknown id -> 404, never a silently
  created empty conversation),
- turn 2 reaches the provider WITH turn 1 in its message list (proven at the
  provider boundary with a recording provider),
- /api/chat and /api/chat/stream behave identically,
- the rewind endpoint (used by Regenerate) drops exactly the last exchange.

Each test uses its own client IP so the AUD-007 rate-limit buckets stay
isolated from the rest of the suite.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient
import app.main as M
from app.main import app
from app.providers.demo import DemoProvider


from conftest import authenticate


def _client(ip: str) -> TestClient:
    return authenticate(TestClient(app, client=(ip, 50000), raise_server_exceptions=False))


class _Recorder:
    """Provider that records exactly what the API hands it, turn by turn."""
    name = "recorder"

    def __init__(self):
        self.calls: list[list[dict]] = []

    async def chat(self, messages, language="auto"):
        self.calls.append([dict(m) for m in messages])
        return f"reply-{len(self.calls)}"

    async def stream(self, messages, language="auto"):
        self.calls.append([dict(m) for m in messages])
        yield f"reply-{len(self.calls)}"


def _swap(provider):
    old = M.provider
    M.provider = provider
    return old


def test_two_turn_memory_chat_provider_receives_turn1():
    rec, c = _Recorder(), _client("10.2.0.1")
    old = _swap(rec)
    try:
        cid = c.post("/api/conversations", json={"title": "mem"}).json()["id"]
        r1 = c.post("/api/chat", json={"message": "My name is Ahmed and my city is Béja",
                                       "conversation_id": cid})
        assert r1.status_code == 200 and r1.json()["reply"] == "reply-1"
        r2 = c.post("/api/chat", json={"message": "What is my name and which city did I say?",
                                       "conversation_id": cid})
        assert r2.status_code == 200 and r2.json()["reply"] == "reply-2"
        # THE proof: on turn 2 the provider received turn 1 (user + assistant)
        # ahead of the new user message — memory at the provider boundary.
        assert [m["role"] for m in rec.calls[1]] == ["user", "assistant", "user"]
        assert rec.calls[1][0]["content"] == "My name is Ahmed and my city is Béja"
        assert rec.calls[1][1]["content"] == "reply-1"
        assert rec.calls[1][2]["content"] == "What is my name and which city did I say?"
        # …and the stored history is the full exchange, in order.
        stored = c.get(f"/api/conversations/{cid}").json()["messages"]
        assert [m["role"] for m in stored] == ["user", "assistant", "user", "assistant"]
    finally:
        _swap(old)


def test_two_turn_memory_stream_matches_chat():
    rec, c = _Recorder(), _client("10.2.0.2")
    old = _swap(rec)
    try:
        cid = c.post("/api/conversations", json={"title": "mem-stream"}).json()["id"]
        with c.stream("POST", "/api/chat/stream",
                      json={"message": "Turn one", "conversation_id": cid}) as r:
            body1 = "".join(r.iter_text())
        with c.stream("POST", "/api/chat/stream",
                      json={"message": "Turn two", "conversation_id": cid}) as r:
            body2 = "".join(r.iter_text())
        assert '"done": true' in body1 and '"done": true' in body2
        # Stream path hands the provider exactly the same context as chat.
        assert [m["role"] for m in rec.calls[1]] == ["user", "assistant", "user"]
        assert rec.calls[1][0]["content"] == "Turn one"
        stored = c.get(f"/api/conversations/{cid}").json()["messages"]
        assert [m["content"] for m in stored] == ["Turn one", "reply-1", "Turn two", "reply-2"]
    finally:
        _swap(old)


def test_unknown_conversation_id_is_404_and_not_created():
    c = _client("10.2.0.3")
    r = c.post("/api/chat", json={"message": "hello", "conversation_id": "no-such-conv"})
    assert r.status_code == 404 and "not found" in r.json()["detail"]
    with c.stream("POST", "/api/chat/stream",
                  json={"message": "hello", "conversation_id": "no-such-conv"}) as rs:
        assert rs.status_code == 404
    assert "no-such-conv" not in [x["id"] for x in c.get("/api/conversations").json()]


def test_chat_without_id_creates_conversation():
    c = _client("10.2.0.4")
    r = c.post("/api/chat", json={"message": "Hello, who was Mago?"})
    assert r.status_code == 200
    cid = r.json()["conversation_id"]
    assert c.get(f"/api/conversations/{cid}").status_code == 200


def test_rewind_drops_last_exchange_only():
    rec, c = _Recorder(), _client("10.2.0.5")
    old = _swap(rec)
    try:
        cid = c.post("/api/conversations", json={"title": "rw"}).json()["id"]
        c.post("/api/chat", json={"message": "one", "conversation_id": cid})
        c.post("/api/chat", json={"message": "two", "conversation_id": cid})
        r = c.post(f"/api/conversations/{cid}/rewind")
        assert r.status_code == 200 and r.json()["removed"] == 2
        stored = c.get(f"/api/conversations/{cid}").json()["messages"]
        assert [m["content"] for m in stored] == ["one", "reply-1"]
        assert c.post("/api/conversations/nope/rewind").status_code == 404
    finally:
        _swap(old)


def test_demo_two_turn_history_stored_end_to_end():
    # Real demo provider over HTTP: replies are canned, but the API must store
    # and return the full two-turn history for the conversation.
    c = _client("10.2.0.6")
    old = _swap(DemoProvider())
    try:
        cid = c.post("/api/conversations", json={"title": "demo-mem"}).json()["id"]
        r1 = c.post("/api/chat", json={"message": "Ahla, chkoun Mago?", "conversation_id": cid})
        r2 = c.post("/api/chat", json={"message": "W chnia 3asmet Tounes?", "conversation_id": cid})
        assert r1.status_code == 200 and r2.status_code == 200
        stored = c.get(f"/api/conversations/{cid}").json()["messages"]
        assert [m["role"] for m in stored] == ["user", "assistant", "user", "assistant"]
        assert stored[0]["content"] == "Ahla, chkoun Mago?"
        assert stored[2]["content"] == "W chnia 3asmet Tounes?"
    finally:
        _swap(old)
