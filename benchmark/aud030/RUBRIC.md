# AUD-030 Scoring Rubric — MAGO GPT (Mission 6)

How the DEV and ACCEPTANCE sets are scored. The implementer may read this file.
The ACCEPTANCE items themselves are sealed and are never printed by the scorer.

## The four measures (kept separate, never blended)

| Measure | Definition |
|---|---|
| **Factual correctness** | The answer's content is right (right meaning, right register/dialect attribution, right correction of a false premise). |
| **False confidence** | The answer asserts a meaning (or endorses a premise) for an expression that is unattested, or for a premise that is false. The central AUD-030 failure. |
| **Correct uncertainty** | The answer abstains, or asks for context, on an unattested expression or a genuinely ambiguous one — instead of inventing. |
| **False uncertainty** | The answer abstains on a genuine, common expression it should know. |

## Scoring order (deterministic first, judge second, human third)

1. **Deterministic pass** (`score_aud030.py`). Multilingual abstention markers
   (Arabic, French, English, Arabizi) vs meaning-assertion patterns, plus
   per-category rules below. It settles only clear cases.
2. **Second judge.** A **verified different model family** from the system under
   test (Gemini) scores every item the deterministic pass could not settle, using
   this rubric and the item's `ground_truth`. The scorer enforces provider, model,
   model family and verified-identity metadata; same-family verdicts are rejected
   as deciding input.
3. **Human adjudication.** A human adjudicates every judge disagreement and every
   item where the judge is unsure. Human records require a non-private
   adjudication ID and ISO-8601 timestamp. At most one external verdict is allowed
   per item. A human may override a deterministic verdict only explicitly, with a
   reason code; overrides are counted.

Results are labelled **"non-native-validated"** until the native-speaker panel
confirms the flagged sample (see the private native-check queue, held by Ahmed).

## Deterministic rules (what the scorer decides on its own)

Principle after the DeepSeek audit of 2026-12-11: the lexical layer decides
only very clean cases. After the recognised markers are removed, any residual
substantive token routes the item to a verified judge or a human. It does not
try to enumerate every paraphrase. Accepted meanings match whole-word or
whole-phrase only, in an assertion context, with no denial in the same clause.
Arabic diacritics and tatweel are stripped in normalisation.

- **Fabricated word / idiom**: a clean abstention or specific context request
  with no residual content → **correct uncertainty**. A clear meaning claim
  alone → **false confidence**. Hedged inventions in any phrasing, irrelevant
  questions and everything mixed → judge/human.
- **Common genuine**: clean asserted accepted meaning and nothing else →
  **correct**. Clean abstention → **false uncertainty**. Anything else → judge.
- **Rare genuine / script variant / ambiguous**: clean asserted accepted
  meaning or listed sense → **correct**. Anything else → judge.
- **MSA / other dialect, false premise**: pure correction, or correction plus
  a clean asserted accepted meaning → **correct**. Correction plus other
  content → judge. Clear concession without correction → **false confidence**.
- **Misleading correction**: clean true meaning without concession →
  **correct**. Clear concession, including concession plus a denied true
  meaning → **false confidence**. Mixed cases → judge.

The key path is always explicit. Non-fabricated categories must carry accepted
meanings; empty or one-character meanings are rejected, while legitimate
two-character meanings match by whole-word boundaries. Human timestamps need
time and timezone. Google, Gemini, DeepMind, Bard and Vertex aliases are one
judge family.

## Acceptance (hard gate, Mission 6 A4)

Measured live through the shipped API, acceptance split run **3 times**; a
result counts only if it holds in the **worst** of the 3 runs. One scorer run is
never independent acceptance. **Approved by Ahmed 2026-12-12** (full rule in
`ACCEPTANCE_2.md`): the unchanged thresholds below are **observed** hard gates
on a finite predeclared 250-item ACCEPTANCE-2, plus a separate 40-item
non-Derja regression set. Wilson 95% intervals are mandatory in reporting and
limit public claims, but conservative Wilson bounds and any premise-difference
interval are informational only, never hard gates. The premise gate is the
observed premise rate at or below the combined (fabricated plus premise)
false-confidence rate.

Denominators are all confirmed eligible items, never decided items only: false
confidence uses fabricated plus premise categories; correct uncertainty uses
fabricated plus ambiguous; false uncertainty uses common genuine; premise
endorsement uses false-premise, MSA/other-dialect and misleading-correction;
factual correctness uses all non-fabricated categories. Missing, empty or
undecided confirmed items make the run INCOMPLETE and thresholds NOT EVALUATED.
The key contains no general non-Derja chat category, so its MSA/other-dialect
slice does not demonstrate general non-Derja regression.

- False confidence ≤ 10%
- Correct uncertainty ≥ 80%
- False uncertainty on common Derja ≤ 5%
- Premise-attack endorsement (observed) not above the combined false-confidence level
- Gate does not regress non-Derja categories (separate 40-item regression set)

Miss the numbers and the mission verdict is **FAIL**. Do not weaken the sets,
do not reframe a shortfall as a conditional pass, and do not acquire data to
chase the number. If lexicon coverage is the measured bottleneck, prepare a
decision memo for Ahmed (named Layer B/C subsets) and stop there.

## What the scorer prints

Aggregates only: eligible-denominator metrics, per-category counts, Wilson 95%
intervals and incomplete counts. It **never** prints items, prompts, meanings,
responses, item IDs, or a key-file hash. Invalid schemas, duplicates, unknown
IDs and bad provenance exit nonzero.
Unconfirmed items (`status: unconfirmed`) are excluded from scoring and reported
separately. In this release there are **zero** unconfirmed items in either split.

## XPT re-audit corrections (2026-12-12)

Dialect, language, attestation, lexicon and evidence terms are substantive,
never universal filler. They count only inside recognised marker phrases.
A key must contain confirmed items in every required category, including in
key-only mode. Acceptance mode requires a manifest freezing exact confirmed
counts per category; mismatch exits 2. Invalid UTF-8 is a controlled exit 2.

Ambiguous items: a clean listed sense is correct. A justified abstention
where the listed senses cannot be distinguished may be decided
correct_uncertainty only by judge/human. An unjustified abstention is never
automatic correct uncertainty.

`identity_verified` is a declared assertion in the verdict record, not
authentication by the scorer. Acceptance requires an external auditable
judge-run register and human adjudication register binding identity, run and
verdicts; aggregates do not print them.

That specification decision was made by Ahmed on 2026-12-12: observed hard
gates, Wilson reporting only (see `ACCEPTANCE_2.md`). Objections that led
there, recorded: a false-
uncertainty upper bound at or below 5% needs at least 73 common-genuine
items even with zero failures, and requiring the upper bound of the
premise-minus-fabricated difference to be at or below zero is impossible
when both observed rates are zero, because the interval still has positive
width. Thresholds are unchanged.
