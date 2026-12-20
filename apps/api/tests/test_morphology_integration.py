"""Morphology API integration: explicit conjugation only, no network."""
import itertools
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

import app.main as M  # noqa: E402
from app.main import app  # noqa: E402

_ips = itertools.count(10)


class RecordingProvider:
    name = "recording"

    def __init__(self):
        self.calls = []

    async def chat(self, messages, language="auto"):
        self.calls.append(("chat", messages, language))
        return "PROVIDER REPLY"

    async def stream(self, messages, language="auto"):
        self.calls.append(("stream", messages, language))
        yield "PROVIDER STREAM"


@pytest.fixture()
def client(monkeypatch):
    provider = RecordingProvider()
    monkeypatch.setattr(M, "provider", provider)
    from conftest import authenticate
    c = authenticate(TestClient(app, client=(f"10.31.0.{next(_ips)}", 50000),
                   raise_server_exceptions=False))
    return c, provider


def ask(client, message):
    c, _ = client
    r = c.post("/api/chat", json={"message": message})
    assert r.status_code == 200, r.text
    return r.json()


def test_explicit_full_verb_bypasses_provider(client):
    data = ask(client, "Conjugate kteb in Tunisian Derja")
    assert "ktibt" in data["reply"] and "niktib" in data["reply"]
    assert "coverage: full" in data["reply"]
    assert "Native-speaker review is still pending" in data["reply"]
    assert client[1].calls == []
    assert set(data) == {"conversation_id", "reply", "language", "provider"}


def test_pattern_only_is_visibly_provisional(client):
    data = ask(client, "Derja conjugation of khrej")
    assert "Provisional pattern-only" in data["reply"]
    assert "not fully verified" in data["reply"]
    assert "Native-speaker review is still pending" in data["reply"]
    assert client[1].calls == []


@pytest.mark.parametrize("message,fragment", [
    # Explicit Derja morphology abstains locally: the provider is never
    # given the chance to invent these forms.
    ("Conjugate zarghloun in Tunisian Derja", "won’t invent"),
    ("What is the imperative of ja in Derja?", "not stored"),
    ("Conjugate 7attet in Derja", "ambiguous"),
])
def test_explicit_derja_unknown_missing_ambiguous_stay_local(
        client, message, fragment):
    assert fragment in ask(client, message)["reply"]
    assert client[1].calls == []


@pytest.mark.parametrize("message", [
    "Tell me a story where I kteb a letter.",
    "I kteb every day, what should I write about?",
    "Conjugate aller in French",
    "Hello, who was Mago?",
])
def test_ordinary_or_non_derja_chat_not_hijacked(client, message):
    assert ask(client, message)["reply"] == "PROVIDER REPLY"
    assert len(client[1].calls) == 1


@pytest.mark.parametrize("message", [
    "What does barcha mean in Tunisian Derja?",
    # A tense word does not steal a meaning question from the lexical gate.
    "What does barcha mean in Tunisian Derja past tense?",
])
def test_explicit_lexical_gate_still_works(client, message):
    data = ask(client, message)
    assert "a lot" in data["reply"] and "Sources:" in data["reply"]
    assert "Stored Tunisian Derja table" not in data["reply"]
    assert client[1].calls == []


def test_stream_explicit_conjugation_bypasses_provider(client):
    c, provider = client
    with c.stream("POST", "/api/chat/stream", json={
            "message": "Conjugate kteb in Tunisian Derja"}) as r:
        body = "".join(r.iter_text())
    frames = [json.loads(line[6:]) for line in body.splitlines()
              if line.startswith("data: ")]
    assert [f.get("done") for f in frames].count(True) == 1
    assert "niktib" in frames[0]["token"]
    assert provider.calls == []
    cid = frames[-1]["conversation_id"]
    history = c.get(f"/api/conversations/{cid}").json()["messages"]
    assert [m["role"] for m in history] == ["user", "assistant"]
