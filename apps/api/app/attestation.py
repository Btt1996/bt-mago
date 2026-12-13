"""Deterministic Derja lexical gate for the MAGO API (Mission 6, AUD-030).

This module deliberately handles only explicit, single-turn lexical
questions or claims.  It is not a general language-understanding layer:
ordinary conversation, implicit references, and multi-turn ellipses are
left to the configured provider.

Routing is conservative:

* With Tunisian/Derja context, an explicit lexical request never reaches
  the provider.  Cited entries are answered from the lexicon; missing or
  ambiguous expressions receive uncertainty rather than an invented gloss.
* Without Derja context, only an exact lexicon hit is intercepted, and the
  reply is explicitly scoped to this Derja lexicon.  Thus a general
  question such as "what does photosynthesis mean?" still uses the provider.
* If the lexicon cannot be loaded, explicit Derja lexical requests fail
  closed; ordinary chat remains available.

The lexicon is small and non-native-validated.  Absence from it is never
presented as proof that an expression is not Derja.
"""

import importlib.util
import os
import re


class GateUnavailable(RuntimeError):
    """The local gate module or lexicon could not be loaded."""


_GATE = None
_GATE_MODULE = None
_GATE_ERROR = None


def _corpus_candidates():
    here = os.path.dirname(os.path.abspath(__file__))
    configured = os.environ.get("MAGO_CORPUS_DIR")
    candidates = []
    if configured:
        candidates.append(configured)
    candidates.extend([
        os.path.join(here, "..", "..", "..", "corpus"),  # repo layout
        os.path.join(here, "..", "corpus"),              # /app/app + /app/corpus
    ])
    return candidates


def _load_gate():
    """Load and cache the gate, retaining a load error instead of crashing."""
    global _GATE, _GATE_MODULE, _GATE_ERROR
    if _GATE is not None:
        return _GATE
    if _GATE_ERROR is not None:
        raise GateUnavailable(str(_GATE_ERROR))
    errors = []
    for corpus_dir in _corpus_candidates():
        corpus_dir = os.path.abspath(corpus_dir)
        module_path = os.path.join(corpus_dir, "attestation_gate.py")
        lexicon_path = os.path.join(corpus_dir, "attested_lexicon.json")
        if not (os.path.isfile(module_path) and os.path.isfile(lexicon_path)):
            errors.append(f"missing gate files under {corpus_dir}")
            continue
        try:
            spec = importlib.util.spec_from_file_location(
                "mago_attestation_gate", module_path)
            if spec is None or spec.loader is None:
                raise GateUnavailable("could not load attestation gate module")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            _GATE_MODULE = module
            _GATE = module.load_gate(lexicon_path)
            return _GATE
        except Exception as exc:  # corrupt lexicon/module: fail closed below
            errors.append(str(exc))
            break
    _GATE_ERROR = GateUnavailable("; ".join(errors) or "gate unavailable")
    raise _GATE_ERROR


def check_expression(expression, gate=None):
    """Gate decision for one expression. See attestation_gate.lookup."""
    return (gate or _load_gate()).lookup(expression)


def attestation_note(decision):
    """Backward-compatible short note; never invents a meaning."""
    if decision["decision"] == "admitted":
        return None
    if decision["decision"] == "attested_not_derja":
        return ("This lexicon attests that word as %s, not as Tunisian Derja."
                % decision["register"])
    return ("I can't confirm that as a Tunisian Derja expression from "
            "cited sources, so I won't guess a meaning for it.")


# --- explicit lexical extraction -------------------------------------------

# Strong lexical/language context only. Bare "Tunisian" is NOT enough:
# "Is couscous Tunisian?", "the Tunisian flag", and "That means the
# Tunisian team won" are ordinary chat, not Derja lexical requests.
_CONTEXT = re.compile(
    r"\b(?:derja|darija|tounsi(?:a)?)\b"
    r"|\btunisian\s+(?:dialect|word|expression|term|arabic)\b"
    r"|\b(?:word|expression|term)\s+in\s+tunisian\b"
    r"|\bin\s+tunisian\s*(?:[?؟.!]|$)"
    r"|\bdialecte\s+tunisien\b|\bmot\s+tunisien\b"
    r"|دارجة|كلمة\s+تونسية|عبارة\s+تونسية",
    re.IGNORECASE,
)
_LEXICAL_CUE = re.compile(
    r"\b(?:mean|means|meaning|translation|translate|define|definition|"
    r"signifie|signifier|sens|traduction|traduire|ma3na(?:ha|h)?|"
    r"maana(?:ha|h)?)\b|معنى|معناها|معناه|ترجمة|شنوة\s+معنى|شنية\s+معنى",
    re.IGNORECASE,
)
_QUOTED = re.compile(
    r"“([^”\n]{1,80})”|«\s*([^»\n]{1,80}?)\s*»|\"([^\"\n]{1,80})\""
    r"|‘([^’\n]{1,80})’|'([^'\n]{1,80})'"
)

_X = r"(?P<x>[^?؟\n,;:]{1,100}?)"
_PATTERNS = [
    re.compile(r"\bque\s+signifie\s+" + _X + r"(?=\s+en\b|[?؟.!]|$)", re.I),
    re.compile(r"\bwhat\s+does\s+" + _X + r"\s+mean\b", re.I),
    re.compile(r"\bdoes\s+" + _X + r"\s+mean\b", re.I),
    re.compile(r"\b(?:word|expression|term|mot)\s+" + _X +
               r"\s+(?:does\s+not\s+mean|doesn't\s+mean|means|signifie)\b", re.I),
    re.compile(r"(?:^|[,;:]\s*)" + _X +
               r"\s+(?:does\s+not\s+mean|doesn't\s+mean|means|signifie)\b", re.I),
    re.compile(r"\b(?:heard|claims?|said|says|told\s+me)(?:\s+that)?\s+" + _X +
               r"\s+(?:does\s+not\s+mean|doesn't\s+mean|means)\b", re.I),
    re.compile(r"\bwhat\s+does\s+" + _X + r"\s+mean\b", re.I),
    re.compile(r"\b(?:what\s+is\s+)?(?:the\s+)?(?:meaning|translation|definition)\s+of\s+" +
               _X + r"(?=\s+(?:in|en)\b|[?؟.!]|$)", re.I),
    re.compile(r"\bis\s+" + _X +
               r"\s+(?:a\s+|an\s+)?(?:tunisian|derja|darija)\b", re.I),
    re.compile(r"\bque\s+signifie\s+" + _X +
               r"(?=\s+en\b|[?؟.!]|$)", re.I),
    re.compile(r"\b(?:quel\s+est\s+)?(?:le\s+)?(?:sens|la\s+traduction)\s+(?:de|du|des)\s+" +
               _X + r"(?=\s+en\b|[?؟.!]|$)", re.I),
    re.compile(r"\b" + _X + r"\s+est(?:-il|-elle)?\s+(?:un\s+mot\s+)?"
               r"(?:tunisien|en\s+derja)\b", re.I),
    re.compile(r"\b(?:chnowa|chnia|chneya|ech|ash)\s+(?:ma3na|maana)\s+" + _X +
               r"(?=\s+(?:bel|fi|f)\b|[?؟.!]|$)", re.I),
    re.compile(r"(?:^|[,;:]\s*)" + _X +
               r"\s+(?:chnowa|chnia|chneya)\s+(?:ma3naha|ma3nah|maanaha|maanah)\b", re.I),
    re.compile(r"(?:ما|شنوة|شنية|إيش|ايش)\s+معنى\s+" + _X +
               r"(?=\s+(?:بالدارجة|في|بال)\b|[?؟.!]|$)"),
    re.compile(r"معنى\s+" + _X + r"(?=\s+(?:بالدارجة|في|بال)\b|[?؟.!]|$)"),
    re.compile(r"(?:^|[,،;:]\s*)" + _X +
               r"\s+(?:شنوة|شنية)\s+(?:معناها|معناه)\b"),
    re.compile(r"هل\s+" + _X + r"\s+(?:كلمة\s+)?(?:تونسية|تونسي|دارجة)\b"),
]

_CONTEXT_SUFFIX = re.compile(
    r"\s+(?:in|en|bel|fi|f|from|to)\s+(?:the\s+|la\s+)?"
    r"(?:tunisian\s+derja|derja\s+tunisienne|tunisian|tunisien(?:ne)?|"
    r"derja|darija|english|french|arabic|anglais|français|francais)\s*$"
    r"|\s+(?:بالدارجة(?:\s+التونسية)?|في\s+الدارجة(?:\s+التونسية)?|بالعربية)\s*$",
    re.I,
)
_LEADING_LABEL = re.compile(
    r"^(?:the\s+|a\s+|an\s+|le\s+|la\s+)?"
    r"(?:tunisian\s+|derja\s+)?(?:word|expression|term|mot)\s+|"
    r"^(?:كلمة|عبارة)\s+",
    re.I,
)
_PLACEHOLDERS = {
    "that", "this", "it", "that word", "this word", "the word", "word",
    "that expression", "this expression", "ça", "ca", "ce mot", "هذا",
    "هذه", "الكلمة", "هالكلمة",
}


def _clean_expression(value):
    if value is None:
        return None
    text = str(value).strip()
    if len(text) >= 2 and text[0] in "\"“«‘'" and text[-1] in "\"”»’'":
        text = text[1:-1].strip()
    text = text.strip(" \t\r\n?؟.!،,;:()[]{}")
    text = _CONTEXT_SUFFIX.sub("", text).strip(" ?؟.!،,;:")
    text = _LEADING_LABEL.sub("", text).strip()
    text = _CONTEXT_SUFFIX.sub("", text).strip(" ?؟.!،,;:")
    if (not text or len(text) > 80 or len(text.split()) > 8
            or text.lower() in _PLACEHOLDERS
            or re.fullmatch(r"(?:that|this|the)(?:\s+\w+)*\s+(?:word|expression|term)", text, re.I)
            or any(ord(c) < 32 for c in text)
            or "://" in text or "`" in text):
        return None
    if not re.fullmatch(r"[\w\s'’\-]+", text, re.UNICODE):
        return None
    return text


def extract_lexical_request(message):
    """Return a request dict, or None for ordinary/non-explicit chat."""
    text = str(message or "").strip()
    if not text or "```" in text:
        return None
    has_context = bool(_CONTEXT.search(text))
    has_cue = bool(_LEXICAL_CUE.search(text))
    identity_question = bool(re.search(
        r"\bis\s+.+\s+(?:a\s+)?(?:tunisian|derja)\b|هل\s+.+\s+(?:تونسية|دارجة)\b",
        text, re.I | re.S))
    if not has_cue and not identity_question:
        return None

    for pattern in _PATTERNS:
        match = pattern.search(text)
        if match:
            raw = match.group("x").strip().strip("\"“”«»‘’'").lower()
            if raw in {"that", "this", "it", "ça", "ca", "derja", "darija",
                       "tunisian", "tunisien"}:
                return None
            expression = _clean_expression(match.group("x"))
            if expression:
                return {"expression": expression, "derja_context": has_context,
                        "ambiguous": False}
            if has_context:
                return {"expression": None, "derja_context": True,
                        "ambiguous": True}
            return None

    quoted = []
    for match in _QUOTED.finditer(text):
        value = _clean_expression(next(g for g in match.groups() if g is not None))
        if value and value not in quoted:
            quoted.append(value)
    if len(quoted) == 1:
        return {"expression": quoted[0], "derja_context": has_context,
                "ambiguous": False}
    # Multiple quoted candidates are ambiguous. No pattern and no quote is
    # not enough evidence of a lexical request (e.g. "translate hello to
    # Tunisian Derja" is a production request for the provider).
    if has_context and len(quoted) > 1:
        return {"expression": None, "derja_context": True, "ambiguous": True}
    return None


# --- deterministic replies --------------------------------------------------

def _reply_language(message, language="auto"):
    if language in ("french", "arabic", "english"):
        return language
    if re.search(r"[\u0600-\u06ff]", message):
        return "arabic"
    if re.search(r"\b(?:que|quel|sens|signifie|traduction|tunisien|mot)\b",
                 message, re.I):
        return "french"
    return "english"


_TEXT = {
    "english": {
        "ask": "Which Tunisian Derja expression do you mean? Please give the exact word or phrase, and I’ll check it against cited sources rather than guess.",
        "unavailable": "I can’t check the cited Derja lexicon right now, so I won’t guess a meaning. Please retry later.",
        "unattested": "I can’t confirm “{x}” from the cited Tunisian Derja lexicon I have, so I won’t guess a meaning for it. That absence does not prove it is not Derja; context or another spelling may help.",
        "collision": "That spelling could match more than one cited lexicon entry ({forms}), so I won’t choose one or guess. Which exact spelling or context do you mean?",
        "admitted": "The cited Tunisian Derja lexicon lists “{head}” with these English glosses: {glosses}.",
        "variant": "That spelling is a spelling-variant match for the cited Tunisian Derja entry “{head}”, whose English glosses are: {glosses}.",
        "not_derja": "The cited lexicon attests “{head}” as {register}, not as Tunisian Derja. Its English gloss is: {glosses}.",
        "sources": "Sources",
        "caveat": "Lexicon status: cited, non-native-validated.",
    },
    "french": {
        "ask": "Quelle expression en derja tunisienne voulez-vous dire ? Donnez le mot ou l’expression exacte et je la vérifierai dans des sources citées plutôt que de deviner.",
        "unavailable": "Je ne peux pas consulter le lexique derja cité pour le moment, donc je ne devinerai pas de sens. Réessayez plus tard.",
        "unattested": "Je ne peux pas confirmer « {x} » dans le lexique de derja tunisienne cité dont je dispose, donc je ne devinerai pas son sens. Cette absence ne prouve pas que ce n’est pas de la derja ; un contexte ou une autre orthographe peut aider.",
        "collision": "Cette orthographe peut correspondre à plusieurs entrées citées ({forms}), donc je ne choisirai pas au hasard. Quelle orthographe exacte ou quel contexte voulez-vous dire ?",
        "admitted": "Le lexique cité de derja tunisienne donne pour « {head} » ces gloses en anglais : {glosses}.",
        "variant": "Cette orthographe correspond comme variante à l’entrée derja citée « {head} », dont les gloses en anglais sont : {glosses}.",
        "not_derja": "Le lexique cité atteste « {head} » comme {register}, pas comme derja tunisienne. Sa glose en anglais est : {glosses}.",
        "sources": "Sources",
        "caveat": "Statut du lexique : cité, non validé par des locuteurs natifs.",
    },
    "arabic": {
        "ask": "ما هي العبارة التونسية التي تقصدها؟ اذكر الكلمة أو العبارة بالضبط وسأتحقق منها في مصادر موثقة بدل التخمين.",
        "unavailable": "لا أستطيع التحقق من معجم الدارجة الموثق الآن، لذلك لن أخمن معنى. حاول لاحقاً.",
        "unattested": "لا أستطيع تأكيد «{x}» من معجم الدارجة التونسية الموثق المتاح لدي، لذلك لن أخمن معناها. غيابها لا يثبت أنها ليست دارجة؛ قد يساعد السياق أو كتابة أخرى.",
        "collision": "قد تطابق هذه الكتابة أكثر من مدخل موثق ({forms})، لذلك لن أختار واحداً بالتخمين. ما الكتابة الدقيقة أو السياق المقصود؟",
        "admitted": "يذكر معجم الدارجة التونسية الموثق «{head}» بهذه الشروح الإنجليزية: {glosses}.",
        "variant": "هذه الكتابة تطابق كصيغة إملائية المدخل التونسي الموثق «{head}»، وشروحه الإنجليزية هي: {glosses}.",
        "not_derja": "يوثق المعجم «{head}» بوصفها {register}، لا بوصفها دارجة تونسية. شرحها الإنجليزي: {glosses}.",
        "sources": "المصادر",
        "caveat": "حالة المعجم: موثق بالمصادر، وغير مُتحقق منه بعد من ناطقين أصليين.",
    },
}

_REGISTER_LABELS = {
    "msa": "Modern Standard Arabic (MSA)",
    "other-dialect-moroccan": "Moroccan Darija",
    "other-dialect-egyptian": "Egyptian Arabic",
}


def _candidates(gate, expression, match):
    """All entries matching exactly/by skeleton, not the index's first win."""
    module = _GATE_MODULE
    if module is None:
        return []
    out = []
    if match == "exact":
        key = module.normalize_expression(expression)
        test = lambda form: module.normalize_expression(form) == key
    else:
        key = module.skeleton(expression)
        test = lambda form: len(key) >= 3 and module.skeleton(form) == key
    for entry in gate.entries.values():
        if any(test(form) for form in entry.get("forms", [])):
            out.append(entry)
    return sorted(out, key=lambda e: e["id"])


def _entry_reply(entry, decision, text):
    glosses = "; ".join(entry.get("accepted_meanings", []))
    if decision["decision"] == "attested_not_derja":
        body = text["not_derja"].format(
            head=entry["headword"], glosses=glosses,
            register=_REGISTER_LABELS.get(entry.get("register"),
                                          entry.get("register", "another register")))
    elif decision.get("match") == "skeleton":
        body = text["variant"].format(head=entry["headword"], glosses=glosses)
    else:
        body = text["admitted"].format(head=entry["headword"], glosses=glosses)
    sources = []
    for source in entry.get("evidence", []):
        title, locator = source.get("title"), source.get("locator")
        if title and locator:
            sources.append(f"- {title}: {locator}")
    if sources:
        body += f"\n\n{text['sources']}:\n" + "\n".join(sources)
    return body + f"\n\n{text['caveat']}"


def gate_reply(message, language="auto"):
    """Deterministic reply for a gated request, else None (use provider)."""
    request = extract_lexical_request(message)
    if request is None:
        return None
    text = _TEXT[_reply_language(message, language)]
    if request["ambiguous"] or not request["expression"]:
        return text["ask"] if request["derja_context"] else None
    try:
        gate = _load_gate()
    except GateUnavailable:
        return text["unavailable"] if request["derja_context"] else None

    expression = request["expression"]
    decision = gate.lookup(expression)
    if decision["decision"] == "unattested":
        return (text["unattested"].format(x=expression)
                if request["derja_context"] else None)
    if not request["derja_context"] and decision.get("match") != "exact":
        return None

    candidates = _candidates(gate, expression, decision.get("match"))
    if len(candidates) > 1:
        if not request["derja_context"]:
            return None
        forms = ", ".join(e["headword"] for e in candidates)
        return text["collision"].format(forms=forms)
    entry = candidates[0] if candidates else gate.entries[decision["entry_id"]]
    return _entry_reply(entry, decision, text)


__all__ = ["GateUnavailable", "check_expression", "attestation_note",
           "extract_lexical_request", "gate_reply"]
