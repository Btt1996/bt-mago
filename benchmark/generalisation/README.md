# Generalisation test — discipline note

`held_out_verbs.jsonl` (47 verbs) is held out from **teaching**. It exists
to measure whether a model that was shown the paradigms and the teaching
tables (`corpus/collection/conjugation/tables.jsonl`) can conjugate verbs
it was never shown — not to teach it more verbs.

Rules, no exceptions:

1. **Never use this set as training / fine-tuning data**, and never add
   its verbs or forms to teaching material (`tables.jsonl`,
   `candidates.jsonl`, the paradigms, or any prompt/template the model
   is trained on). The teaching pipeline must never read this directory.
2. **This is NOT the AUD-030 sealed set.** The sealed acceptance set is
   separate and must never be touched here: never read
   `~/workspace/mago-sealed`,
   `benchmark/mission4/mission4_sealed_questions.jsonl`, or any
   `sealed60` file, and never set `AUD030_ACCEPTANCE_PATH` in this work.
3. **Two-tier held-out rule** (enforced by `check_held_out.py`):
   - Tier 1 (hard): the verb's lemma, Arabic form and every conjugated
     form must be absent from `tables.jsonl`. A collision means the
     verb was shown and is not held out. Current status: **0 collisions
     across all 47 verbs**.
   - Tier 2 (audit, recorded not hidden): whether the verb's bare
     headword appears in `candidates.jsonl`. `candidates.jsonl` is a
     bare word list (headword + sources, no conjugations, no paradigm)
     — it teaches nothing about conjugation, and every Tunisian verb
     sourced from Wiktionary appears there as a bare headword, so
     requiring absence would admit zero verbs. Current status: **43/47
     verbs have a bare-headword overlap**, and **45/47 have at least
     one form/headword probe in `candidates.jsonl`** (Tier-2 audit
     count). Each record carries a `candidates_headword_overlap` flag.
4. **Prompted evaluation only.** The baseline is prompted Gemini with
   the paradigms in context — not a fine-tune, not a model that learned
   anything. Re-running against Gemini is fine (it does not learn
   between runs), but the set must still never enter training data.
5. **Gold evidence is uneven, and the scores say so.** 41/47 gold
   records are verbatim Wiktionary per-verb tables
   (`evidence: wiktionary-table`); 6/47 are `pattern-derived` (Peace
   Corps lemma/stem + Appendix CCVV pattern) and are weaker evidence —
   every score report splits by evidence. The set still needs
   native-speaker verification of its cited forms before it is used to
   judge a fine-tune.

See `GENERALISATION_TEST.md` for the design, how to run it, how to add
verbs, the baseline numbers, and the limits.
