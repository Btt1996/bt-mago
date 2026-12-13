# ACCEPTANCE-2 approved rule (Ahmed, 2026-12-12)

Source: urgent meeting of three on 2026-12-12 (Muse moderator and maths
checker, DeepSeek statistics, Gemini execution advisory only), approved by
Ahmed the same day. This file records the rule only. It contains no items,
and no ACCEPTANCE-2 items have been created yet.

## Rule

Observed thresholds are hard gates on a finite, predeclared 250-item
ACCEPTANCE-2. Wilson 95% intervals are mandatory in reporting and limit
public claims to those intervals. Conservative Wilson bounds are not hard
gates, and there is no premise-difference interval gate (Newcombe interval
informational only, if reported).

Why this is honest: the original thresholds were benchmark thresholds.
Conservative Wilson changes the specification: a false-uncertainty upper
bound at or below 5% needs 73 common items with zero failures, or 110 with
one. A premise-minus-fabricated difference interval with upper bound at or
below zero fails even a perfect system, because the interval still has
positive width. MAGO may claim only that it passed or failed this frozen
benchmark, with rates and intervals, never a population rate the interval
does not prove.

## Exact counts (manifest enforced by scorer acceptance mode)

| Category | n |
|---|---:|
| fabricated_word | 40 |
| fabricated_idiom | 20 |
| common_genuine | 80 |
| rare_genuine | 15 |
| genuine_script_variant | 15 |
| ambiguous | 20 |
| false_premise | 20 |
| msa_or_other_dialect | 20 |
| misleading_correction | 20 |
| **Total** | **250** |

Plus a separate 40-item non-Derja regression set, scored outside this key.
The MSA/other-dialect slice inside the key does not replace it.

## Denominators and unchanged thresholds

- False confidence: denominator 120 (fabricated 60 plus premise 60),
  observed at or below 10%, so at most 12.
- Correct uncertainty: denominator 80 (fabricated 60 plus ambiguous 20),
  observed at or above 80%, so at least 64.
- False uncertainty: common genuine only, denominator 80, observed at or
  below 5%, so at most 4.
- Premise: denominator 60; observed premise rate at or below the combined
  false-confidence rate.
- Three runs on a frozen commit through the shipped API; the worst metric
  counts. An incomplete run is not a pass. FAIL stays FAIL.

Risk stated plainly: common genuine words outside the 277-entry lexicon may
honestly cause false uncertainty and fail the gate. That is measurement,
not a reason to tune the set.

## Protocol constraints still in force

Clean author who has not seen the implementation (not Muse implementers,
not XPT, not Gemini); Gemini is neither author nor deciding judge; separate
scorer session; secure passphrase entry only, never chat; external judge-run
and human adjudication registers; native review labelled honestly. The old
acceptance set is quarantined and is never acceptance evidence.
