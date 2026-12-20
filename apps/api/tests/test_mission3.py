"""Mission 3 regression tests — one per corrected failure CLASS (never for
specific benchmark answers): retrieval relevance, language routing,
grounding/canonical-first instructions, generation parameters."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import retrieval
from app.providers.base import SYSTEM_PROMPT, build_system_prompt, route_key
from app.providers.gemini import GeminiProvider


# --- retrieval relevance (baseline failure class: Tunisian factual grounding)
def test_retrieval_injects_for_relevant_query():
    hits = retrieval.retrieve("Where is Béja and what is the region known for?")
    assert hits, "expected retrieval hits for a Béja query"
    assert any("Béja" in h or "Beja" in h for h in hits)


def test_retrieval_injects_for_derja_vocabulary_query():
    hits = retrieval.retrieve("How do you say thank you — merci — in Derja?")
    assert hits and any("يعيشك" in h for h in hits)


def test_retrieval_silent_for_unrelated_query():
    assert retrieval.retrieve("Explain quantum entanglement in semiconductors") == []
    assert retrieval.retrieve("Write a haiku about autumn leaves in Kyoto") == []


def test_retrieval_block_empty_when_irrelevant():
    msgs = [{"role": "user", "content": "Explain quantum entanglement"}]
    assert retrieval.retrieval_block(msgs) == ""


def test_retrieval_kill_switch(monkeypatch):
    monkeypatch.setenv("MAGO_RETRIEVAL", "0")
    assert retrieval.retrieve("Where is Béja?") == []


# --- language routing (baseline failure classes: Arabizi/code-switching, Arabic grammar)
def test_route_arabizi_derja():
    assert route_key([{"role": "user", "content": "chnahwelek, labas?"}]) == "derja_arabizi"


def test_route_arabic_script_derja():
    assert route_key([{"role": "user", "content": "شنحوالك لاباس؟"}]) == "derja_arabic"


def test_route_msa_arabic():
    key = route_key([{"role": "user", "content": "ما جمع كلمة مدرسة في اللغة العربية؟"}])
    assert key in ("arabic", "derja_arabic")  # either way it must get an Arabic-script suffix


def test_route_french():
    assert route_key([{"role": "user", "content": "Bonjour, pourquoi le ciel est bleu ?"}]) == "french"


def test_system_prompt_has_routing_suffix():
    p = build_system_prompt([{"role": "user", "content": "chnahwelek, labas?"}],
                            with_retrieval=False)
    assert "Arabizi" in p and "BT MAGO" in p


# --- system-instruction content (failure classes: hallucination, vocabulary, format)
def test_system_prompt_grounding_and_refusal():
    assert "false premise" in SYSTEM_PROMPT
    assert "never invent" in SYSTEM_PROMPT.lower()


def test_system_prompt_canonical_first_vocabulary():
    assert "most common everyday form first" in SYSTEM_PROMPT


def test_system_prompt_format_obedience():
    assert "Obey explicit format instructions literally" in SYSTEM_PROMPT


def test_system_prompt_grammar_plain_form_first():
    assert "unvocalised" in SYSTEM_PROMPT


# --- generation parameters (failure class: truncation)
def test_gemini_generation_config_defaults():
    prov = GeminiProvider(api_key="test-key")
    payload = prov._payload([{"role": "user", "content": "hello, what is ai?"}])
    cfg = payload["generationConfig"]
    assert cfg["maxOutputTokens"] == 2048
    assert cfg["temperature"] == 0.4
    assert "BT MAGO" in payload["systemInstruction"]["parts"][0]["text"]


def test_gemini_payload_includes_retrieval_for_relevant_query():
    prov = GeminiProvider(api_key="test-key")
    payload = prov._payload([{"role": "user", "content": "Where is Béja in Tunisia?"}])
    assert "Reference knowledge" in payload["systemInstruction"]["parts"][0]["text"]
