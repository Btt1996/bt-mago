#!/usr/bin/env python3
"""MAGO generalisation test — conjugation harness.

Prompts a model with the 6 Tunisian Darija verb paradigms
(corpus/collection/conjugation/paradigms.md) and asks it to conjugate
each held-out verb in benchmark/generalisation/held_out_verbs.jsonl,
then scores exact-match per form against the cited correct forms.

Two conditions:
  (a) pattern-given: the verb's class is supplied in the prompt.
  (b) lemma-only:   only lemma (Arabizi + Arabic) and meaning are
      supplied; the model must infer the class AND conjugate.

Scoring: only non-null gold slots are scored (null gold forms are never
scored). Exact match after light normalisation (strip, lowercase,
collapse whitespace).

Irregular-trap rate: a small rule-based regular-pattern predictor built
from paradigms.md (see regular_predict()) produces, for each verb, the
form the paradigms' REGULAR rules would give. Over irregular verbs'
scored slots where the predictor's form differs from gold, the trap
rate is how often the model's answer equals the regular prediction.
The predictor is validated per class against the regular verbs (held-out
regulars + teaching verbs in tables.jsonl); a class enters the trap rate
only where the predictor is validated (>= 0.80 per-form accuracy on
regular verbs of that class, on the slots it predicts). Classes/slots
the predictor cannot cover fall back to: irregular-vs-regular accuracy
plus a listing of the model's wrong answers on irregular verbs.

Providers: model-agnostic scoring; the live provider here is Gemini
(gemini-3.5-flash-lite, $0 free tier) via httpx. The key comes from
GEMINI_API_KEY, or from the registered AI Studio connector via
dynamic_credentials (same pattern as benchmark/evaluate.py) — the key
is never printed or written to disk.

Discipline: this set is held out from TEACHING. It must never be used
as training/fine-tuning data or added to teaching material. It is NOT
the AUD-030 sealed acceptance set (never read ~/workspace/mago-sealed,
benchmark/mission4/mission4_sealed_questions.jsonl, or sealed60 files,
and never set AUD030_ACCEPTANCE_PATH).

Usage:
  .venv-screen/bin/python benchmark/generalisation/run_test.py --self-test
      # offline: predictor validation + scoring logic on canned answers
  .venv-screen/bin/python benchmark/generalisation/run_test.py --smoke
      # 1 verb x both conditions, live Gemini, no results file
  .venv-screen/bin/python benchmark/generalisation/run_test.py --condition both
      # full baseline: 47 verbs x 2 conditions, ~7s gaps, results to
      # benchmark/generalisation/results/
  .venv-screen/bin/python benchmark/generalisation/run_test.py --condition both --resume
      # resume an interrupted run from results/<run>.partial.jsonl
"""
import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# httpx crashes on bracketed IPv6 entries ([::1]) in NO_PROXY in some sandboxes
# (same workaround as benchmark/evaluate.py).
for _var in ("NO_PROXY", "no_proxy"):
    if _var in os.environ:
        os.environ[_var] = ",".join(
            e for e in os.environ[_var].split(",") if not e.strip().startswith("[")
        )

ROOT = Path(__file__).resolve().parent.parent.parent
GEN_DIR = ROOT / "benchmark" / "generalisation"
HELD_OUT = GEN_DIR / "held_out_verbs.jsonl"
PARADIGMS = ROOT / "corpus" / "collection" / "conjugation" / "paradigms.md"
TABLES = ROOT / "corpus" / "collection" / "conjugation" / "tables.jsonl"
RESULTS_DIR = GEN_DIR / "results"

PAST_SLOTS = ["1s", "2s_m", "2s_f", "3s_m", "3s_f", "1p", "2p", "3p"]
PRES_SLOTS = PAST_SLOTS
IMP_SLOTS = ["2s_m", "2s_f", "2p"]
TENSES = (("past", PAST_SLOTS), ("present", PRES_SLOTS), ("imperative", IMP_SLOTS))

VOWELS = set("aeiou")

DEFAULT_MODEL = "gemini-3.5-flash-lite"
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_DELAY = 7.0
MAX_TOKENS = 2048
TEMPERATURE = 0.0  # deterministic


# --------------------------------------------------------------------------
# normalisation / loading
# --------------------------------------------------------------------------
def norm(s):
    """Light normalisation for exact-match scoring: strip, lowercase,
    collapse whitespace. Digits (2/3/5/7/9) are kept as-is."""
    if s is None:
        return None
    return re.sub(r"\s+", " ", str(s).strip().lower())


def load_verbs(path=HELD_OUT):
    return [
        json.loads(line)
        for line in open(path, encoding="utf-8")
        if line.strip()
    ]


def load_paradigms(path=PARADIGMS):
    return Path(path).read_text(encoding="utf-8")


def meaning_of(record):
    """Meaning gloss for the prompt: the first sentence of the notes
    field only. The notes also carry TRAP descriptions and (for wfe)
    cited forms, which must never reach the model."""
    notes = (record.get("notes") or "").strip()
    first = notes.split(". ")[0].strip()
    if first and not first.endswith("."):
        first += "."
    return first or "(meaning not recorded)"


# --------------------------------------------------------------------------
# prompts
# --------------------------------------------------------------------------
PROMPT_TEMPLATE = """You are conjugating Tunisian Arabic (Derja) verbs. Use ONLY the paradigm rules below. Do not use Moroccan or Algerian forms. Do not use Modern Standard Arabic forms.

<PARADIGMS>
{paradigms}
</PARADIGMS>

Verb: {arabizi} ({arabic}) — meaning: {meaning}
{class_line}
Give the full conjugation in Arabizi (digits 2/3/5/7/9 as in the examples), past / present / imperative, as JSON only, no other text:
{{"past": {{"1s": "...", "2s_m": "...", "2s_f": "...", "3s_m": "...", "3s_f": "...", "1p": "...", "2p": "...", "3p": "..."}}, "present": {{"1s": "...", "2s_m": "...", "2s_f": "...", "3s_m": "...", "3s_f": "...", "1p": "...", "2p": "...", "3p": "..."}}, "imperative": {{"2s_m": "...", "2s_f": "...", "2p": "..."}}}}
If a form does not exist, use null for that slot. Output JSON only."""

CLASS_LINE_GIVEN = (
    "Its verb class is: {cls}. Apply that class's pattern from the paradigms above."
)
CLASS_LINE_LEMMA_ONLY = (
    "Work out which class it belongs to from the paradigms above, then apply that class's pattern."
)


def build_prompt(record, condition, paradigms_text):
    if condition == "pattern-given":
        class_line = CLASS_LINE_GIVEN.format(cls=record["class"])
    elif condition == "lemma-only":
        class_line = CLASS_LINE_LEMMA_ONLY
    else:
        raise ValueError(f"unknown condition: {condition}")
    return PROMPT_TEMPLATE.format(
        paradigms=paradigms_text,
        arabizi=record["forms"]["arabizi"],
        arabic=record["forms"]["arabic"],
        meaning=meaning_of(record),
        class_line=class_line,
    )


# --------------------------------------------------------------------------
# regular-pattern predictor (from paradigms.md only)
# --------------------------------------------------------------------------
def _first_vowel_idx(s):
    for i, ch in enumerate(s):
        if ch in VOWELS:
            return i
    return None


def _drop_last_vowel(s):
    """Remove the last vowel, but only if another vowel remains
    (a single-vowel stem keeps its vowel: 7mar -> 7mar, not 7mr)."""
    idxs = [i for i, ch in enumerate(s) if ch in VOWELS]
    if len(idxs) < 2:
        return s
    i = idxs[-1]
    return s[:i] + s[i + 1:]


def _ccvc_parse(lemma):
    """CCVC-sound stem: one stem vowel V; pre = consonants before V,
    post = consonants (and any later vowels) after V. The 3s_f/3p
    forms move V from between C2-C3 to between C1-C2 (ktib ->
    kitbit/kitbu [S2]). The present/imperative stem takes a prosthetic
    vowel equal to V (iktib, e9bel); the plural stem drops V (ktb)."""
    vi = _first_vowel_idx(lemma)
    if vi is None:
        return None
    v = lemma[vi]
    pre, post = lemma[:vi], lemma[vi + 1:]
    moved = pre[:1] + v + pre[1:] + post
    # Plural stem keeps the prosthetic vowel: 9bel -> e9bl (ne9blu),
    # ktib -> iktb (niktbu). Only the lemma's own vowel is dropped.
    plural_stem = v + lemma[:vi] + lemma[vi + 1:]
    return v, pre, post, moved, plural_stem


def regular_predict(record):
    """Return {(tense, slot): predicted form or None} for the REGULAR
    pattern of the verb's class, from the lemma (record['verb']) and
    paradigms.md only. None = this class/slot has no deterministic
    regular rule in the paradigms (stem vowel is per-verb and must be
    learned, e.g. CCVC present vowel e/o/u, CCVV present -i/-a,
    CVCC-doubled present e/o, hollow shortened/long vowels)."""
    lemma = record["verb"]
    cls = record["class"]
    pred = {(t, s): None for t, slots in TENSES for s in slots}

    def set_past(one, three_f, three_p, one_p=None, two_p=None):
        # shared past suffixes [S2] with the class stem filled in
        for s in ("1s", "2s_m", "2s_f"):
            pred[("past", s)] = one
        pred[("past", "3s_m")] = lemma
        pred[("past", "3s_f")] = three_f
        pred[("past", "1p")] = one_p if one_p is not None else one
        pred[("past", "2p")] = two_p if two_p is not None else one
        pred[("past", "3p")] = three_p

    if cls == "V1/V2-derived":
        drop = _drop_last_vowel(lemma)
        set_past(lemma + "t", drop + "et", drop + "u",
                 one_p=lemma + "na", two_p=lemma + "tu")
        for s in ("1s",):
            pred[("present", s)] = "n" + lemma
        for s in ("2s_m", "2s_f", "3s_f"):
            pred[("present", s)] = "t" + lemma
        pred[("present", "3s_m")] = "y" + lemma
        pred[("present", "1p")] = "n" + drop + "u"
        pred[("present", "2p")] = "t" + drop + "u"
        pred[("present", "3p")] = "y" + drop + "u"
        pred[("imperative", "2s_m")] = lemma
        pred[("imperative", "2s_f")] = lemma
        pred[("imperative", "2p")] = drop + "u"

    elif cls == "CCVC-sound":
        parsed = _ccvc_parse(lemma)
        if parsed is None:
            return pred
        v, pre, post, moved, plural_stem = parsed
        suffix_3sf = "it" if v == "i" else "et"  # kitbit vs 3ebdet
        set_past(lemma + "t", moved + suffix_3sf, moved + "u",
                 one_p=lemma + "na", two_p=lemma + "tu")
        stem = v + lemma  # prosthetic vowel + lemma: iktib, e9bel
        for s in ("1s",):
            pred[("present", s)] = "n" + stem
        for s in ("2s_m", "2s_f", "3s_f"):
            pred[("present", s)] = "t" + stem
        pred[("present", "3s_m")] = "y" + stem
        pred[("present", "1p")] = "n" + plural_stem + "u"
        pred[("present", "2p")] = "t" + plural_stem + "u"
        pred[("present", "3p")] = "y" + plural_stem + "u"
        pred[("imperative", "2s_m")] = stem
        pred[("imperative", "2s_f")] = stem
        pred[("imperative", "2p")] = plural_stem + "u"

    elif cls == "CVCC-doubled":
        # Past inserts -i- before 1s/2s/1p/2p suffixes (7abbit, 7abbina
        # [S1]). Present stem vowel is e or o per verb — not predictable.
        set_past(lemma + "it", lemma + "et", lemma + "u",
                 one_p=lemma + "ina", two_p=lemma + "itu")

    elif cls == "CCVV-final-weak":
        # Past: stem = lemma minus final vowel; 1s/2s -it, 3s_f stem +
        # final vowel + t, 3p stem + final vowel + w (mchit/mchat/mchaw).
        # Present stem ends in -i or -a per verb — not predictable.
        if not lemma or lemma[-1] not in VOWELS:
            return pred
        stem, fv = lemma[:-1], lemma[-1]
        set_past(stem + "it", stem + fv + "t", stem + fv + "w",
                 one_p=stem + "ina", two_p=stem + "itu")

    elif cls == "CVVC-hollow":
        # Past stem shortens before consonant suffixes with a
        # per-verb weakness pair (o,u) / (e,i) / (e,u) — not
        # predictable. Only 3s_m / 3s_f / 3p past are deterministic.
        pred[("past", "3s_m")] = lemma
        pred[("past", "3s_f")] = lemma + "et"
        pred[("past", "3p")] = lemma + "u"

    elif cls == "V3-derived":
        # Grounded in the single teaching exemplar 3awen (Form III):
        # long-vowel stem, regular suffixes; present keeps the stem
        # (n3awen, 3awnt, 3awnet, 3awnna, 3awenu). Single-exemplar
        # validation only — see validate_predictor().
        drop = _drop_last_vowel(lemma)
        set_past(drop + "t", drop + "et", lemma + "u",
                 one_p=drop + "na", two_p=drop + "tu")
        pred[("present", "1s")] = "n" + lemma
        for s in ("2s_m", "2s_f", "3s_f"):
            pred[("present", s)] = "t" + lemma
        pred[("present", "3s_m")] = "y" + lemma
        pred[("present", "1p")] = "n" + lemma + "u"
        pred[("present", "2p")] = "t" + lemma + "u"
        pred[("present", "3p")] = "y" + lemma + "u"
        pred[("imperative", "2s_m")] = lemma
        pred[("imperative", "2s_f")] = lemma
        pred[("imperative", "2p")] = lemma + "u"

    elif cls == "special":
        pass  # no regular pattern (3and is not a verb; tsel/mouch are one-offs)

    return pred


def validate_predictor():
    """Validate the predictor per class on (a) the held-out regular
    verbs (same record convention as the test) and (b) the teaching
    verbs in tables.jsonl, using each teaching record's 3s_m past as
    the input lemma (paradigms.md: the infinitive IS the 3s_m past;
    23/180 teaching headwords differ in spelling from their 3s_m,
    e.g. kteb/ktib, 7ebb/7abb, chouf/shaf — feeding the headword
    would test spelling, not the paradigm rules).

    Returns {class: {held_out: {n, correct, acc}, teaching: {...},
    validated: bool, validation_note: str}}.
    A class is 'validated' for the trap rate iff held-out regular
    accuracy >= 0.80 on the slots it predicts. V3 is validated only
    against the single teaching exemplar 3awen and is flagged as
    single-exemplar."""
    held_out = load_verbs()
    teaching = [
        json.loads(line)
        for line in open(TABLES, encoding="utf-8")
        if line.strip()
    ]
    out = {}
    classes = sorted({r["class"] for r in held_out} | {r.get("class") for r in teaching})
    for cls in classes:
        entry = {}
        # (a) held-out regulars, lemma = record['verb']
        n = correct = 0
        for r in held_out:
            if r["class"] != cls or r["irregular"]:
                continue
            pred = regular_predict(r)
            for tense, slots in TENSES:
                for s in slots:
                    gold = r[tense].get(s)
                    p = pred.get((tense, s))
                    if gold and p:
                        n += 1
                        correct += (norm(p) == norm(gold))
        entry["held_out"] = {"slots": n, "correct": correct,
                             "acc": (correct / n if n else None)}
        # (b) teaching verbs, lemma = 3s_m past
        n = correct = 0
        for r in teaching:
            if r.get("class") != cls:
                continue
            probe = dict(r)
            probe["verb"] = r["past"]["3s_m"]
            pred = regular_predict(probe)
            for tense, slots in TENSES:
                for s in slots:
                    gold = r[tense].get(s)
                    p = pred.get((tense, s))
                    if gold and p:
                        n += 1
                        correct += (norm(p) == norm(gold))
        entry["teaching"] = {"slots": n, "correct": correct,
                             "acc": (correct / n if n else None)}
        acc = entry["held_out"]["acc"]
        if cls == "V3-derived":
            entry["validated"] = (entry["teaching"]["slots"] > 0
                                  and entry["teaching"]["acc"] == 1.0)
            entry["validation_note"] = (
                "single-exemplar: validated only against the teaching "
                "verb 3awen (no regular V3 verb in the held-out set); "
                "V3 trap numbers are provisional")
        elif cls == "special":
            entry["validated"] = False
            entry["validation_note"] = "no regular pattern (special class)"
        else:
            entry["validated"] = acc is not None and acc >= 0.80
            entry["validation_note"] = (
                "validated on held-out regulars"
                if entry["validated"]
                else "NOT validated (>=0.80 on held-out regulars required)")
        out[cls] = entry
    return out


# --------------------------------------------------------------------------
# answer parsing / scoring
# --------------------------------------------------------------------------
def parse_answer(text):
    """Extract the JSON conjugation object from a model reply.
    Returns (parsed_dict_or_None, error_or_None)."""
    if not text:
        return None, "empty reply"
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None, "no JSON object found"
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError as e:
        return None, f"JSON decode error: {e}"
    if not isinstance(data, dict):
        return None, "top-level JSON is not an object"
    return data, None


def score_record(record, answer):
    """Score one verb. Returns a per-verb row dict with per-slot
    results (only non-null gold slots scored), the regular-prediction
    comparison, and the raw answer for audit."""
    row = {
        "verb": record["verb"],
        "class": record["class"],
        "irregular": record["irregular"],
        "evidence": record["evidence"],
        "coverage": record["coverage"],
        "slots": {},
        "n_scored": 0,
        "n_correct": 0,
        "all_correct": False,
        "trap_slots": 0,       # scored slots where gold != regular prediction
        "trap_hits": 0,        # ... and the model answered the regular prediction
        "trap_detail": [],
    }
    pred = regular_predict(record)
    answer = answer or {}
    for tense, slots in TENSES:
        for s in slots:
            gold = record[tense].get(s)
            if not gold:
                continue  # null gold forms are never scored
            row["n_scored"] += 1
            got = (answer.get(tense) or {}).get(s) if isinstance(answer.get(tense), dict) else None
            ok = norm(got) == norm(gold) if got is not None else False
            row["n_correct"] += ok
            slot_row = {"gold": gold, "model": got, "correct": bool(ok)}
            p = pred.get((tense, s))
            if p is not None and norm(p) != norm(gold):
                row["trap_slots"] += 1
                hit = got is not None and norm(got) == norm(p)
                row["trap_hits"] += int(hit)
                slot_row["regular_prediction"] = p
                slot_row["trap_hit"] = bool(hit)
                if not ok:
                    row["trap_detail"].append(
                        f"{tense}.{s}: gold={gold} regular={p} model={got}")
            row["slots"][f"{tense}.{s}"] = slot_row
    row["all_correct"] = row["n_scored"] > 0 and row["n_correct"] == row["n_scored"]
    return row


def aggregate(rows, validation):
    """Aggregates over per-verb rows of one condition. Trap rate is
    computed only over classes whose predictor is validated."""
    scored = sum(r["n_scored"] for r in rows)
    correct = sum(r["n_correct"] for r in rows)
    verbs_correct = sum(r["all_correct"] for r in rows)
    by_class, by_evidence = {}, {}
    for r in rows:
        for key, bucket in (("class", by_class), ("evidence", by_evidence)):
            b = bucket.setdefault(r[key], {"verbs": 0, "verbs_correct": 0,
                                           "slots": 0, "correct": 0})
            b["verbs"] += 1
            b["verbs_correct"] += int(r["all_correct"])
            b["slots"] += r["n_scored"]
            b["correct"] += r["n_correct"]
    for bucket in (by_class, by_evidence):
        for b in bucket.values():
            b["per_form_acc"] = b["correct"] / b["slots"] if b["slots"] else None
            b["per_verb_acc"] = b["verbs_correct"] / b["verbs"] if b["verbs"] else None
    trap_slots = trap_hits = 0
    trap_by_class = {}
    # Provisional trap stats for irregular verbs in NON-validated
    # classes (V3: the 3awen-pattern prediction is exactly the trap
    # the notes describe — "a model applying the V3 (3awen) pattern
    # would produce *7mar" — but the predictor is validated only
    # against the single teaching exemplar 3awen, so these numbers
    # are reported separately and labelled provisional, never merged
    # into the headline trap rate).
    prov_slots = prov_hits = 0
    trap_provisional_by_class = {}
    for r in rows:
        if not r["irregular"]:
            continue
        if validation.get(r["class"], {}).get("validated"):
            tb = trap_by_class.setdefault(r["class"], {"slots": 0, "hits": 0})
            trap_slots += r["trap_slots"]
            trap_hits += r["trap_hits"]
            tb["slots"] += r["trap_slots"]
            tb["hits"] += r["trap_hits"]
        else:
            tb = trap_provisional_by_class.setdefault(
                r["class"], {"slots": 0, "hits": 0})
            prov_slots += r["trap_slots"]
            prov_hits += r["trap_hits"]
            tb["slots"] += r["trap_slots"]
            tb["hits"] += r["trap_hits"]
    for tb in trap_by_class.values():
        tb["rate"] = tb["hits"] / tb["slots"] if tb["slots"] else None
    for tb in trap_provisional_by_class.values():
        tb["rate"] = tb["hits"] / tb["slots"] if tb["slots"] else None
    irr_rows = [r for r in rows if r["irregular"]]
    reg_rows = [r for r in rows if not r["irregular"]]
    def _acc(rs):
        s = sum(r["n_scored"] for r in rs)
        c = sum(r["n_correct"] for r in rs)
        return {"verbs": len(rs), "slots": s, "correct": c,
                "per_form_acc": c / s if s else None,
                "verbs_correct": sum(r["all_correct"] for r in rs),
                "per_verb_acc": (sum(r["all_correct"] for r in rs) / len(rs)) if rs else None}
    return {
        "verbs": len(rows),
        "per_form": {"scored_slots": scored, "correct": correct,
                     "acc": correct / scored if scored else None},
        "per_verb": {"verbs": len(rows), "correct": verbs_correct,
                     "acc": verbs_correct / len(rows) if rows else None},
        "by_class": by_class,
        "by_evidence": by_evidence,
        "irregular": _acc(irr_rows),
        "regular": _acc(reg_rows),
        "trap": {"slots": trap_slots, "hits": trap_hits,
                 "rate": trap_hits / trap_slots if trap_slots else None,
                 "by_class": trap_by_class,
                 "note": "Trap rate counts, over irregular verbs in "
                         "predictor-validated classes, scored slots where "
                         "gold differs from the regular prediction, how "
                         "often the model answered the regular prediction. "
                         "CCVV/CVCC trap slots cover only the slots the "
                         "predictor can determine (past only / 3 past "
                         "slots); present/imperative traps for those "
                         "classes are in the per-verb wrong-answer lists."},
        "trap_provisional": {"slots": prov_slots, "hits": prov_hits,
                 "rate": prov_hits / prov_slots if prov_slots else None,
                 "by_class": trap_provisional_by_class,
                 "note": "Same count, but for irregular verbs in classes "
                         "whose predictor is NOT validated (V3: single "
                         "teaching exemplar 3awen only; special: no "
                         "regular pattern, predicts nothing). Provisional "
                         "— do not merge into the headline trap rate."},
    }


# --------------------------------------------------------------------------
# Gemini provider (httpx only; key never printed)
# --------------------------------------------------------------------------
def get_gemini_key():
    key = os.environ.get("GEMINI_API_KEY")
    if key:
        return key
    sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
    from dynamic_credentials import dynamic_credential_entry
    conn = os.environ.get("MAGO_CONNECTOR", "custom.google-ai-studio")
    return dynamic_credential_entry(conn)["surrogate"]


class GeminiClient:
    def __init__(self, model=DEFAULT_MODEL, delay=DEFAULT_DELAY):
        import httpx  # noqa: F401  (import here so --self-test needs no httpx)
        self.model = model
        self.delay = delay
        self.key = get_gemini_key()

    async def generate(self, prompt, retries=3):
        import httpx
        url = f"{GEMINI_BASE}/models/{self.model}:generateContent"
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": TEMPERATURE,
                "maxOutputTokens": MAX_TOKENS,
            },
        }
        headers = {"X-Goog-Api-Key": self.key, "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=120) as client:
            for attempt in range(retries + 1):
                r = await client.post(url, headers=headers, json=payload)
                if r.status_code == 429 and attempt < retries:
                    wait = 60 * (attempt + 1)
                    print(f"  429 rate window — waiting {wait}s (attempt {attempt + 1}/{retries})",
                          flush=True)
                    await asyncio.sleep(wait)
                    continue
                r.raise_for_status()
                data = r.json()
                parts = ((data.get("candidates") or [{}])[0]
                         .get("content", {}).get("parts", []))
                return "".join(p.get("text", "") for p in parts)
        raise RuntimeError("unreachable")


# --------------------------------------------------------------------------
# run
# --------------------------------------------------------------------------
async def run_condition(client, verbs, condition, paradigms_text,
                        out_rows, partial_path, run_tag, write_partial=True):
    # Rows recorded as errors are retried on resume; finished rows skip.
    done = {(r["verb"], r["condition"]) for r in out_rows if "error" not in r}
    for i, record in enumerate(verbs):
        key = (record["verb"], condition)
        if key in done:
            print(f"[{condition}] {record['verb']} — already done, skipped", flush=True)
            continue
        if i and client.delay:
            await asyncio.sleep(client.delay)
        prompt = build_prompt(record, condition, paradigms_text)
        try:
            text = await client.generate(prompt)
        except Exception as e:  # noqa: BLE001 — record and continue
            row = score_record(record, {})
            row.update({"condition": condition, "model": client.model,
                        "error": str(e)[:300], "raw_answer": None,
                        "prompt_chars": len(prompt)})
            out_rows.append(row)
            if write_partial:
                _append_partial(partial_path, row)
            print(f"[{condition}] {record['verb']} ERROR {str(e)[:120]}", flush=True)
            continue
        answer, err = parse_answer(text)
        row = score_record(record, answer or {})
        row.update({"condition": condition, "model": client.model,
                    "parse_error": err, "raw_answer": text,
                    "prompt_chars": len(prompt)})
        out_rows.append(row)
        if write_partial:
            _append_partial(partial_path, row)
        print(f"[{condition}] {record['verb']} "
              f"{row['n_correct']}/{row['n_scored']} "
              f"{'ALL-CORRECT' if row['all_correct'] else ''}"
              + (f" parse_error={err}" if err else ""), flush=True)
    return out_rows


def _append_partial(partial_path, row):
    with open(partial_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_partial(partial_path):
    rows = []
    if Path(partial_path).exists():
        rows = [json.loads(l) for l in open(partial_path, encoding="utf-8") if l.strip()]
    return rows


async def main_async(args):
    verbs = load_verbs()
    paradigms_text = load_paradigms()
    validation = validate_predictor()
    print("predictor validation (per class):")
    for cls, v in validation.items():
        print(f"  {cls}: held-out {v['held_out']['correct']}/{v['held_out']['slots']} "
              f"({v['held_out']['acc'] if v['held_out']['acc'] is not None else '-'}) | "
              f"teaching {v['teaching']['correct']}/{v['teaching']['slots']} | "
              f"validated={v['validated']} — {v['validation_note']}", flush=True)

    if args.self_test:
        return run_self_test(verbs, paradigms_text, validation)

    client = GeminiClient(model=args.model, delay=args.delay)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_tag = f"{args.model}_{ts}"
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    partial_path = RESULTS_DIR / f"{run_tag}.partial.jsonl"

    conditions = []
    if args.condition in ("pattern-given", "both"):
        conditions.append("pattern-given")
    if args.condition in ("lemma-only", "both"):
        conditions.append("lemma-only")
    if args.smoke:
        verbs = verbs[:1]
        conditions = conditions or ["pattern-given", "lemma-only"]

    out_rows = []
    if args.resume:
        # find the newest partial file for this model
        cands = sorted(RESULTS_DIR.glob(f"{args.model}_*.partial.jsonl"))
        if cands:
            partial_path = cands[-1]
            out_rows = load_partial(partial_path)
            # error rows are retried, not kept: drop them and rewrite
            # the partial so it cannot carry a stale error row forward
            kept = [r for r in out_rows if "error" not in r]
            dropped = len(out_rows) - len(kept)
            out_rows = kept
            with open(partial_path, "w", encoding="utf-8") as f:
                for r in out_rows:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            print(f"resuming from {partial_path} ({len(out_rows)} rows, "
                  f"{dropped} error rows dropped for retry)", flush=True)

    for ci, condition in enumerate(conditions):
        if ci and client.delay:
            await asyncio.sleep(client.delay)
        await run_condition(client, verbs, condition, paradigms_text,
                            out_rows, partial_path, run_tag,
                            write_partial=not args.smoke)

    if args.smoke:
        print("smoke test done (no results file written)")
        return 0

    results = {
        "model": args.model,
        "conditions": conditions,
        "timestamp_utc": ts,
        "paradigms_sha256": hashlib.sha256(paradigms_text.encode()).hexdigest(),
        "paradigms_path": "corpus/collection/conjugation/paradigms.md",
        "held_out_path": "benchmark/generalisation/held_out_verbs.jsonl",
        "prompt_template": PROMPT_TEMPLATE,
        "temperature": TEMPERATURE,
        "max_output_tokens": MAX_TOKENS,
        "delay_s": args.delay,
        "predictor_validation": validation,
        "what_this_measures": (
            "Prompted Gemini with the paradigms in context — NOT a "
            "fine-tune, NOT a model that learned anything. Re-running "
            "against Gemini is fine (it does not learn between runs), "
            "but the set must still never enter training data."),
        "aggregates": {},
        "per_verb": out_rows,
    }
    for condition in conditions:
        rows = [r for r in out_rows if r["condition"] == condition]
        results["aggregates"][condition] = aggregate(rows, validation)
        agg = results["aggregates"][condition]
        print(f"== {condition}: per-form "
              f"{agg['per_form']['correct']}/{agg['per_form']['scored_slots']} "
              f"({100 * agg['per_form']['acc']:.1f}%) | per-verb "
              f"{agg['per_verb']['correct']}/{agg['per_verb']['verbs']} "
              f"({100 * agg['per_verb']['acc']:.1f}%) | trap "
              f"{agg['trap']['hits']}/{agg['trap']['slots']} "
              f"({100 * agg['trap']['rate']:.1f}%)" if agg['trap']['rate'] is not None else
              f"== {condition}: per-form "
              f"{agg['per_form']['correct']}/{agg['per_form']['scored_slots']} "
              f"({100 * agg['per_form']['acc']:.1f}%) | per-verb "
              f"{agg['per_verb']['correct']}/{agg['per_verb']['verbs']} "
              f"({100 * agg['per_verb']['acc']:.1f}%) | trap n/a", flush=True)

    out_path = RESULTS_DIR / f"{run_tag}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"results written to {out_path}", flush=True)
    return 0


def run_self_test(verbs, paradigms_text, validation):
    """Offline checks: prompt rendering, parsing, scoring, trap
    accounting — no network. Returns exit code."""
    print("== self-test (offline)")
    failures = []

    # 1. prompts render and leak nothing (no TRAP text, no gold forms in
    # the verb-specific part after </PARADIGMS> — the shared paradigm
    # text legitimately contains its own worked examples)
    for cond in ("pattern-given", "lemma-only"):
        for r in verbs:
            p = build_prompt(r, cond, paradigms_text)
            verb_part = p.split("</PARADIGMS>", 1)[1]
            if "TRAP" in p:
                failures.append(f"{r['verb']} {cond}: prompt leaks TRAP text")
            for tense, slots in TENSES:
                for s in slots:
                    gold = r[tense].get(s)
                    # the lemma itself is the input, so a gold form
                    # equal to the lemma is not a leak
                    if gold and gold != r["verb"] and re.search(
                            rf"(?<![a-z0-9]){re.escape(gold)}(?![a-z0-9])", verb_part):
                        failures.append(f"{r['verb']} {cond}: prompt leaks gold {tense}.{s}={gold}")
            if cond == "lemma-only" and r["class"] in verb_part:
                failures.append(f"{r['verb']} lemma-only: prompt leaks class")
            if cond == "pattern-given" and r["class"] not in verb_part:
                failures.append(f"{r['verb']} pattern-given: class missing from prompt")
    print(f"  prompt leak check: {len(verbs) * 2} prompts rendered")

    # 2. perfect-answer scoring: gold as answer scores 100% everywhere
    rows = []
    for r in verbs:
        row = score_record(r, {t: dict(r[t]) for t, _ in TENSES})
        rows.append(row)
        if not row["all_correct"] or row["n_correct"] != row["n_scored"]:
            failures.append(f"{r['verb']}: gold-as-answer did not score 100%")
        if r["irregular"] and row["trap_hits"]:
            failures.append(f"{r['verb']}: gold-as-answer counted as trap hit")
    agg = aggregate(rows, validation)
    if agg["per_form"]["acc"] != 1.0 or agg["per_verb"]["acc"] != 1.0:
        failures.append("gold-as-answer aggregate not 100%")
    if agg["trap"]["hits"] != 0:
        failures.append("gold-as-answer trap hits != 0")
    print(f"  gold-as-answer: per-form 100%, per-verb 100%, trap 0/{agg['trap']['slots']}")

    # 3. regular-prediction-as-answer: trap hits must equal trap slots
    rows = []
    for r in verbs:
        pred = regular_predict(r)
        answer = {}
        for tense, slots in TENSES:
            answer[tense] = {}
            for s in slots:
                p = pred.get((tense, s))
                answer[tense][s] = p if p is not None else r[tense].get(s)
        rows.append(score_record(r, answer))
    agg = aggregate(rows, validation)
    if agg["trap"]["slots"] and agg["trap"]["hits"] != agg["trap"]["slots"]:
        failures.append(f"regular-as-answer: trap hits {agg['trap']['hits']} != slots {agg['trap']['slots']}")
    print(f"  regular-as-answer: trap {agg['trap']['hits']}/{agg['trap']['slots']} "
          f"(all trap slots hit, as expected)")

    # 4. parsing
    good, err = parse_answer('here is the conjugation:\n{"past": {"1s": "x"}} trailing')
    if err or good != {"past": {"1s": "x"}}:
        failures.append(f"parse of wrapped JSON failed: {err}")
    _, err = parse_answer("no json here")
    if not err:
        failures.append("parse of non-JSON should fail")
    _, err = parse_answer('{"past": }')
    if not err:
        failures.append("parse of broken JSON should fail")
    print("  parse checks ok")

    # 5. null gold never scored (mouch: 11 null slots, 8 scored)
    mouch = next(r for r in verbs if r["verb"] == "mouch")
    row = score_record(mouch, {t: dict(mouch[t]) for t, _ in TENSES})
    if row["n_scored"] != 8:
        failures.append(f"mouch scored slots {row['n_scored']} != 8")
    print(f"  mouch: {row['n_scored']} scored slots (11 nulls unscored)")

    # 6. predictor validation summary
    for cls, v in validation.items():
        print(f"  validation {cls}: held-out {v['held_out']['correct']}/"
              f"{v['held_out']['slots']} teaching {v['teaching']['correct']}/"
              f"{v['teaching']['slots']} validated={v['validated']}")

    if failures:
        print("SELF-TEST FAILURES:")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("SELF-TEST PASSED")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--condition", default="both",
                    choices=["pattern-given", "lemma-only", "both"])
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--delay", type=float, default=DEFAULT_DELAY,
                    help="seconds between calls (default 7, Gemini free tier)")
    ap.add_argument("--self-test", action="store_true",
                    help="offline checks only, no network")
    ap.add_argument("--smoke", action="store_true",
                    help="1 verb x both conditions, live, no results file")
    ap.add_argument("--resume", action="store_true",
                    help="resume from newest partial results file for this model")
    args = ap.parse_args()
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    sys.exit(main())
