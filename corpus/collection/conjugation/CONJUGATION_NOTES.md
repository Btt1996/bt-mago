# Conjugation — coverage notes (Phase 3, 2026-12-09)

## Coverage: target vs achieved

- Target: the ~30 most common everyday verbs (to be, to have, to go, to
  come, to do, to say, to want, to eat, to drink, to see, to know, …).
- Achieved: **30 verbs** in `tables.jsonl` (570 person slots, 9 null).
  - **full: 22** — every form produced by a cited paradigm from an
    attested base, with no noted variation: kteb, 3raf, khdem, shreb,
    sme3, fhem, 3mel, rja3, l3eb, 7ebb, 9al, ken, chouf, jeb, 9oum,
    mcha, ja, nsa, 9ra, 3ta, bda, 7ki.
  - **pattern-only: 8** — paradigm-derived but with a noted uncertainty
    (stem vowel, irregularity, or no per-form attestation): khrej,
    dkhel, wsel, 7att, 3ich, kle, 3awen, 3and.
  - **unclassified: 0** in this batch — but the other ~246 candidate
    verbs in `candidates.jsonl` are still unclassified and unconjugated.
- Classes: CCVC-sound 12, CCVV-final-weak 8, CVVC-hollow 6,
  CVCC-doubled 2, V3-derived 1, special 1.
- Nulls (9): imperative of ja (3), kle (3), 3and (3) — see below.

## Sources consulted (all verified to exist; see paradigms.md)

- Wiktionary, Appendix:Tunisian Verb Groups (7 groups + worked
  examples habb, qaal, nsee, qrob, 3abbe, hassel, staad).
- Lingualism, Tunisian Arabic Grammar (ktib model verb; imperative,
  negation, future, progressive).
- Peace Corps, Tunisian Arabic (ED401742, 1988) and English-Tunisian
  Arabic Dictionary (ED183017, 1977), via archive.org full text.
- Scholes & Abida, Spoken Tunisian Arabic (Peace Corps, 1966, ED294424).
- Univ. of Wisconsin LCTL, The Verb Forms of Tunisian Arabic.
- wali.com.tn Tunisian tenses guide (full mcha tables).
- 17-minute-languages Tunisian verb trainer (3and paradigm only).

## What could NOT be verified

- Imperatives of **ja** (to come) and **kle** (to eat): Wiktionary flags
  jee/klee as imperative exceptions, but no cited source gives the
  Tunisian forms. Left null rather than guessed.
- **3and** (to have) has no imperative; it is not a verb at all
  (preposition + pronoun suffixes). Past is a ken-phrase.
- CCVC present stem vowel (e/o/u) for **khrej, dkhel, wsel, 7att**:
  sources disagree or are silent (Lingualism gives hutt vs Wiktionary
  w=o for 7att; khrej/dkhel u vs o). Needs native-speaker confirmation.
- **3ich** hollow weakness pair (a,i) is not in Wiktionary's listed
  pairs; **3awen** V3 plural -u forms follow the cited table literally
  and are unattested per-form; **kle** present stem vowel (nekel) is
  paradigm-derived, not directly attested in the cited sources.
- No passive, causative, participle, or dual forms tabulated.
- No Tunisian-vs-Algerian/Moroccan contrast could be sourced for every
  verb; the contrasts in paradigms.md rest on the Lingualism merger
  facts (single 2s pronoun, zero copula) and the bech future particle.
- Spelling: Derja has no standard orthography; Arabic forms use common
  unvocalised spellings and will vary by writer.

---

# Conjugation — completion (Phase 3b, 2026-12-09)

Ahmed's order after the first report: finish the remaining verbs
first, before Session B, lexicon growth, or wiring the gate in.

## Coverage: final

- Candidate verb records in `candidates.jsonl`: **276**. The naive
  "276−30 = 246 remaining" was wrong: only 15 of the 276 records
  match a first-batch lemma by form (several records are inflected
  forms of done verbs, e.g. `t7eb` → `7ebb`, `ta3ref` → `3raf`).
  Re-measured remaining set: **261 records**, resolved in 6 parallel
  batches (`batches/batch-1..6.json`) and merged by
  `merge_batches.py` (deterministic, re-runnable, idempotent).
- **`tables.jsonl` now holds 180 verbs: 135 full, 45 pattern-only,
  9 null slots** — all 9 nulls are the first batch's ja/kle/3and
  imperatives; the new batch has zero nulls.
- Classes (all 180): V1/V2-derived 80 · CCVC-sound 37 · CVCC-doubled
  17 · CVVC-hollow 17 · CCVV-final-weak 19 · V3-derived 7 · special 3
  (3and, tsel, qna3).
- **`dispositions.jsonl` (112 records)** accounts for the rest:
  linked 16 · out_of_scope 71 · uncertain 25. Reconciliation
  verified by script: all 261 input candidates covered exactly once;
  no duplicate lemmas or Arabic forms; gate regression harness still
  **140/140 PASS** after the merge.

## Coordinator adjustments at merge time

Recorded in `merge_batches.py`; all verified before applying:

- Duplicate **jbed** (batch-1 extra-lemma copy vs batch-2 direct
  candidate cand-0425): forms verified identical, kept the direct
  candidate.
- Duplicate **رص** (batch-1 `rass` vs batch-3 `raSS`): forms verified
  identical modulo the Ṣ spelling; kept one record as `rass` (plain-s
  convention, see paradigms.md), re-keyed to the direct candidate
  cand-0527, notes merged.
- **zraq** (cand-0554) demoted from pattern-only to UNCERTAIN: the
  lemma rests on a garbled Peace Corps ED183017 OCR line and its
  present stem vowel is unattested in any cited Tunisian source. Its
  partial past/imperative forms stay in `batches/batch-3.out.jsonl`
  for reference, not admitted.
- **qawwed** (cand-0802) downgraded full → pattern-only: its
  Wiktionary table was read from a web-search snippet, not a direct
  page read.
- **danna** (cand-0504) downgraded full → pattern-only: Tunisian
  attribution is inferred from a Group V1 Tunisian-template table;
  the dialect-section header was not visible and the entry is
  labelled "(regional)".
- Mechanical checks run on all tables (past-3s_m vs lemma vowel,
  present prefixes, imperative derivation, 1s=2s past, 2s_m=3s_f
  present): 11 warnings, all traced to documented patterns — the
  lemma/3s_m vowel difference is the first batch's own convention
  (kteb vs ktib); khdha's imperative (khoudh) is a documented
  exception like ja/kle; frak/ftun imperatives follow the
  xraj → uxruj rule; ghargher follows the quadriliteral farfet
  pattern.
- One merge-script bug caught during the work: the first version was
  not idempotent and double-appended on re-run (330 records); the
  file was restored from git HEAD and the script fixed with a
  deduplication guard; a re-run now reports "existing 180 + new 0"
  with identical counts.

## Uncertain dispositions (25) — needs a native speaker

- Rate-limit-blocked Wiktionary re-reads (retry candidates once the
  limit clears): cand-0959 ناخذ / cand-0960 ناخو ("I take" — Tunisian
  lemma/paradigm unestablished), cand-1003 وفى (Tunisian "finish/run
  out"; MSA wafā "fulfil" is a different verb), cand-1037 ڨرس
  (Form II garras vs Form I gars unresolved).
- Modal/auxiliary ambiguities: cand-0966 نجم (modal "can"
  najjem/njem), cand-0911 مزال ("still" — particle/auxiliary vs
  defective verb), cand-0609 شاخ (cha5, "have a good time" — present
  vowel unattested, past forms inconsistent across sources).
- Genuine verb, no table: cand-0582 ستحق (st7a9, "to need"; 1s past
  attested in an example, no conjugation table, no present vowel).
- Competing lemmas: cand-0745 فك (CVCC fakk "untie/snatch" vs Form II
  fakkir "think/remind" — different lemma), cand-0332 بعبص (ba3bes;
  Wiktionary gives only a vulgar sense, no Tunisian table; quadriliteral
  Form Iq not in paradigms.md).
- No cited source at all (screening unsure / OCR noise): cand-0558
  زعب, cand-0573 ساسى, cand-0585 ستفايل, cand-0586 ستكوزى,
  cand-0746 فكتر, cand-0852 كونسا, cand-0867 لاجى, cand-0884 لنسى,
  cand-0962 ناڥا, cand-0963 ناڥى, cand-0977 هر, cand-1019 ڥرفا,
  cand-1020 ڥرفى, cand-1043 ڨرڥ, cand-0554 زرق (see above).

## Screening verdicts proven wrong by the cited sources

The pattern from the first batch continued at scale: dozens of
MSA-verdict verbs have genuine Tunisian entries with distinct senses
(7raq "to burn / emigrate illegally", dall "to barely see", khlat
"to catch up", dabber "to decide for someone", thabbet "to focus",
qouren "to last a century" not "to compare", kouren "to contract
coronavirus", ka3rer "to repeat over and over"). Each correction is
noted in the verb's record. Conversely, 45 Tunisian-screened records
turned out to be non-verbs (particles, nouns, phrases, interjections)
and went to out_of_scope. The screening verdict is a triage signal,
not a fact.

## New classes documented

- V1/V2-derived is now the largest class (80 verbs) — see
  paradigms.md.
- `tsel` (passive hollow, Group PCVVC) and `qna3` (Peace Corps-derived)
  filed as special; paradigms.md documents them.
- Spelling convention settled: ṣ = plain "s" in arabizi (wsel, 7sol,
  rass); a batch-3 record writing capital S (raSS) was respelled at
  merge time.
