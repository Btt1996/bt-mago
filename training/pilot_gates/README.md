# MAGO pilot gates — frozen tier-weighted subset (lane B, 2026-12-13)

Preparation only. No training run, no GPU, no push, no deployment, no public
or acceptance claim, no sealed or ACCEPTANCE-2 material accessed. Ahmed
approved the gated hybrid sequence starting with evaluation plumbing and
frozen-subset preparation; a training run still needs his separate explicit
approval once the gates are evidenced (frozen base baseline, this subset,
predefined protocol, confirmed free GPU access).

XPT has not been brought in by Ahmed, so there is no independent audit of
provenance, contamination, tier weighting, or evaluation design. That gap
stays named; nothing here replaces it.

## Files

- `build_subset.py` — reproducible build from the big clean dataset
  (read-only; input hashes must match `training/big_dataset/MANIFEST.json`).
- `verify_subset.py` — hashes, schema, licences, PII patterns, duplicates,
  split disjointness, repeat counts, exclusion rules, public DEV 8-gram and
  held-out form screens, protocol/native-prompt hashes.
- `train_pilot.py` — QLoRA script for the frozen subset, dry-run verified
  only; refuses a real run without explicit training approval.
- `EVALUATION_PROTOCOL.md` — predefined adapter-vs-base and native protocol,
  sha256 `479dadbcea0e944f6e76f778f688b923790fcb1ae069bb6cc0d681874245b3e9`.
- `native_prompt_ids.json` — 42 validation prompt IDs, deterministic.
- `MANIFEST.json` — exact counts, exclusions, contamination metadata, hashes.
- `data/train.jsonl`, `data/validation.jsonl` — local and gitignored, like
  the big dataset. In this worktree: `/tmp/mago-subset/training/pilot_gates/data/`.

## Subset

Train 4,280 unique rows, 4,765 effective after repeat counts; validation
584 rows, repeat count 1 throughout, disjoint from training, never trained
on and never used for checkpoint selection.

| Tier | Train unique | Repeat | Train effective | Validation |
|---|---:|---:|---:|---:|
| synthetic_conversations | 2,904 | 1 | 2,904 | 520 |
| cultural (proverbs) | 870 | 1 | 870 | 32 |
| verified_lexicon | 249 | 2 | 498 | 11 |
| verified_conjugation | 118 | 3 | 354 | 11 |
| provisional | 139 | 1 | 139 | 10 |

Rows are stored once with an integer `repeat_count`; `train_pilot.py` expands
and deterministically shuffles (seed 42). One pilot epoch, effective batch
32, 149 optimizer steps.

Weighting rationale: verified conjugation is the measured skill and the
lexicon the attested reference, and both are tiny next to synthetic text, so
they are repeated 3x and 2x within the single epoch — enough to matter
without the dozens of repetitions that would memorise tables and citation
URLs. Conjugation rows are long, so 354 effective rows are already about
22% of effective words (42,588 of 194,946); lexicon is about 11%. Provisional
rows and proverb explanations are not native-validated, so they are not
upweighted. Synthetic is not randomly capped: the exclusion rules below
already cut it from 10,705 to 2,904 train rows (61% of effective rows), and
discarding surviving conversation at random would only cut register
diversity. The curriculum knowledge tier (264 train, 11 validation) is left
out of the pilot: official chapter titles are not Derja conversation and
test none of the pilot's questions; it remains in the big dataset.

## Exclusion rules (first match, synthetic unless stated)

The synthetic source says it is not a factual knowledge base, its generator
is unnamed, and native review was claimed by its author but not independently
verified. Inspection of sampled rows showed medical advice, factual and
cultural claims, and invented administrative procedures. Keyword matching is
token-based with Arabic prefix/suffix variants (Arabic, French, English
terms in `build_subset.py`), not substring matching.

| Rule | Train | Validation |
|---|---:|---:|
| tier_knowledge_curriculum_not_pilot | 264 | 11 |
| medical_health_keyword | 2,789 | 404 |
| factual_synthetic_task (general_knowledge, cultural_knowledge) | 3,632 | 677 |
| procedural_task_oriented | 830 | 111 |
| legal_admin_finance_keyword | 233 | 27 |
| numeric_date_price_specific_in_answer (non-storytelling) | 317 | 42 |

This is deliberately conservative and still imperfect: keyword and category
rules remove some harmless rows and cannot catch every invented specific or
unsafe answer in surviving advice, opinion, student-life, or conversation
rows. The subset is pilot-scale experimental data, not vetted Derja.
Arabizi remains severely underrepresented: train script counts are 3,668
Arabic, 599 mixed, 13 Latin.

## Contamination and verification

Reused `training/big_dataset/build_dataset.py`'s mechanism on every kept row:
public DEV word-8-grams (60 DEV rows, 65 8-grams) and the strict held-out
verb lemma/form token screen (47 verbs, 678 forms screened; file sha256 in
the manifest, items not printed here). Kept-row collisions: 0. Sealed and
ACCEPTANCE-2 material was never read, so sealed decontamination is not done
here and remains for the authorised separate process.

Verified 2026-12-13:

- `verify_subset.py`: PASS (hash/schema/licence/PII/dedup/split/repeat/
  exclusions/DEV-8gram/held-out-disjoint/protocol).
- Deterministic rebuild to a separate directory: byte-identical train,
  validation, manifest, and native prompt IDs.
- Big dataset originals unchanged: train
  `7832b899703e1e97c7b61b025c92304ac76f5fbe39884f581560a7b216eaffd7`,
  validation `806bec3a95504cb69bc7549f6b5904a7a59497bf38d2b0918a44a7425951c97b`.
- Subset hashes: train
  `a8672b25d6fcd6ef83d42fcd4266fe1060414e981fb55c3e42e988f5bdc8feb3`,
  validation `f9033007250a2449ded4cc0345b30c3e9fc024763bbed5a058710b77a608a441`.
- `train_pilot.py --dry-run`: PASS, 149 optimizer steps, no model loaded.
  Without the approval flag a real run refuses to start.

No outside model critique was used; tier weights were decided and verified
locally.

## Training script and remaining gaps

`train_pilot.py` adapts the old pilot `train.py` (Mission 4A section 8):
Qwen/Qwen3-4B-Instruct-2507, 4-bit NF4 double quantisation, LoRA r=16,
alpha=32, dropout 0.05, all-linear, lr 1e-4 cosine, batch 4 x 8, seq 1024,
seed 42, gradient checkpointing, 1 epoch, completion-only loss. Changes:
frozen hashed subset with repeat expansion, validation excluded, precision
chosen by GPU support instead of hardcoded bf16, approval gate.

Gaps, honest: TRL SFTTrainer runtime is still to verify on Kaggle. The old
package was compile and dry-run only, with no GPU or training stack, and
whether its notebook's pinned set (transformers 4.48.3 / trl 0.15.2 /
peft 0.14.0 / bitsandbytes 0.45.3 / torch 2.5.1) supports
Qwen/Qwen3-4B-Instruct-2507 was never tested — compatibility is unverified,
not established either way. Free Kaggle/GPU access is not confirmed in this
lane. The frozen base baseline is lane A's gate. Held-out gold has no native
verification. One native rater is not a panel. ACCEPTANCE-2 is mandatory
before any public or acceptance claim (see protocol).

## Rebuild

    python3 training/pilot_gates/build_subset.py --input-dir <big dataset data dir>
    python3 training/pilot_gates/verify_subset.py
    python3 training/pilot_gates/train_pilot.py --dry-run
