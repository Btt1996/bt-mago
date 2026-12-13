# AUD-030 scorer fix report

Local branch `mission6-aud030-scorer-fix`, based on `ee01ec4`. No sealed
material was accessed, no acceptance run was performed, and nothing was pushed,
merged, deployed or trained. Agent XPT has not yet re-audited this fix.

## XPT finding to fix and test map

1. Uncertainty concealing hallucination: fabricated responses containing both
   an abstention/context request and a meaning claim are undecided for
   judge/human review, never correct uncertainty. Clear claims alone are false
   confidence. Interrogative complements such as "I don't know what it means"
   remain clean abstentions in English, French, Arabic and Arabizi synthetic
   tests. Limit: lexical rules cannot recognise every paraphrase, so unclear
   language deliberately remains undecided.
2. Question marks as uncertainty: punctuation and bare topic words were
   removed. Only specific expression-context or example-sentence requests
   count, and only without a meaning claim. The irrelevant-weather reproduction
   is undecided.
3. Denominators: pooled decided-only headlines were removed. False confidence
   uses fabricated plus premise categories; correct uncertainty fabricated plus
   ambiguous; false uncertainty common genuine; premise endorsement the three
   premise categories; factual correctness all non-fabricated categories.
   Missing, empty and undecided confirmed items stay in denominators, make the
   run INCOMPLETE, suppress threshold evaluation and exit 3. Unconfirmed items
   are excluded and reported under the existing rubric.
4. Provenance: one external verdict per confirmed item. Judges need provider,
   model, family and verified identity, with Gemini/Google treated as the
   system family and rejected. Humans need a non-private adjudication ID and
   ISO-8601 timestamp. Judges cannot override deterministic verdicts; audited
   human overrides require an explicit flag and reason code and are counted.
   Limit: the scorer validates declared metadata, not the real-world identity
   behind a provider label.
5. Statistics: numeric thresholds are unchanged. Observed results and Wilson
   conservative-bound results are separate, using upper bounds for failure
   rates and lower bounds for success rates. One run is explicitly not
   independent acceptance. Ahmed/XPT still must decide whether conservative
   bounds are hard gates and how to bound the relative premise comparison.
6. Input integrity: key, response and verdict schemas, category/behaviour
   pairs, statuses, duplicates, unknown or unconfirmed IDs, invalid verdicts
   and malformed JSON are rejected with aggregate-only errors and exit 2.
   Output contains no IDs, prompts, meanings, responses or key hash.
7. Other false passes: accepted meaning plus abstention, negation or concession
   is undecided; correction plus concession is undecided; ambiguous abstention
   goes to judge/human; clear concession on a premise is false confidence.

## Remaining decisions and limits

Ahmed/XPT must approve the eligible-category definitions, decide the
conservative-interval hard-gate question, and re-audit the instrument. The key
has no general non-Derja chat category, so general non-Derja regression needs a
separate evaluated set. Fresh acceptance material, native review, three runs,
worst-run selection and Ahmed's final decision remain external protocol.

## Verification

Synthetic scorer tests: 11 passed. Gate regression: 383 of 383 passed. Gate
unit tests: 23 passed. The full API suite was not rerun because its temporary
pytest environment no longer exists and this change touches no API code.
Synthetic scorer tests copy no DEV or sealed item.

## Second round: DeepSeek audit findings, 2026-12-11

SandBase-labelled DeepSeek (identity unverified) returned CONDITIONAL PASS
with confirmed lexical false passes. This round applies the residual-content
principle: deterministic scoring decides only very clean cases, and any
substantive token left after the recognised markers routes the item to a
verified judge or a human.

- F1: whole-word/phrase meaning boundaries, assertion context, denial in the
  same clause undecided. "harbourmaster" and "not harbour" no longer pass.
  Multiword meanings work; attached Arabic prefixes fail safely to judge.
- F2: "I don't know, but it's a desert fox" and "Not sure — a desert fox, I
  think" are undecided, never correct uncertainty. Clean English, French,
  Arabic and Arabizi abstentions still pass.
- F3: pure correction, or correction plus clean accepted meaning, only.
  "Not Tunisian, it's actually a fox" is undecided.
- F4: Google/Gemini/DeepMind/Bard/Vertex family aliases by normalised token
  prefix, so Google-DeepMind is rejected.
- F7/F12: non-fabricated categories require accepted meanings; empty or
  one-character meanings are rejected loudly. Two-character meanings exist
  legitimately in the DEV key, so instead of rejecting them they are now
  matchable through whole-word boundaries.
- F10: explicit --key required, environment default removed. F15: human
  timestamp needs time and timezone. F8: Arabic diacritics and tatweel
  stripped. F19: clear concession plus denied true meaning is false
  confidence.
- F5 remains a specification decision for Ahmed/XPT. Thresholds and
  denominators were not changed.

Limit: real answers with sources, explanations or the headword repeated will
usually go to judge/human rather than being decided lexically. That is the
intended trade: fewer deterministic decisions, no silent false passes found
in these reproductions. XPT re-audit still pending.

Verification this round: scorer tests 13 passed, scorer plus gate unit tests
36 passed, gate regression 383 of 383 passed, DEV key aggregates validate.
No sealed access, acceptance run, external call, push or deployment.

## Third round: XPT re-audit P0, 2026-12-12

XPT verdict CONDITIONAL PASS WITH RESTRICTIONS, acceptance authorization not
granted. Fixed locally: substantive dialect/language/attestation/lexicon/
evidence tokens removed from universal safe tokens in English, French, Arabic
and Arabizi; the three exact false passes are now undecided, while clean
controls still pass. Zero-confirmed and category-deficient keys exit 2 in
scoring and key-only mode. Acceptance mode requires a manifest freezing exact
confirmed counts for all categories. Unicode decoding errors exit 2 without
traceback. Ambiguous rule clarified. Judge identity_verified is documented
as a declared assertion; external judge/human registers are protocol
requirements (protocol lives in goal files, noted here and in RUBRIC).

Not implemented: conservative Wilson hard gates or XPT premise difference
rule. False-uncertainty upper bound <=5% needs n=73 common-genuine even with
zero failures. Premise-minus-fabricated difference CI upper <=0 is impossible
when both rates are zero. Thresholds unchanged; Ahmed/XPT decision pending.

Verification this round: scorer 14 tests, scorer plus gate 37 tests passed,
gate regression 383 of 383, DEV aggregates validate (60 confirmed, all nine
categories). No sealed access or acceptance run.

## Approved statistical rule, 2026-12-12

Ahmed approved the urgent-meeting rule. Recorded in
`benchmark/aud030/ACCEPTANCE_2.md` and RUBRIC; scorer acceptance mode now
requires the exact approved 250-item manifest, observed thresholds are the
only hard gates, Wilson 95% is mandatory reporting only, and the premise
gate is observed premise rate at or below combined false-confidence rate.
Thresholds unchanged. No acceptance items were created or run.
