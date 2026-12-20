"""Deterministic MAGO morphology engine v1 (existing tables only).

This is exact lookup, not a language model and not rule generation.  It
loads the 180 local conjugation tables, returns stored forms with their
coverage and source, and abstains for unknown, ambiguous or missing forms.
Pattern-only rows are paradigm-derived with recorded uncertainty, so every
result for them is marked provisional.  All rows remain native-review
pending.

Normalisation is intentionally narrow: Unicode NFC, surrounding space and
punctuation, and Latin case-folding.  There is no skeleton, fuzzy, spelling
or cross-script correction, because such correction can select another verb.

One native-review spelling rule is applied to the stored tables
(Ahmed, 2026-12-19): every u in a conjugation form is written o
(odkhol, not udkhul; niktbo, ktibto), except the ou digraph, which
stays ou (nousel, nkoun — Ahmed, same day).  Stored/output forms use o,
while a user-typed u spelling is still accepted as input by retrying the
lookup with u read as o.  Exact canonical spellings always win first, so
the alias can never steal another verb's exact form.
"""

import json
import os
import re
import unicodedata
from collections import defaultdict

TENSES = {
    "past": ("1s", "2s_m", "2s_f", "3s_m", "3s_f", "1p", "2p", "3p"),
    "present": ("1s", "2s_m", "2s_f", "3s_m", "3s_f", "1p", "2p", "3p"),
    "imperative": ("2s_m", "2s_f", "2p"),
}
_REQUIRED = {"verb", "class", "coverage", "forms", "past", "present",
             "imperative", "notes", "paradigm_source"}


class MorphologyDataError(ValueError):
    """The local conjugation tables are missing or malformed."""


def normalize(value):
    return unicodedata.normalize("NFC", str(value or "")).strip(
        " \t\r\n?؟.!،,;:()[]{}\"'“”«»‘’`").casefold()


def _table_candidates():
    here = os.path.dirname(os.path.abspath(__file__))
    out = []
    if os.environ.get("MAGO_MORPHOLOGY_TABLES"):
        out.append(os.environ["MAGO_MORPHOLOGY_TABLES"])
    corpora = []
    if os.environ.get("MAGO_CORPUS_DIR"):
        corpora.append(os.environ["MAGO_CORPUS_DIR"])
    corpora += [os.path.join(here, "..", "..", "..", "corpus"),
                os.path.join(here, "..", "corpus")]
    out += [os.path.join(c, "collection", "conjugation", "tables.jsonl")
            for c in corpora]
    return out


def _alias_variants(key):
    """Old-spelling input variants, tried only after exact matching fails.

    u read as o (niktbu, udkhul), oo read as ou (noosel), the old i
    present-prefix read as o for o-stem verbs (nidkhol -> nodkhol), and
    pre-review i/e read as a for the verbs Ahmed corrected in batch 1
    (shribt/nishreb -> shrabt/nashrab, 3imlit -> 3amlat, nirja3 ->
    narja3).  Output always uses the stored corrected forms.
    """
    variants = {key, key.replace("u", "o"), key.replace("oo", "ou")}
    for variant in list(variants):
        if len(variant) > 2 and variant[0] in "nty" and variant[1] == "i":
            variants.add(variant[0] + "o" + variant[2:])
    for variant in list(variants):
        positions = [i for i, ch in enumerate(variant) if ch in "ie"][:4]
        for mask in range(1, 1 << len(positions)):
            chars = list(variant)
            for bit, pos in enumerate(positions):
                if mask >> bit & 1:
                    chars[pos] = "a"
            variants.add("".join(chars))
    variants.discard(key)
    return variants


class MorphologyEngine:
    def __init__(self, rows):
        self.rows = tuple(rows)
        self._by_lemma = {}
        self._spellings = defaultdict(set)  # spelling -> lemma keys
        seen = {}
        for number, row in enumerate(self.rows, 1):
            self._validate(row, number)
            lemma = normalize(row["verb"])
            for label, value in (("verb", row["verb"]),
                                 ("arabic", row["forms"]["arabic"]),
                                 ("arabizi", row["forms"]["arabizi"])):
                key = (label, normalize(value))
                if key in seen:
                    raise MorphologyDataError(
                        f"duplicate {label} {value!r} on lines {seen[key]} and {number}")
                seen[key] = number
            self._by_lemma[lemma] = row
            spellings = [row["verb"], row["forms"]["arabic"],
                         row["forms"]["arabizi"]]
            spellings += [v for tense in TENSES for v in row[tense].values() if v]
            for spelling in spellings:
                self._spellings[normalize(spelling)].add(lemma)

    @staticmethod
    def _validate(row, number):
        def fail(message):
            raise MorphologyDataError(f"tables.jsonl line {number}: {message}")
        if not isinstance(row, dict) or not _REQUIRED.issubset(row):
            fail("missing required fields")
        if row["coverage"] not in ("full", "pattern-only"):
            fail("coverage must be full or pattern-only")
        for field in ("verb", "class", "notes", "paradigm_source"):
            if not isinstance(row[field], str) or not row[field].strip():
                fail(f"{field} must be a non-empty string")
        if not isinstance(row["forms"], dict) or set(row["forms"]) != {"arabic", "arabizi"}:
            fail("forms must contain exactly arabic and arabizi")
        if any(not isinstance(v, str) or not v.strip() for v in row["forms"].values()):
            fail("stored headword forms must be non-empty strings")
        for tense, slots in TENSES.items():
            if not isinstance(row[tense], dict) or set(row[tense]) != set(slots):
                fail(f"{tense} must contain exactly {', '.join(slots)}")
            if any(v is not None and (not isinstance(v, str) or not v.strip())
                   for v in row[tense].values()):
                fail(f"{tense} slots must be non-empty strings or null")

    @classmethod
    def from_path(cls, path):
        try:
            with open(path, encoding="utf-8") as handle:
                rows = [json.loads(line) for line in handle if line.strip()]
        except (OSError, json.JSONDecodeError) as exc:
            raise MorphologyDataError(f"cannot load morphology tables {path}: {exc}") from exc
        if not rows:
            raise MorphologyDataError(f"morphology tables are empty: {path}")
        return cls(rows)

    @property
    def counts(self):
        return {"verbs": len(self.rows),
                "full": sum(r["coverage"] == "full" for r in self.rows),
                "pattern_only": sum(r["coverage"] == "pattern-only" for r in self.rows),
                "missing_slots": sum(v is None for r in self.rows
                                     for t in TENSES for v in r[t].values())}

    @staticmethod
    def _abstain(reason, **extra):
        return {"status": "abstain", "reason": reason,
                "native_review_pending": True, **extra}

    @staticmethod
    def _result(row, matched):
        return {
            "status": "ok", "matched": matched, "verb": row["verb"],
            "forms": dict(row["forms"]), "class": row["class"],
            "coverage": row["coverage"],
            "provisional": row["coverage"] == "pattern-only",
            "past": dict(row["past"]), "present": dict(row["present"]),
            "imperative": dict(row["imperative"]),
            "paradigm_source": row["paradigm_source"], "notes": row["notes"],
            "native_review_pending": True,
        }

    def lookup(self, query):
        """Exact stored lemma/headword/slot lookup; abstain on collisions.

        A u-spelled query that matches nothing exactly is retried with u
        read as o (niktbu -> niktbo, udkhul -> odkhol), per Ahmed's
        2026-12-19 native-review rule.  Output always uses stored o forms.
        """
        key = normalize(query)
        lemmas = self._spellings.get(key, set())
        if not lemmas:
            for variant in _alias_variants(key):
                lemmas = self._spellings.get(variant, set())
                if lemmas:
                    break
        if not lemmas:
            return self._abstain("unknown", query=str(query or "").strip())
        if len(lemmas) > 1:
            return self._abstain(
                "ambiguous", query=str(query or "").strip(),
                candidates=sorted(self._by_lemma[x]["verb"] for x in lemmas))
        return self._result(self._by_lemma[next(iter(lemmas))], str(query).strip())

    def get_form(self, query, tense, person):
        if tense not in TENSES or person not in TENSES[tense]:
            return self._abstain("invalid_slot", tense=tense, person=person)
        result = self.lookup(query)
        if result["status"] != "ok":
            return result
        value = result[tense][person]
        if value is None:
            return self._abstain("missing_slot", verb=result["verb"],
                                 tense=tense, person=person,
                                 coverage=result["coverage"],
                                 provisional=result["provisional"],
                                 paradigm_source=result["paradigm_source"],
                                 notes=result["notes"])
        return {"status": "ok", "verb": result["verb"], "tense": tense,
                "person": person, "form": value, "coverage": result["coverage"],
                "provisional": result["provisional"],
                "paradigm_source": result["paradigm_source"],
                "native_review_pending": True}

    def validate_form(self, query, tense, person, candidate):
        """Validate one structured claim; this does not police free chat."""
        expected = self.get_form(query, tense, person)
        if expected["status"] != "ok":
            return expected
        # Old-spelled candidates count as the same form (see alias rule).
        cand = normalize(candidate)
        variants = {cand} | _alias_variants(cand)
        return {**expected,
                "valid": normalize(expected["form"]) in variants,
                "candidate": str(candidate or "").strip()}

    def grounding_for(self, query):
        result = self.lookup(query)
        if result["status"] != "ok":
            return None
        lines = [f"Exact local MAGO table for {result['verb']} "
                 f"({result['coverage']}; native review pending). "
                 "Use these spellings exactly; do not invent missing slots."]
        for tense in TENSES:
            lines.append(tense + ": " + ", ".join(
                f"{p}={result[tense][p] or '[not stored]'}" for p in TENSES[tense]))
        return "\n".join(lines)

    def grounding_context(self, text, limit=3):
        """Grounding for unambiguous stored spellings explicitly in text."""
        found, seen = [], set()
        for token in _TOKEN.findall(str(text or "")):
            result = self.lookup(token)
            if result["status"] == "ok" and result["verb"] not in seen:
                seen.add(result["verb"])
                found.append(self.grounding_for(result["verb"]))
                if len(found) >= limit:
                    break
        return "\n\n".join(found) or None


_ENGINE = None
_ENGINE_ERROR = None


def load_engine():
    global _ENGINE, _ENGINE_ERROR
    if _ENGINE is not None:
        return _ENGINE
    if _ENGINE_ERROR is not None:
        raise _ENGINE_ERROR
    errors = []
    for path in _table_candidates():
        path = os.path.abspath(path)
        if os.path.isfile(path):
            try:
                _ENGINE = MorphologyEngine.from_path(path)
                return _ENGINE
            except MorphologyDataError as exc:
                errors.append(str(exc)); break
        else:
            errors.append(f"missing {path}")
    _ENGINE_ERROR = MorphologyDataError("; ".join(errors))
    raise _ENGINE_ERROR


# Explicit request routing, wired into the local API chat path ahead of the
# lexical gate (see main._prepare_chat).  A morphology cue is mandatory:
# merely containing a known verb never intercepts ordinary conversation.
# Meaning/translation cues are declined here so explicit lexical requests
# still belong to the attestation gate, even if a tense word also appears.
_LEXICAL_CUE = re.compile(
    r"\b(?:mean|means|meaning|translation|translate|define|definition|"
    r"signifie|signifier|sens|traduction|traduire|ma3na(?:ha|h)?|"
    r"maana(?:ha|h)?)\b|معنى|معناها|معناه|ترجمة|شنوة\s+معنى|شنية\s+معنى",
    re.IGNORECASE)
_TOKEN = re.compile(r"[A-Za-z0-9]+|[\u0600-\u06ff]+")
_CUE = re.compile(
    r"\b(?:conjugate|conjugation|conjugated|verb\s+table|conjuguer|"
    r"conjugaison|past\s+tense|present\s+tense|imperative(?:\s+form)?|"
    r"passé|présent|impératif)\b|تصريف|صرّف|صرف\s+الفعل|الماضي|المضارع|الأمر",
    re.IGNORECASE)
_DERJA = re.compile(r"\b(?:derja|darija|tunisian|tunisien(?:ne)?)\b|دارجة|تونسي",
                    re.IGNORECASE)
_CANDIDATE_PATTERNS = [
    re.compile(r"\b(?:conjugate|conjuguer)\s+(?:the\s+verb\s+|le\s+verbe\s+)?[\"'“«]?([A-Za-z0-9]+|[\u0600-\u06ff]+)", re.I),
    re.compile(r"\b(?:conjugation|conjugaison|verb\s+table)\s+(?:of|for|de|du)\s+[\"'“«]?([A-Za-z0-9]+|[\u0600-\u06ff]+)", re.I),
    re.compile(r"\b(?:past|present)\s+tense\s+of\s+[\"'“«]?([A-Za-z0-9]+|[\u0600-\u06ff]+)", re.I),
    re.compile(r"\bimperative(?:\s+form)?\s+(?:of|for)\s+[\"'“«]?([A-Za-z0-9]+|[\u0600-\u06ff]+)", re.I),
    re.compile(r"(?:تصريف|صرّف)\s+(?:الفعل\s+)?[\"'«]?([A-Za-z0-9]+|[\u0600-\u06ff]+)"),
]
_STOP = {"the", "a", "an", "verb", "in", "of", "for", "derja", "darija",
         "tunisian", "tunisien", "tunisienne", "le", "la", "de", "du",
         # Cue words themselves: "tense" is also a stored form of nsa.
         "conjugate", "conjugation", "conjugated", "conjuguer", "conjugaison",
         "past", "present", "tense", "imperative", "form", "table", "passé",
         "présent", "impératif", "تصريف", "الماضي", "المضارع", "الأمر"}


def _requested_tenses(text):
    found = []
    if re.search(r"\b(?:past|passé)\b|الماضي", text, re.I): found.append("past")
    if re.search(r"\b(?:present|présent)\b|المضارع", text, re.I): found.append("present")
    if re.search(r"\b(?:imperative|impératif)\b|الأمر", text, re.I): found.append("imperative")
    return found or list(TENSES)


def _render(result, tenses):
    provisional = (" Provisional pattern-only table: paradigm-derived with "
                   "recorded uncertainty, not fully verified."
                   if result["provisional"] else "")
    lines = [f"Stored Tunisian Derja table for {result['verb']} "
             f"({result['forms']['arabic']} / {result['forms']['arabizi']}), "
             f"{result['class']}, coverage: {result['coverage']}.{provisional}"]
    for tense in tenses:
        lines.append(tense.capitalize() + ": " + ", ".join(
            f"{p} {result[tense][p] or '[not stored — I won’t guess]'}"
            for p in TENSES[tense]))
    lines.append(f"Source: {result['paradigm_source']}")
    lines.append(f"Notes: {result['notes']}")
    lines.append("Native-speaker review is still pending.")
    return "\n".join(lines)


def morphology_reply(message, language="auto", engine=None):
    """Deterministic explicit conjugation reply, else None.

    Explicit Derja morphology never falls through to a provider: unknown,
    ambiguous, multi-verb, missing and table-load cases answer locally.
    Without Derja context only an exact stored spelling is intercepted, so
    e.g. French conjugation remains ordinary provider chat.
    """
    text = str(message or "").strip()
    if (not text or "```" in text or not _CUE.search(text)
            or _LEXICAL_CUE.search(text)):
        return None
    derja = bool(_DERJA.search(text))
    try:
        engine = engine or load_engine()
    except MorphologyDataError:
        return ("I can’t load the local Derja conjugation tables, so I won’t "
                "guess verb forms." if derja else None)

    # Exact known spellings in the request, retaining ambiguity.
    hits, ambiguous = {}, []
    for token in _TOKEN.findall(text):
        if normalize(token) in _STOP:
            continue
        result = engine.lookup(token)
        if result["status"] == "ok":
            hits[result["verb"]] = result
        elif result["reason"] == "ambiguous":
            ambiguous.append(result)
    if ambiguous and not hits:
        result = ambiguous[0]
        return (f"“{result['query']}” is ambiguous in the local tables "
                f"({', '.join(result['candidates'])}), so I won’t choose or guess. "
                "Which verb do you mean?")
    if len(hits) > 1:
        return ("That request names more than one stored verb "
                f"({', '.join(sorted(hits))}), so I won’t merge their tables. "
                "Please ask for one verb at a time.")
    if hits:
        result = next(iter(hits.values()))
        tenses = _requested_tenses(text)
        if len(tenses) == 1 and all(result[tenses[0]][p] is None
                                    for p in TENSES[tenses[0]]):
            return (f"The {tenses[0]} of {result['verb']} is not stored in the "
                    "local table, so I won’t guess it. Native-speaker review "
                    "is still pending.")
        return _render(result, tenses)

    if not derja:
        return None  # e.g. French conjugation remains ordinary provider chat
    candidate = None
    quoted = re.search(r"[\"“«']([A-Za-z0-9]+|[\u0600-\u06ff]+)[\"”»']", text)
    if quoted:
        candidate = quoted.group(1)
    else:
        for pattern in _CANDIDATE_PATTERNS:
            match = pattern.search(text)
            if match and normalize(match.group(1)) not in _STOP:
                candidate = match.group(1); break
    if candidate:
        return (f"“{candidate}” is not in the 180 local Derja conjugation "
                "tables, so I won’t invent its forms. That absence does not "
                "prove it is not Derja.")
    return ("Which exact Derja verb do you want conjugated? I can check the "
            "180 local tables rather than guess.")


__all__ = ["MorphologyDataError", "MorphologyEngine", "load_engine",
           "morphology_reply", "normalize", "TENSES"]
