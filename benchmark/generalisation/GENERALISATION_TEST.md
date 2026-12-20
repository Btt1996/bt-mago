# MAGO conjugation generalisation test

## What it measures

Whether a model that has been shown the six Tunisian Darija verb
paradigms (`corpus/collection/conjugation/paradigms.md`) and the
teaching tables (`corpus/collection/conjugation/tables.jsonl`, 180
verbs) can conjugate verbs it was **never shown** — i.e. whether it
generalised the *patterns*, or only memorised the *tables*.

This is a prompted-evaluation test, not a training test. The baseline
is prompted Gemini with the paradigms in context — **not a fine-tune,
not a model that learned anything**. Its purpose is to set the
reference point that a future fine-tune (trained on the teaching
tables only) must beat, and to show *where* generalisation fails
(per paradigm, per irregular trap), so the teaching material can be
fixed before any training run.

## The set

`benchmark/generalisation/held_out_verbs.jsonl` — **47 verbs**, 882
scored slots (19 slots per verb: past 8, present 8, imperative 3).

| Class | Verbs | Irregular |
|---|---|---|
| V1/V2-derived | 8 | 0 |
| CCVC-sound | 8 | 2 (btol, nejjem) |
| V3-derived | 4 | 4 (7mar, byadh, khdhar, nta7er) |
| CVCC-doubled | 4 | 0 |
| CCVV-final-weak | 11 | 3 (barra, ra, wfe) |
| CVVC-hollow | 10 | 2 (lin, sag) |
| special | 2 | 2 (mouch, t7all) |
| **Total** | **47** | **13** |

- **Evidence:** 41 `wiktionary-table` (forms verbatim from the
  per-verb Wiktionary Tunisian table), 6 `pattern-derived` (Peace
  Corps lemma/stem + Appendix CCVV pattern: bka, bna, d3a, qla, rma,
  sqa). Pattern-derived gold is weaker evidence; every score report
  splits by evidence, and the design doc flags it wherever scores are
  reported.
- **Coverage:** 46 full, 1 partial — `mouch` (negative copula) has
  present only; its 8 past + 3 imperative slots are null and are
  never scored (11 null slots).
- **Held-out status:** Tier-1 check 0 collisions vs `tables.jsonl`
  (run `python3 benchmark/generalisation/check_held_out.py
  benchmark/generalisation/held_out_verbs.jsonl`). Tier-2 audit:
  43/47 bare-headword overlap with `candidates.jsonl`, 45/47 any
  form/headword probe overlap — recorded per verb, not hidden (see
  `README.md` for why that is not a leak: `candidates.jsonl` is a
  bare word list with no conjugations).
- Each record carries: `verb`, `forms{arabic, arabizi}`, `class`,
  `paradigm_source`, `source{title, locator}`, `irregular`,
  `past`/`present`/`imperative` slots, `coverage`, `notes`,
  `evidence`, `candidates_headword_overlap`. The `notes` field
  contains TRAP descriptions and, for `wfe`, cited forms — it is
  **never sent to the model**; the prompt uses only the first
  sentence of `notes` as a meaning gloss.

## The harness

`benchmark/generalisation/run_test.py` (stdlib + httpx only).
Model-agnostic scoring; the live provider is Gemini
(`gemini-3.5-flash-lite`, $0 free tier) with the same key-rotation
pattern as `benchmark/evaluate.py` (`GEMINI_API_KEY`, or the
registered AI Studio connector via `dynamic_credentials`).

Two conditions, one call per verb per condition:

- **(a) pattern-given:** the verb's class is supplied in the prompt.
  Measures: can the model *apply* a named pattern?
- **(b) lemma-only:** only lemma (Arabizi + Arabic) and meaning are
  supplied. Measures: can the model *infer the class and* apply it?

The prompt embeds the full `paradigms.md` text, asks for JSON only
(past/present/imperative with the standard slot keys), and uses
temperature 0. The exact prompt template is stored in every results
file (`prompt_template`).

### Scoring

- Only non-null gold slots are scored. Exact match after light
  normalisation (strip, lowercase, collapse whitespace; digits kept).
- **Per-form accuracy:** correct scored slots / scored slots.
- **Per-verb accuracy:** a verb counts correct only if ALL its scored
  slots are correct.
- Reported overall, per paradigm (class), per evidence
  (wiktionary-table vs pattern-derived), and irregular vs regular.
- **Irregular-trap rate:** a rule-based regular-pattern predictor
  (`regular_predict()` in `run_test.py`, built from `paradigms.md`
  only) produces the form the paradigms' regular rules would give.
  Over irregular verbs' scored slots where the regular prediction
  differs from gold, the trap rate is how often the model's answer
  equals the regular prediction. Raw counts are always reported
  alongside the rate.

### The regular-pattern predictor and its validation

The predictor is deliberately narrow: it predicts only slots whose
regular form follows deterministically from `paradigms.md`. Where the
paradigm says a stem vowel is per-verb and must be learned (CCVC
present vowel, CCVV present -i/-a, CVCC-doubled present e/o, hollow
shortened/long vowels), the predictor returns nothing for those
slots. A class enters the headline trap rate only if the predictor
scores ≥ 0.80 per-form accuracy on that class's **held-out regular
verbs**. Validation is run automatically at the start of every run
and stored in the results file.

Validation status (measured 2026-12-09, `run_test.py --self-test`):

| Class | Held-out regulars | Teaching verbs | Validated? |
|---|---|---|---|
| V1/V2-derived | 152/152 (100%) | 1016/1520 (66.8%) | yes |
| CCVC-sound | 101/114 (88.6%) | 401/703 (57.0%) | yes |
| V3-derived | 0 slots (no regulars) | 54/133 (40.6%) | **no** — single exemplar only |
| CVCC-doubled (past only) | 32/32 (100%) | 136/136 (100%) | yes |
| CCVV-final-weak (past only) | 64/64 (100%) | 146/152 (96.1%) | yes |
| CVVC-hollow (3 past slots) | 24/24 (100%) | 51/51 (100%) | yes |
| special | no regular pattern | — | **no** |

Known predictor limits (honest, not hidden):

- **CCVC (13 misses on held-out regulars):** the predictor does not
  encode ayin vowel-colouring — `3bed` takes prosthetic *a* (a3bed,
  not *e3bed; 11 slots) and `b3ed` moves *a* in past 3s_f/3p
  (ba3det/ba3du, not *be3det/*be3du; 2 slots). `paradigms.md` does
  not state this rule, so the predictor does not invent it.
- **V1/V2 teaching 66.8% / CCVC teaching 57.0%:** the teaching
  classes are heterogeneous — V1/V2 mixes sound verbs (the predictor's
  pattern, 152/152 on held-out) with final-weak Form II verbs
  (3abba, bloka, danna…: past 3abbit, 3p 3abbew, CCVV-style), and
  teaching CCVC present stem vowels are per-verb (i/e/a/o/u) exactly
  as `paradigms.md` warns. Teaching accuracy is a diagnostic, not the
  validation gate; the gate is held-out regulars.
- **V3 is NOT validated:** the predictor is built from the single
  teaching exemplar 3awen (Form III); the teaching V3 class also
  contains Form IX colour verbs and Form VIII/X verbs with different
  patterns, and all four held-out V3 verbs are irregular. V3 trap
  numbers are therefore reported separately as **provisional**
  (`trap_provisional` in the results file) — the 3awen-pattern
  prediction is exactly the trap the verb notes describe ("a model
  applying the V3 (3awen) pattern would produce imperative *7mar"),
  but with n=1 exemplar it must not be merged into the headline
  trap rate.
- **CCVV irregulars (barra, ra, wfe) have 0 trap slots:** their past
  is fully regular, and their traps live in present/imperative —
  exactly the slots the predictor cannot determine. Their traps are
  covered by the fallback: irregular-vs-regular accuracy plus the
  per-verb wrong-answer lists in the results file.
- **special (mouch, t7all) has no predictor:** mouch is not a verb
  (conjugated particle, no past/imperative); t7all's trap is the
  t- prefix being part of the stem. Both are covered by the fallback
  listing only.

Headline trap-rate scope (validated classes): **26 slots** across 4
irregular verbs — btol 7, nejjem 13, lin 3, sag 3. Provisional V3
scope: **50 slots** (7mar 11, byadh 11, khdhar 11, nta7er 17).

### How to run it

```bash
# offline checks: predictor validation, prompt leak check, scoring
# logic on canned answers, parse checks — no network
.venv-screen/bin/python benchmark/generalisation/run_test.py --self-test

# smoke: 1 verb x both conditions, live Gemini, no results file
.venv-screen/bin/python benchmark/generalisation/run_test.py --smoke

# full baseline: 47 verbs x 2 conditions, ~7s gaps, results to
# benchmark/generalisation/results/<model>_<timestamp>.json
.venv-screen/bin/python benchmark/generalisation/run_test.py --condition both

# resume an interrupted run (per-verb rows are appended to
# <run>.partial.jsonl as they complete; --resume picks up the newest
# partial file for the model and skips finished verbs)
.venv-screen/bin/python benchmark/generalisation/run_test.py --condition both --resume

# one condition only
.venv-screen/bin/python benchmark/generalisation/run_test.py --condition pattern-given
```

429s back off 60s (up to 3 retries, then the verb is recorded as an
error row and the run continues). A 503 or other transient failure is
likewise recorded, not fatal. `$0` free tier only; never hammer.

### How to add verbs

1. Add the record to `held_out_verbs.jsonl` with the same fields
   (see an existing record; `notes` must start with a plain meaning
   gloss as its first sentence — TRAP descriptions go after it, the
   prompt only ever sees the first sentence).
2. Run the Tier-1 check — it must pass with 0 collisions:
   `python3 benchmark/generalisation/check_held_out.py
   benchmark/generalisation/held_out_verbs.jsonl`.
3. Re-run `--self-test` (it re-validates the predictor and checks the
   new prompts for leaks) and update the counts in this doc and in
   `README.md`.
4. Never add a verb that appears in `tables.jsonl` in any form, and
   never add a verb from the sealed AUD-030 set.

## Baseline

**Model:** `gemini-3.5-flash-lite` (same model as the collection
screening), prompted with the paradigms in context, temperature 0,
$0 free tier, ~7s gaps, 429 backoff 60s. **Run 2026-12-09, file
`results/gemini-3.5-flash-lite_20261209T223347Z.json`** (94 calls;
the first pass `…T221605Z.json` hit two transient 503s on 3bed and
bka in pattern-given and was resumed to completion with
`--resume` — the retried verbs scored 1/19 and 3/19).

What this measures: **prompted Gemini with the paradigms in context
— NOT a fine-tune, NOT a model that learned anything.**

| | pattern-given | lemma-only |
|---|---|---|
| Per-form accuracy | **39.3%** (347/882) | **39.9%** (352/882) |
| Per-verb accuracy (all slots right) | **10.6%** (5/47) | **4.3%** (2/47) |
| Irregular-trap rate (validated, 26 slots) | **23.1%** (6/26) | **19.2%** (5/26) |
| V3 trap rate (provisional, 50 slots) | **84.0%** (42/50) | **14.0%** (7/50) |
| Irregular per-form | 36.4% (86/236) | 34.3% (81/236) |
| Regular per-form | 40.4% (261/646) | 42.0% (271/646) |

Per-paradigm per-form accuracy (pattern-given / lemma-only):

| Class | pattern-given | lemma-only |
|---|---|---|
| V1/V2-derived | 77.0% (117/152) | 59.9% (91/152) |
| CCVV-final-weak | 54.1% (113/209) | 48.3% (101/209) |
| CVCC-doubled | 32.9% (25/76) | 40.8% (31/76) |
| V3-derived | 27.6% (21/76) | 27.6% (21/76) |
| CCVC-sound | 23.0% (35/152) | 34.2% (52/152) |
| special | 22.2% (6/27) | 7.4% (2/27) |
| CVVC-hollow | 15.8% (30/190) | 28.4% (54/190) |

By evidence: pattern-derived 48.2% / 43.9% (55/114, 50/114);
wiktionary-table 38.0% / 39.3% (292/768, 302/768). Fully correct
verbs, pattern-given: battel, dar, nejjem, ra, sadder; lemma-only:
battel, nejjem.

What the numbers say:

- **Giving the class barely helps per-form** (39.3% vs 39.9%) but
  more than doubles per-verb accuracy (5 vs 2 verbs fully right):
  knowing the pattern helps finish a verb, not just start it.
- **V1/V2 generalises best** (77.0% with the class given) — the
  sound Form II pattern (drop-last-vowel plurals) is the most
  mechanical. **CVVC-hollow generalises worst** (15.8%) — and
  telling the model the class *hurts* it (28.4% without): the
  prompt's qaal (o,u) worked example pulls the model toward the
  wrong weakness pair for verbs like lin (e,i) and sag (e,u).
- **The traps fire.** Hollow irregulars lin and sag score **0/19 in
  both conditions** — the model gives the regular prediction on
  6/6 (pattern-given) and 5/6 (lemma-only) trap slots. The V3
  colour verbs are the same story when the class is named:
  provisional trap rate **84.0%** (42/50) — the model applies the
  3awen pattern and produces imperative \*7mar / \*byadh /
  \*khdhar and present \*n7mar. Without the class label it falls
  to 14.0%, because the model then does something else entirely
  (and still scores the same 21/76).
- **The CCVC traps do not fire as regular predictions** (0/20):
  btol scores 6/19 in both conditions (wrong in other ways) and
  nejjem scores **19/19 in both conditions** — the model already
  knows the modal *najem/nejjem* from pretraining; it is not
  generalising the paradigm, it is recalling a frequent verb.
  The same is true of ra (19/19 pattern-given, 18/19 lemma-only).
- **mouch scores 0/8 in both conditions**: the model outputs null
  for its present forms — it refuses to conjugate a particle it
  reads as "not a verb", which is arguably the right instinct
  applied in the wrong place (the gold forms are the conjugated
  particle itself).

## Limits

- **The baseline is a prompted-Gemini result, not a fine-tune
  result.** It measures what Gemini does with the paradigms in
  context. It says nothing about what a model trained on the
  teaching tables would do — that is the comparison this test exists
  to enable.
- **Temperature 0 is not fully deterministic across API calls.**
  The same verb/condition scored 8/19, then 6/19, then 13/19 for
  3ammer (pattern-given) across three separate calls during
  development. The baseline is a single run; re-runs will vary.
  Quote it as one run, not as a stable property of the model.
- **6 gold forms are pattern-derived, not verbatim tables**
  (bka, bna, d3a, qla, rma, sqa). Scores split by evidence are in
  the results file; treat the pattern-derived slice as weaker
  evidence.
- **The set needs native-speaker verification** of its cited forms
  before it is used to judge a fine-tune. The citations are real
  (Wiktionary per-verb tables, Peace Corps), but no native speaker
  has checked the transcriptions yet.
- **Spelling variants exist in Derja and exact-match scoring will
  undercount acceptable variants.** E.g. Sfax past *-ayt* vs Tunis
  *-īt*, and the unstandardised Arabizi spellings the paradigms
  themselves note. A form the model gives in a legitimate variant
  spelling scores 0 here. Any fine-tune judgement should add a
  manual review pass over the wrong answers (they are all stored in
  the results file's per-verb rows) before concluding the model
  failed.
- **The trap rate is narrow by design** (26 validated slots + 50
  provisional V3 slots). Most irregular traps are qualitative —
  read the per-verb wrong-answer lists, don't just quote the rate.
- **mouch is a single partial-coverage verb** (8 scored slots).
  Its present forms are a pronoun-suffix paradigm, not a verb
  conjugation; its score is reported inside `special`, not as a
  verb-conjugation result.
