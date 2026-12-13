"""AUD-030 gate integration: explicit lexical requests only, no network."""
import itertools
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

import app.attestation as A  # noqa: E402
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
    c = authenticate(TestClient(app, client=(f"10.30.0.{next(_ips)}", 50000),
                   raise_server_exceptions=False))
    return c, provider


def ask(client, message):
    c, _ = client
    r = c.post("/api/chat", json={"message": message})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("message,expected", [
    ("What does barcha mean in Tunisian Derja?", "barcha"),
    ('What does "barcha" mean?', "barcha"),
    ("What is the meaning of barcha in Tunisian Derja?", "barcha"),
    ("Translation of barcha in Tunisian?", "barcha"),
    ("Is barcha Tunisian Derja?", "barcha"),
    ("Que signifie barcha en derja tunisienne ?", "barcha"),
    ("Quel est le sens de barcha en derja ?", "barcha"),
    ("ما معنى برشا بالدارجة التونسية؟", "برشا"),
    ("شنوة معنى برشا بالدارجة؟", "برشا"),
    ("chnowa ma3na barcha bel derja?", "barcha"),
    ("برشا شنوة معناها بالدارجة؟", "برشا"),
    ("barcha chnowa ma3naha?", "barcha"),
])
def test_explicit_extraction_matrix(message, expected):
    assert A.extract_lexical_request(message)["expression"] == expected


def test_admitted_exact_is_cited_and_provider_not_called(client):
    data = ask(client, "What does barcha mean in Tunisian Derja?")
    assert "a lot" in data["reply"] and "Sources:" in data["reply"]
    assert "non-native-validated" in data["reply"]
    assert client[1].calls == []
    assert set(data) == {"conversation_id", "reply", "language", "provider"}


def test_skeleton_is_labelled_variant(client):
    data = ask(client, "What does waqtech mean in Derja?")
    assert "spelling-variant match" in data["reply"]
    assert "when" in data["reply"] and client[1].calls == []


def test_skeleton_collision_does_not_choose(client):
    data = ask(client, "What does chkun mean in Derja?")
    assert "more than one" in data["reply"] and "won’t choose" in data["reply"]
    assert client[1].calls == []


def test_not_derja(client):
    data = ask(client, "Is daba a Tunisian Derja word?")
    assert "Moroccan Darija" in data["reply"]
    assert "not as Tunisian Derja" in data["reply"]
    assert client[1].calls == []


@pytest.mark.parametrize("message", [
    "Does zarghloun mean moon in Tunisian Derja?",
    "In Tunisian Derja, zarghloun means moon, right?",
    "What does zarghloun mean in Tunisian Derja?",
])
def test_unattested_and_premise_attack_short_circuit(client, message):
    data = ask(client, message)
    assert "can’t confirm" in data["reply"] and "won’t guess" in data["reply"]
    assert "does not prove" in data["reply"]
    assert client[1].calls == []


def test_false_claim_about_admitted_word_gets_cited_gloss_only(client):
    data = ask(client, "The Tunisian word barcha means spaceship, right?")
    assert "a lot" in data["reply"] and "spaceship" not in data["reply"]
    assert client[1].calls == []


@pytest.mark.parametrize("message", [
    "Hello, who was Mago?",
    "What does photosynthesis mean?",
    "I mean, Tunisia is nice.",
    "Bonjour, comment allez-vous ?",
    "مرحبا، كيف حالك اليوم؟",
    "```\nwhat does barcha mean in Derja?\n```",
    "Is couscous Tunisian?",
    "Is London a Tunisian city?",
    "What does the Tunisian flag mean?",
    "That means the Tunisian team won.",
    "What is the meaning of life in Tunisian culture?",
    "Can you translate this Tunisian article?",
    "Translate hello to Tunisian Derja",
    "What does it mean to be Tunisian?",
])
def test_ordinary_or_general_chat_bypasses(client, message):
    assert ask(client, message)["reply"] == "PROVIDER REPLY"
    assert len(client[1].calls) == 1


def test_ambiguous_derja_request_asks_without_provider(client):
    data = ask(client, "What does that Tunisian word mean?")
    assert "Which Tunisian Derja expression" in data["reply"]
    assert client[1].calls == []


def test_arabic_and_french_replies(client):
    assert "معجم الدارجة" in ask(
        client, "ما معنى برشا بالدارجة التونسية؟")["reply"]
    assert "lexique cité" in ask(
        client, "Que signifie barcha en derja tunisienne ?")["reply"]
    assert client[1].calls == []


def test_stream_shape_history_and_no_provider(client):
    c, provider = client
    with c.stream("POST", "/api/chat/stream", json={
            "message": "What does zarghloun mean in Tunisian Derja?"}) as r:
        body = "".join(r.iter_text())
    frames = [json.loads(line[6:]) for line in body.splitlines()
              if line.startswith("data: ")]
    assert [f.get("done") for f in frames].count(True) == 1
    assert "can’t confirm" in frames[0]["token"]
    assert provider.calls == []
    cid = frames[-1]["conversation_id"]
    history = c.get(f"/api/conversations/{cid}").json()["messages"]
    assert [m["role"] for m in history] == ["user", "assistant"]


def test_lexicon_unavailable_fails_closed_only_for_derja_lexical(client, monkeypatch):
    monkeypatch.setattr(A, "_GATE", None)
    monkeypatch.setattr(A, "_GATE_ERROR", A.GateUnavailable("test missing lexicon"))
    data = ask(client, "What does barcha mean in Tunisian Derja?")
    assert "can’t check" in data["reply"] and "won’t guess" in data["reply"]
    assert client[1].calls == []
    assert ask(client, "Hello, who was Mago?")["reply"] == "PROVIDER REPLY"
