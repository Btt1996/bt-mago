# MAGO bounded QLoRA pilot — evaluation protocol (frozen before training)

Status: frozen 2026-12-13, before any training run. Its sha256 is recorded in
`MANIFEST.json`. Any change after a training run starts is a new protocol
version and must be reported as a deviation; results may not be re-scored
under silently changed rules. No training, deployment, public claim, or
acceptance claim is authorised by this document. Training still requires
Ahmed's separate explicit training approval once all gates are evidenced,
including a frozen base-model baseline and confirmed usable free GPU access.

## What is being tested, and what is not

The run, if approved, is one bounded internal experimental QLoRA adapter on
Qwen/Qwen3-4B-Instruct-2507 trained only on the frozen subset in
`MANIFEST.json`. It tests (a) pipeline feasibility, (b) measured change
versus the same base model on held-out conjugation, and (c) one native
speaker's blind comparison of Derja responses. It does not prove reliable
Derja, Arabizi competence (the big dataset has only 13 Latin-script rows),
factual reliability, native validation, production readiness, or a
foundation model. Honest label everywhere: Ahmed's own internal experimental
fine-tuned adapter, not a foundation model and not proof of reliable Derja.

Independent-audit gap: XPT has not been brought in by Ahmed. There is no
independent audit of provenance, contamination, tier weighting, or this
evaluation design. A model critique, if any, is not an independent audit
and cannot certify Derja or replace native review.

## Fixed run and comparison rules

- One training run, final checkpoint only. No checkpoint cherry-picking, no
  validation-loss model selection, and no second run or hyperparameter change
  informed by held-out or native-evaluation results. A run that crashes
  before producing the final adapter may be restarted with identical data,
  config, and seed; the crash is reported.
- Base and adapter are scored with the identical harness version, prompt
  template (hash recorded), paradigm text (hash recorded), tokenizer,
  precision/quantisation, and decoding. If the frozen base baseline was
  produced under different precision, prompts, or decoding, the comparison
  is inconclusive until the base is re-scored under identical conditions.
- Decoding for every scored generation: greedy (temperature 0, no sampling),
  same maximum new tokens and stop rules for base and adapter, fixed in the
  harness run record before the adapter is scored.
- Parse failures, empty answers, refusals, and missing slots score as wrong;
  they are also counted and reported separately. No hand-correction of model
  output. The harness's existing light normalisation is the only
  normalisation.
- Held-out items and native prompts never enter training data, prompts for
  training-data generation, or tuning decisions. Reports carry counts and
  hashes, not held-out item lists beyond what the harness's own local result
  file already records.

## A. Held-out verbs: adapter versus base

Set: the existing 47 held-out verbs, 882 scored slots (19 slots per verb
before 11 null slots), 13 irregular verbs; gold evidence 41 verbatim
Wiktionary-table and 6 pattern-derived. The set file's sha256 is recorded in
`MANIFEST.json` and must match the file the harness scores. Gold has not had
native-speaker verification; that limits every conclusion below.

Conditions and endpoints, fixed now:

- Primary endpoint: pattern-given per-form accuracy (correct scored slots /
  882), adapter minus base. Pattern-given is primary because the training
  conjugation rows teach paradigms with their class stated.
- Secondary, reported whatever they show: lemma-only per-form accuracy;
  per-verb accuracy (verb correct only if all its scored slots are correct)
  in both conditions; irregular versus regular per-form; per-class per-form;
  evidence split (Wiktionary-table versus pattern-derived); irregular-trap
  rate on the harness's validated trap slots (26 slots) and, separately and
  labelled provisional, the V3 trap slots (50 slots); parse-failure count.
- The prompted-Gemini numbers from 2026-12-09 are context only. They are not
  the baseline, not a fine-tune, and no pass/fail rule below uses them. The
  only baseline is the frozen base Qwen score under this protocol.

Statistics: slots inside a verb are not independent, so the primary
uncertainty is a paired verb-cluster bootstrap: resample the 47 verbs with
replacement 10,000 times, seed 42, recompute the per-form difference on the
resampled verbs' slots, report the 95% percentile interval. Raw counts are
always reported beside percentages. Secondary endpoints are descriptive;
with 47 verbs and 26 validated trap slots they cannot support fine claims.

Predefined reading of the primary endpoint (difference in percentage
points, adapter minus base):

- Improvement: difference at least +5 points and the 95% verb-cluster
  bootstrap interval excludes 0.
- Failure: difference at or below 0 points.
- Inconclusive: everything else — a small positive difference, an interval
  covering 0, or non-identical scoring conditions.

A trap-rate increase of more than 10 points on the validated slots, or a
per-verb accuracy drop in the primary condition, must be reported as a
regression alongside any primary improvement; it does not silently cancel
the primary reading, and the primary reading does not hide it.

## B. Native evaluation: blind A/B, one native speaker

Rater: Ahmed, a native Tunisian Derja speaker and the project owner. One
native is not a panel: there is no inter-rater agreement, no dialect-region
coverage, and ownership bias cannot be removed, only reduced by blinding.
Results are reported as one native speaker's blind comparison, never as
native validation.

Prompts: 42 prompts fixed before training — the row IDs in
`native_prompt_ids.json`, selected deterministically by `build_subset.py`
from the frozen validation subset (6 per kept synthetic task, 6 cultural),
never trained on and not used for checkpoint selection. Only the prompt is
used; the synthetic reference answer is not gold and is not shown.

Procedure:

1. Generate base and adapter answers to the same 42 prompts, greedy decoding,
   identical settings, no system-prompt difference.
2. A script (not the rater) assigns A/B order per prompt by a seeded hash,
   writes the rating sheet without model names, and writes the A/B key to a
   separate file the rater does not open until every rating is complete.
3. The rater rates all 42 pairs in at most two sittings, without looking up
   training data, and may not revise ratings after unblinding.

Rating sheet, per response: Derja naturalness 1-5 (1 not Derja or
unintelligible, 2 heavily MSA/foreign or broken, 3 understandable Derja
with clear errors, 4 natural with minor slips, 5 what a Tunisian would
actually say); coherence/helpfulness 1-5 (1 non-answer, 5 fully answers the
prompt); flags, any that apply: MSA drift, invented specific or fact,
unsafe advice, unintelligible. Per pair: forced preference A, B, or tie.

Predefined reading: primary native measures are the adapter's share of
non-tie preferences and the mean naturalness difference (adapter minus
base).

- Improvement: adapter preferred in at least 60% of non-tie pairs and mean
  naturalness difference at least +0.3.
- Failure: adapter preferred in at most 40% of non-tie pairs, or mean
  naturalness difference at or below -0.3, or the adapter carries more
  unsafe-advice flags than the base.
- Inconclusive: everything else, including more than half the pairs tied.

Flag counts and coherence are reported in full. 42 pairs and one rater can
detect only large differences; a null result is inconclusive, not proof of
no difference.

## C. Validation loss

The frozen validation subset (disjoint from training, no upweighting) may be
used to report base and adapter loss descriptively. It is mostly synthetic
text from the same generator as the training synthetic tier, so lower loss
partly measures fitting that generator. Loss is never a pass/fail endpoint
and never selects a checkpoint.

## Overall pilot reading, fixed now

- Pilot improvement: held-out primary improvement and native improvement,
  with no unsafe-advice increase.
- Pilot failure: held-out failure or native failure.
- Inconclusive: any other combination, including one improvement and one
  inconclusive. Inconclusive is reported as inconclusive, not rounded up.

Whatever the reading: no public, attestation, system-acceptance, beta, or
deployment claim may be made from this pilot. Before any such claim,
ACCEPTANCE-2 is mandatory — a clean author creates it under the approved
250-item AUD-030 protocol, frozen and hashed, with disjointness checked
through the authorised clean-author and separate scorer process without
exposing items to implementers — plus completed native and held-out
reporting with honest labelling and Ahmed's explicit approval for the claim
itself. No sealed or ACCEPTANCE-2 material was accessed for this protocol.
