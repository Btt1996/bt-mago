"""Deterministic morphology v1: existing 180 tables only, no network."""
import copy
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.morphology import (  # noqa: E402
    MorphologyDataError, MorphologyEngine, load_engine, morphology_reply)

ENGINE = load_engine()


def test_all_tables_load_with_exact_counts():
    assert ENGINE.counts == {"verbs": 180, "full": 135,
                             "pattern_only": 45, "missing_slots": 9}


def test_exact_full_arabizi_arabic_and_stored_slot():
    for query in ("kteb", "KTEB", "كتب", "niktib"):
        result = ENGINE.lookup(query)
        assert result["status"] == "ok" and result["verb"] == "kteb"
        assert result["coverage"] == "full" and result["provisional"] is False
        assert result["native_review_pending"] is True
    assert ENGINE.get_form("kteb", "past", "1s")["form"] == "ktibt"
    assert ENGINE.get_form("kteb", "present", "3p")["form"] == "yiktbo"


def test_o_spelling_stored_u_spelling_accepted_as_input():
    # Ahmed's native-review rule (2026-12-19): every u in a verb form is
    # written o in the tables; u spellings still match as user input.
    for row in ENGINE.rows:
        for tense in ("past", "present", "imperative"):
            assert all("u" not in v.replace("ou", "")
                       for v in row[tense].values() if v)
    assert ENGINE.lookup("niktbu")["verb"] == "kteb"
    assert ENGINE.lookup("udkhul")["verb"] == "dkhel"
    assert ENGINE.lookup("nukhrju")["verb"] == "khrej"
    assert ENGINE.get_form("dkhel", "imperative", "2s_m")["form"] == "odkhol"
    # Present prefix vowel is o too (Ahmed, 2026-12-19): nodkhol, not
    # nidkhol; the old i/u spellings still match as input.
    assert ENGINE.get_form("dkhel", "present", "1s")["form"] == "nodkhol"
    assert ENGINE.get_form("dkhel", "present", "1p")["form"] == "nodkhlo"
    assert ENGINE.lookup("nidkhol")["verb"] == "dkhel"
    assert ENGINE.lookup("nidkhul")["verb"] == "dkhel"
    # Same o-prefix rule confirmed for frak and ftun (Ahmed, 2026-12-19).
    assert ENGINE.get_form("frak", "present", "1s")["form"] == "nofrok"
    assert ENGINE.get_form("ftun", "present", "1s")["form"] == "nofton"
    assert ENGINE.lookup("nifrok")["verb"] == "frak"
    assert ENGINE.lookup("nifton")["verb"] == "ftun"
    # ou digraph stays ou (Ahmed, 2026-12-19); oo input still matches.
    assert ENGINE.get_form("wsel", "present", "1s")["form"] == "nousel"
    assert ENGINE.get_form("ken", "present", "1s")["form"] == "nkoun"
    assert ENGINE.lookup("noosel")["verb"] == "wsel"
    assert ENGINE.get_form("khrej", "present", "1p")["form"] == "nokhrjo"
    assert ENGINE.validate_form("kteb", "present", "1p", "niktbu")["valid"] is True
    assert ENGINE.validate_form("kteb", "present", "1p", "niktbo")["valid"] is True


def test_pattern_only_is_provisional_not_authoritative():
    result = ENGINE.lookup("khrej")
    assert result["coverage"] == "pattern-only" and result["provisional"] is True
    assert "native-speaker confirmation" in result["notes"]


def test_unknown_ambiguous_and_missing_abstain():
    assert ENGINE.lookup("zarghloun") == {
        "status": "abstain", "reason": "unknown",
        "native_review_pending": True, "query": "zarghloun"}
    ambiguous = ENGINE.lookup("7attet")  # stored across two existing verbs
    assert ambiguous["status"] == "abstain" and ambiguous["reason"] == "ambiguous"
    assert set(ambiguous["candidates"]) == {"7att", "7attet"}
    missing = ENGINE.get_form("ja", "imperative", "2s_m")
    assert missing["status"] == "abstain" and missing["reason"] == "missing_slot"
    assert ENGINE.get_form("kteb", "future", "1s")["reason"] == "invalid_slot"


def test_malformed_and_duplicate_data_fail_clearly():
    rows = copy.deepcopy(list(ENGINE.rows[:2]))
    rows[1]["verb"] = rows[0]["verb"]
    with pytest.raises(MorphologyDataError, match="duplicate verb"):
        MorphologyEngine(rows)
    rows = copy.deepcopy(list(ENGINE.rows[:1])); del rows[0]["past"]["1s"]
    with pytest.raises(MorphologyDataError, match="past must contain"):
        MorphologyEngine(rows)


def test_grounding_and_structured_validator_only():
    grounding = ENGINE.grounding_context("Please use kteb correctly")
    assert "1s=ktibt" in grounding and "native review pending" in grounding
    assert ENGINE.validate_form("kteb", "past", "1s", "ktibt")["valid"] is True
    assert ENGINE.validate_form("kteb", "past", "1s", "invented")["valid"] is False
    assert ENGINE.validate_form("ja", "imperative", "2s_m", "x")["status"] == "abstain"


@pytest.mark.parametrize("message,fragment", [
    ("Conjugate kteb in Tunisian Derja", "niktib"),
    ("تصريف كتب بالدارجة", "ktibt"),
    ("What is the past tense of kteb?", "Past:"),
    ("Derja conjugation of khrej", "Provisional pattern-only"),
    ("Conjugate zarghloun in Tunisian Derja", "won’t invent"),
    ("What is the imperative of ja in Derja?", "not stored"),
    ("Conjugate 7attet in Derja", "ambiguous"),
])
def test_explicit_request_helper(message, fragment):
    assert fragment in morphology_reply(message, engine=ENGINE)


@pytest.mark.parametrize("message", [
    "Tell me a story where I kteb a letter.",
    "I kteb every day, what should I write about?",
    "Conjugate aller in French",
    "What is the past tense of write in English?",
    "What does barcha mean in Tunisian Derja?",
])
def test_ordinary_or_lexical_text_not_claimed(message):
    assert morphology_reply(message, engine=ENGINE) is None


def test_batch1_a_verbs_stored_and_old_spellings_accepted():
    engine = ENGINE
    # Ahmed, native review batch 1, 2026-12-19: shrab, 3mal, rja3 all i are a.
    assert engine.lookup("shrab")["past"]["3s_f"] == "sharbat"
    assert engine.lookup("shrab")["present"]["1s"] == "nashrab"
    assert engine.lookup("3mal")["past"]["1p"] == "3malna"
    assert engine.lookup("rja3")["present"]["1s"] == "narja3"
    assert engine.lookup("rja3")["past"]["3s_f"] == "raj3et"
    for old, verb in [("shribt", "shrab"), ("nishreb", "shrab"),
                      ("3imlit", "3mal"), ("nirja3", "rja3")]:
        assert engine.lookup(old)["verb"] == verb
    assert engine.validate_form("shrab", "past", "1s", "shribt")["valid"]


def test_batch2_l3ab_forms(engine=None):
    engine = ENGINE
    assert engine.lookup("l3ab")["past"]["3s_f"] == "la3bat"
    assert engine.lookup("l3ab")["present"]["1s"] == "nal3ab"
    assert engine.lookup("l3ibt")["verb"] == "l3ab"
    assert engine.lookup("nil3eb")["verb"] == "l3ab"
