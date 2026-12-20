# MAGO deterministic morphology engine v1 — 2026-12-17

Local branch `mission6-morphology-engine`, from `e89bf92`. Existing 180
conjugation tables only. No training, deployment, lexicon expansion, new
verbs, external calls, or held-out/acceptance/benchmark test material.

## Architecture

- `apps/api/app/morphology.py` loads and validates
  `corpus/collection/conjugation/tables.jsonl`: 180 verbs, 135 `full`, 45
  `pattern-only`, 9 missing slots. Malformed slots/fields and duplicate
  lemma, Arabic or Arabizi headwords fail with `MorphologyDataError`.
- Exact lookup only by stored lemma, Arabic/Arabizi headword, or stored slot
  spelling. Normalisation is NFC, surrounding punctuation/space and Latin
  case-folding. No fuzzy, skeleton, spelling or cross-script correction.
- Results carry verb, headwords, class, coverage, exact stored
  past/present/imperative, paradigm source, notes, `provisional`, and
  `native_review_pending=true`.
- `morphology_reply` is wired into the local API in `main._prepare_chat`,
  so both `/api/chat` and `/api/chat/stream` use it before any provider
  call, under the existing deterministic gate quota. A morphology cue
  (conjugate/conjugation/verb table, past/present tense, imperative, and
  the French/Arabic equivalents in code) is mandatory: merely containing
  a known verb never intercepts ordinary conversation.
- Ordering: morphology first, then the attestation gate. The gate's
  identity pattern would otherwise misread "What is the imperative of ja
  in Derja?" as an identity question. Morphology declines any
  meaning/translation cue (mean, translation, define, signifie, معنى,
  etc.) and any text without a morphology cue, so explicit lexical
  requests still reach the gate unchanged, including a meaning question
  that also mentions a tense. A mixed meaning-plus-conjugation request
  therefore goes to the lexical gate; an identity-plus-conjugation
  request without a meaning cue goes to morphology.
- `grounding_for` / `grounding_context` supply exact known tables to a future
  LLM path, and `validate_form` checks one structured verb/tense/person
  claim. They remain unconnected tested helpers: v1 does no automatic
  grounding injection or free-chat fabrication blocking.

## Coverage and abstention

- Full means the recorded table coverage is full, not native-verified.
- Pattern-only forms are returned only as provisional paradigm-derived forms
  with their recorded uncertainty; never as fully verified or authoritative.
- Unknown, cross-verb ambiguous spellings, invalid slots and missing/null
  slots abstain with structured reasons. The 9 nulls are the stored
  imperative slots for ja, kle and 3and.
- No rule generation beyond stored forms in v1. `paradigms.md` states present
  stem vowels and some stems must be learned per verb and lists imperative
  exceptions and uncertainty, so the documents do not support safe
  unambiguous generation for unknown verbs.
- API routing: explicit Derja morphology never falls through to the
  provider. Unknown verbs, ambiguous spellings, multi-verb requests,
  a wholly missing requested tense, an unidentifiable verb, and a table
  load failure all answer locally without inventing forms; individual
  missing slots render as not stored. Without Derja context only an
  exact stored spelling is intercepted, so French/English conjugation
  and unknown non-Derja requests remain ordinary provider chat.

## Limits / not built

Native-speaker review is pending for every row; exact lookup can faithfully
return a table error. Coverage is 180 verbs and their stored spellings only,
with no generalisation claim. No fuzzy spelling help, future/negation/
participle tables, automatic grounding injection, or free-chat fabrication
blocker. The structured validator cannot prove an arbitrary provider answer
contains no invented forms. Morphology replies use English labels whatever
the request language. Local integration depends on the repo tables at
`corpus/collection/conjugation/tables.jsonl` (or `MAGO_MORPHOLOGY_TABLES` /
`MAGO_CORPUS_DIR`). Packaging preparation (2026-12-17, local only):
`apps/api/Dockerfile` now copies only that one file to
`./corpus/collection/conjugation/`, which resolves under the image's
`WORKDIR /app` + `MAGO_CORPUS_DIR=/app/corpus` to
`/app/corpus/collection/conjugation/tables.jsonl`; no whole-corpus copy.
`apps/api/tests/test_packaging.py` pins the COPY source/destination,
checks `.dockerignore` does not exclude the tables, and simulates the
copied layout on disk. Docker was unavailable in this environment, so no
image build is claimed and this is not deployment readiness: native
review, XPT, hosting/backup/single-tester proof and Ahmed's deployment
authorisation all remain. A first small native-review packet is prepared
at `docs/NATIVE_REVIEW_BATCH_1.md` (20 lexicon entries + 10 verbs, no
verdicts filled; preparation only, nothing native-validated).

## Tests

Run from `apps/api` in an existing local environment containing the API dev
dependencies (system Python lacked pytest/FastAPI; nothing was downloaded):

```text
PYTHONDONTWRITEBYTECODE=1 python -m pytest tests/test_morphology.py tests/test_morphology_integration.py tests/test_packaging.py -q -p no:cacheprovider
33 passed

PYTHONDONTWRITEBYTECODE=1 python -m pytest tests -q -p no:cacheprovider
152 passed
```

One Starlette/httpx deprecation warning. Tests cover counts, exact
Arabic/Arabizi/slot lookup, provisional rows, unknown/ambiguous/missing,
malformed/duplicate data, grounding/validator, the explicit-request helper,
and ordinary/lexical text not being claimed. API integration tests use a
recording provider mock: explicit full and pattern-only conjugation,
unknown/missing/ambiguous explicit Derja, lexical-gate preservation and
streaming all leave the provider uncalled, while ordinary sentences
containing a stored verb and non-Derja conjugation still reach it.
Existing API and attestation tests are included in the full suite.
Benchmark, acceptance and held-out harnesses were deliberately not run or
read.

Next Ahmed-only step: complete `docs/NATIVE_REVIEW_BATCH_1.md`
(20 lexicon entries + 10 verbs) and return the verdicts, then decide
whether to bring in XPT. Deployment needs its own explicit authorisation;
the tables COPY above is preparation only.
