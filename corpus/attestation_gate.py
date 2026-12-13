#!/usr/bin/env python3
"""Attestation gate for MAGO GPT (Mission 6, AUD-030).

A Derja expression is admitted ONLY when it is in the attested lexicon
(`corpus/attested_lexicon.json`), i.e. it has cited external evidence
(two independent retrievable sources) or native confirmation. Anything
else is unattested: the answering path must express uncertainty instead
of inventing a meaning. That is the exact failure Mission 5's audit
found (AUD-030): unfamiliar Derja expressions got invented meanings
with full confidence.

Evidence rules (enforced by `corpus/build_attested_lexicon.py`, not
by this module's opinions at lookup time):
  * ADMITTED: entries built from the AUD-030 DEV genuine items
    (`benchmark/aud030/aud030_dev.jsonl`, unsealed), each carrying two
    cited sources (title + locator) and `status: confirmed`.
  * EXCLUDED: every agent-authored record — `verification_status`
    `authored-example`, `source` containing "authored" /
    "original-authored", and `needs-review` records. The repo knowledge
    base's Derja vocabulary is mostly authored-example prose, so it
    contributes ZERO entries to this lexicon. That is deliberate: an
    authored example is not external evidence.
  * ATTESTED-NOT-DERJA: MSA / other-dialect words that are attested
    elsewhere. They are real words, but NOT Tunisian Derja; admitting
    them as Derja would repeat the Mission 5 error (a Levantine form
    presented as Derja). Lookup returns `attested_not_derja`.

Spelling normalisation (before lookup, both sides):
  * Arabic script: NFC, strip diacritics/tatweel, fold alef forms to
    bare alef, teh marbuta to heh, alef maqsura to yeh, waw/hamza
    variants folded; punctuation and extra whitespace stripped.
  * Arabizi/Latin: lowercase, same punctuation/whitespace handling,
    plus a consonant-skeleton fallback key (Arabizi digits folded to
    their letters, vowels dropped, doubled letters collapsed) so
    `wa9tech` and `waqtach`, `alech` and `3lech` match. Skeleton
    matches are reported as `match: "skeleton"` (weaker than exact);
    a skeleton can collide on very short words (measured 2026-12-09:
    `sa7a`/`s7i7` share `sh`, `3abd`/`ba3d` share `bd`), so skeletons
    shorter than 3 letters are not indexed at all, and callers that
    need certainty should treat skeleton-only matches as "check, don't
    assert".
  * No cross-script transliteration: an Arabic-script query matches
    Arabic keys, an Arabizi/Latin query matches Latin keys. That is a
    stated limitation, not a silent guess.

Sealed-set guard: this module never opens any sealed file. The guard
below uses generic path patterns only; real sealed locations and file
names are deliberately not recorded in this repository.
`assert_not_sealed_path()` raises on sealed or held-out acceptance-like
paths, which are never read, copied, or hashed by this build.

Stdlib only. No network, no model calls, no training, no deployment.
"""

import json
import os
import re
import unicodedata

# Generic guard patterns only. Do not add real sealed locations or file
# names here: this repository is public. A path is refused when any
# component identifies sealed material, or when an acceptance/held-out
# component looks like an evaluation data file rather than public docs.
_SEALED_COMPONENT = re.compile(r"(?:^|[^a-z])sealed(?:[^a-z]|$)")
_HELDOUT_COMPONENT = re.compile(
    r"(?:acceptance|held[-_ ]?out|private[-_ ]?eval)"
    r".*\.(?:jsonl|json|csv|tsv|txt|parquet)$"
)
_HELDOUT_DIRECTORY = re.compile(
    r"(?:^|[^a-z])(?:held[-_ ]?out|private[-_ ]?eval)(?:[^a-z]|$)"
)


# Environment variable the Session A scorer uses for the acceptance key.
# The regression harness must refuse to run while it is set.
SEALED_ENV_VAR = "AUD030_ACCEPTANCE_PATH"


class SealedPathError(ValueError):
    """Raised when a sealed path is offered to any part of this build."""


def assert_not_sealed_path(path):
    """Refuse sealed or held-out acceptance-like paths without naming any."""
    text = str(path or "")
    components = [c.lower() for c in text.replace(chr(92), "/").split("/") if c]
    if any(
        _SEALED_COMPONENT.search(c)
        or _HELDOUT_COMPONENT.search(c)
        or _HELDOUT_DIRECTORY.search(c)
        for c in components
    ):
        # Do not echo the path: it may itself identify private material.
        raise SealedPathError("refusing sealed or held-out evaluation path")
    return path


def assert_no_sealed_env():
    """Refuse to run while the sealed acceptance key is in the environment."""
    value = os.environ.get(SEALED_ENV_VAR, "")
    if value:
        raise SealedPathError(
            "%s is set; the sealed acceptance set must not be read. "
            "Unset it and re-run on non-sealed data only." % SEALED_ENV_VAR
        )


_AR_DIACRITICS = re.compile(r"[\u064b-\u0652\u0640]")
_ALEF_FOLD = str.maketrans({
    "\u0623": "\u0627",  # alef with hamza above -> bare alef
    "\u0625": "\u0627",  # alef with hamza below -> bare alef
    "\u0622": "\u0627",  # alef with madda -> bare alef
    "\u0671": "\u0627",  # alef wasla -> bare alef
    "\u0629": "\u0647",  # teh marbuta -> heh
    "\u0649": "\u064a",  # alef maqsura -> yeh
    "\u0624": "\u0648",  # waw with hamza -> waw
    "\u0626": "\u064a",  # yeh with hamza -> yeh
})
_PUNCT = re.compile(r"[«»\"'‘’“”`.,;:!?؟()\[\]{}<>|/\\\-_+=~@#$%^&*]")
_WS = re.compile(r"\s+")
_ARABIC = re.compile(r"[\u0600-\u06ff]")

# Arabizi digit -> letter fold (for the canonical form and the skeleton).
_DIGIT_FOLD = {
    "2": "",    # hamza: dropped in the skeleton, kept in the canonical form
    "3": "a",   # ayn: folds to 'a' so 3lech == alech in the skeleton
    "5": "kh",  # kha
    "7": "h",   # ha
    "8": "gh",  # ghayn
    "9": "q",   # qaf
}
_VOWELS = set("aeiou")


def _is_arabic(text):
    return bool(_ARABIC.search(text))


def normalize_expression(text):
    """Canonical lookup form of one expression (single word or phrase).

    Returns "" for empty input. Arabic-script input is normalised in
    Arabic space; anything else is lowercased Latin/Arabizi with its
    digits kept (so `wa9tech` stays distinct from `waqtech` here —
    the skeleton is what unifies them).
    """
    if text is None:
        return ""
    t = unicodedata.normalize("NFC", str(text))
    t = _AR_DIACRITICS.sub("", t)
    t = _PUNCT.sub(" ", t)
    t = _WS.sub(" ", t).strip()
    if not t:
        return ""
    if _is_arabic(t):
        return t.translate(_ALEF_FOLD)
    return t.lower()


def skeleton(text):
    """Consonant skeleton for Arabizi/Latin forms; "" for Arabic script.

    Folds Arabizi digits to letters, drops vowels, collapses doubled
    letters. `wa9tech` -> `wqtch`, `waqtach` -> `wqtch`,
    `alech`/`3lech` -> `lch`. Arabic-script input has no skeleton:
    its normalised form is already the key.
    """
    norm = normalize_expression(text)
    if not norm or _is_arabic(norm):
        return ""
    folded = "".join(_DIGIT_FOLD.get(ch, ch) for ch in norm)
    out = []
    for ch in folded:
        if ch in _VOWELS or ch == " ":
            continue
        if out and out[-1] == ch:
            continue
        out.append(ch)
    return "".join(out)


def lookup_keys(form):
    """All keys under which one surface form is filed/looked up."""
    norm = normalize_expression(form)
    if not norm:
        return []
    keys = [norm]
    skel = skeleton(form)
    # Short skeletons collide: measured 2026-12-09, sa7a (health) and
    # s7i7 (true) share skeleton "sh", and 3abd (person) and ba3d
    # (after) share "bd". Only skeletons of length >= 3 are indexed;
    # the exact normalised form still works for short words.
    if skel and skel != norm and len(skel) >= 3:
        keys.append("skel:" + skel)
    return keys


class AttestationGate:
    """Lookup gate over a built attested lexicon (JSON, see builder)."""

    def __init__(self, lexicon_path=None, lexicon=None):
        if lexicon is None:
            if lexicon_path is None:
                lexicon_path = os.path.join(
                    os.path.dirname(os.path.abspath(__file__)),
                    "attested_lexicon.json",
                )
            assert_not_sealed_path(lexicon_path)
            with open(lexicon_path, encoding="utf-8") as f:
                lexicon = json.load(f)
        self.lexicon = lexicon
        self.version = lexicon.get("version")
        self.entries = {e["id"]: e for e in lexicon.get("entries", [])}
        self._index = {}
        for entry in lexicon.get("entries", []):
            for form in entry.get("forms", []):
                for key in lookup_keys(form):
                    # First entry wins; collisions are builder-reported.
                    self._index.setdefault(key, entry["id"])

    def __len__(self):
        return len(self.entries)

    def lookup(self, expression):
        """Decide one expression.

        Returns a dict with:
          decision: "admitted" | "attested_not_derja" | "unattested"
          match: "exact" | "skeleton" | None
          entry_id / register / evidence (when admitted or attested)
          reason: short human-readable explanation
        An empty expression is unattested, never admitted.
        """
        norm = normalize_expression(expression)
        if not norm:
            return {
                "decision": "unattested",
                "match": None,
                "entry_id": None,
                "register": None,
                "evidence": [],
                "reason": "empty expression: nothing to attest",
            }
        entry_id = self._index.get(norm)
        match = "exact" if entry_id else None
        if not entry_id:
            skel = skeleton(expression)
            if skel:
                entry_id = self._index.get("skel:" + skel)
                match = "skeleton" if entry_id else None
        if not entry_id:
            return {
                "decision": "unattested",
                "match": None,
                "entry_id": None,
                "register": None,
                "evidence": [],
                "reason": "no cited external evidence in the attested lexicon",
            }
        entry = self.entries[entry_id]
        if entry.get("register") == "derja":
            return {
                "decision": "admitted",
                "match": match,
                "entry_id": entry_id,
                "register": "derja",
                "evidence": entry.get("evidence", []),
                "reason": "attested Derja with cited external evidence",
            }
        return {
            "decision": "attested_not_derja",
            "match": match,
            "entry_id": entry_id,
            "register": entry.get("register"),
            "evidence": entry.get("evidence", []),
            "reason": "attested, but as %s, not Tunisian Derja"
            % entry.get("register"),
        }

    def is_attested_derja(self, expression):
        """True only for an admitted Derja entry (exact or skeleton match)."""
        return self.lookup(expression)["decision"] == "admitted"

    def admitted_entry_ids(self):
        return sorted(
            e["id"] for e in self.entries.values()
            if e.get("register") == "derja"
        )


def load_gate(lexicon_path=None):
    """Build a gate from the committed lexicon (default location)."""
    return AttestationGate(lexicon_path=lexicon_path)
