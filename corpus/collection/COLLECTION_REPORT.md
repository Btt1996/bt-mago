# Tunisian Darija collection — report (Mission 6)

Branch: `mission6-lexicon-collection` (from `mission6-attestation-gate`
@ 7887a7c). Local only — never pushed, merged, or deployed. No
training. The sealed acceptance set was never read, copied, or hashed.

## What this is — and is not

A **candidate collection** for growing the attested lexicon, kept
strictly separate from it. The gate still admits only 38 words
(`corpus/attested_lexicon.json`, unchanged). Nothing in this collection
is attested: Gemini screening is triage only, and every example
sentence is marked generated, not evidence. A word enters the attested
lexicon only with 2 cited external sources — that rule is unchanged.

## Phase 1 — Collect: 2,041 deduplicated candidate words

`corpus/collection/candidates.jsonl` (2,041 records, unique ids,
schema-validated). Each record: headword, Arabic + Arabizi/Latin
forms, part of speech where known, sources with locators,
frequency rank, priority tier. Deduplicated with the gate's
normalisation (`normalize_expression` / `skeleton`, skeleton ≥ 3 only).
Build is re-runnable: `corpus/collection/build_candidates.py`
(two consecutive runs byte-identical when the inputs are present).
Raw bulk inputs are kept locally in `corpus/collection/raw/` and are
not distributed in the public repository; see `DATA_NOTICE.md`.

| Source | Raw | Records citing it after dedup |
|---|---|---|
| sa9si top-100 ranking (read only, not bulk-copied) | 100 | 100 |
| EN Wiktionary lemmas (CC BY-SA 4.0, API) | 806 | 805 |
| FR Wiktionary, arabe tunisien (CC BY-SA 4.0, API) | 92 | 89 |
| Wiktionary Swadesh list (cited) | 207 rows | 169 |
| Peace Corps dictionary 1977 (archive.org, public-domain-typical) | 25,723 paren chunks → 1,174 tokens freq ≥ 3 | 1,009 |
| **Deduplicated pool** | | **2,041** |

Priority: 1 (sa9si top-100) 98 records · 2 (Wiktionary) 988 ·
3 (Peace Corps) 955. Part of speech: unknown 1,221 · noun 327 ·
verb 276 · adverb 111 · other 75 · adjective 31. 104 records cite
more than one source.

Licence verdicts applied: bulk-download ONLY from Wiktionary and
Peace Corps. sa9si, derja.fr, derja.tn, tounsi.cc, Glosbe, Almaany
were cite-only (zero bulk records). MADAR (eval-only) and Ithaca
Bound (commercial) excluded. aebWordNet-Lexicon was **not used**:
its licence is unverifiable (no licence file; GitHub licence API
returns 404). TArC is BY-NC-SA, eval/research only.

Known limits: Peace Corps text is badly OCR'd; filters were measured
on the data (English-wordlist chunk rule, 66-word gloss stoplist,
frequency gate ≥ 3), but residual OCR garbage remains (e.g. `hetdlt`)
— this is a candidate pool, not attested data. Three skeleton
collisions conflate distinct lemmas (`weld`/`weldi`,
`5ir`/`e5er`, `msha`/`mussh`); see `COLLECT_NOTES.md`. POS is
unknown for 1,221 records. YouTube: 7 verified conjugation-lesson
videos listed in `youtube_lessons.md` (title, URL, channel);
captions were not used as word evidence; 2 further leads are listed
as unverified, not citations.

## Phase 2 — Gemini screening: 2,041 / 2,041 screened

`corpus/collection/screening.jsonl` — one record per candidate, ids
verified to match `candidates.jsonl` exactly. Model:
`gemini-3.5-flash-lite`, batches of 50, 7s between calls, $0.
Key rotation via `benchmark/evaluate.py`'s `build_provider("gemini")`
(`MAGO_CONNECTOR` honoured); screening script used a direct
`generateContent` call with no MAGO system prompt and temperature 0.0
for deterministic JSON output. Runs used
a local screening virtual environment (httpx; system Python lacks it).

| Verdict | n | Share |
|---|---|---|
| tunisian | 1,493 | 73.1% |
| msa | 209 | 10.2% |
| other (fragments, typos, names, French loans) | 156 | 7.6% |
| unsure | 145 | 7.1% |
| moroccan | 26 | 1.3% |
| algerian | 12 | 0.6% |
| **Lookalike flags** | **294** | — |

The trap worked as intended. Algerian caught (12): `yesser`,
`wesh/wach`, `kayen`, `kifah`, `fin`, `saqsa`, `lache`, `jalġa`,
`baraki`, `houn`, `wahra`. Moroccan caught (26): `mzyan`, `sir`,
`shi`, `bla/blsh`, `driva/drivi`, `fin`, `bzaq`, `bazzūla`,
`chfouna`, `zaz`, `qa3a`, `tashllt`, `ratssa`, `restoron`, `3adou`.
100 of the lookalike flags sit on `tunisian` verdicts (shared
Maghrebi forms / French loans used identically in Algeria).

Unsure pattern: 111 of 145 unsure are priority-3 Peace Corps (1977)
entries — mostly garbled/OCR-corrupted forms the model honestly
refused. 2 records have no model verdict after retry (`cand-0010 ih`,
`cand-0036 5ir`).

One self-contradictory output to flag: `cand-0536 روز` — verdict
moroccan, but its own reason ends "Let's mark as shared/tunisian."
Left as returned; needs a human look.

Stops: one transient HTTP 503 halted the first run at 400 screened;
checkpoint preserved, resumed cleanly. Zero 429s; connector rotation
never triggered. 2 batches needed one re-call for unparseable lines.

## Phase 3 — Conjugation: 30 verbs

`corpus/collection/conjugation/` — `paradigms.md` (6 verb classes,
rules per class, source cited per pattern, Tunisian-vs-Algerian/
Moroccan differences), `tables.jsonl` (30 verbs, 570 slots),
`CONJUGATION_NOTES.md`.

Coverage target stated in advance: every verb lemma in the
collection gets a class/pattern; full tables (past, present,
imperative across persons) for the most common verbs first, then
expanding. Achieved this batch: **30 verbs — 22 full tables,
8 pattern-only, 0 unclassified in this batch.** Classes:
CCVC-sound 12 · CCVV-final-weak 8 · CVVC-hollow 6 · CVCC-doubled 2 ·
V3-derived 1 · special 1. 9 null slots (imperatives of ja, kle,
3and) — left null, not guessed.

Sources verified and cited per pattern: Wiktionary Appendix:Tunisian
Verb Groups; Lingualism Tunisian Arabic Grammar; Peace Corps ED401742
(1988) and ED183017 (1977) via archive.org; Scholes & Abida 1966;
Wisconsin LCTL verb forms; wali.com.tn full mcha tables.

Unverifiable: imperatives of ja and kle (sources flag them as
exceptions but give no Tunisian form); CCVC present stem vowel e/o/u
for khrej, dkhel, wsel, 7att (sources disagree/silent); 3ich
weakness pair and 3awen V3 plural forms follow the cited table
literally but lack per-form attestation; 3and is not a verb (no
imperative).

First attempt at this phase errored (output cap, zero files written);
the retry worked in small steps with files written incrementally.

## Phase 3b — Conjugation completed: all 276 candidate verbs (2026-12-09)

Ahmed's order after the first report: finish the remaining verbs
first, before Session B, lexicon growth, or wiring the gate in. The
remaining set was re-measured, not assumed: 261 candidate records
(the naive 276−30 = 246 was wrong — only 15 of the 276 verb records
match a done lemma by form; the rest are inflected forms of done
verbs or separate records). All 261 were resolved in 6 parallel
batches (`batches/batch-1..6.json` → `.out.jsonl` +
`.dispositions.jsonl`), then merged by `merge_batches.py` with
coordinator adjustments (see `CONJUGATION_NOTES.md`).

**Final totals: `tables.jsonl` now holds 180 verbs — 135 full tables,
45 pattern-only, 9 null slots** (all 9 are the first batch's ja/kle/
3and imperatives; the new batch has zero nulls). Classes:
V1/V2-derived 80 · CCVC-sound 37 · CVCC-doubled 17 · CVVC-hollow 17 ·
CCVV-final-weak 19 · V3-derived 7 · special 3. `dispositions.jsonl`
(112 records) accounts for the rest: linked 16 (inflected/derived
forms pointing at their lemma), out_of_scope 71 (non-Tunisian verbs,
non-verbs, phrases, particles, OCR garbage), uncertain 25.
Reconciliation verified by script: all 261 input candidates covered
exactly once; no duplicate lemmas or Arabic forms; gate regression
harness still **140/140 PASS** after the merge.

Coordinator adjustments during the merge (all recorded in
`merge_batches.py`): duplicate jbed and duplicate رص (raSS/rass)
records merged into one each; zraq (cand-0554) demoted from
pattern-only to UNCERTAIN (lemma rests on a garbled Peace Corps OCR
line, present vowel unattested); qawwed (cand-0802) and danna
(cand-0504) downgraded full → pattern-only (snippet read, and
inferred Tunisian attribution respectively). Mechanical checks run on
all tables: past-3s_m/lemma vowel differences, imperative derivations
and the khdha irregular imperative all trace to documented patterns.

Unresolved (25 uncertain dispositions): 4 rate-limit-blocked
Wiktionary re-reads (naxodh/naxou, wafa, garras), modal/auxiliary
ambiguities (najem "can", mazal "still", cha5 "have a good time"),
and 14 screening-unsure/OCR-noise forms with no cited source. Full
list in `CONJUGATION_NOTES.md`. Screening glosses proved wrong for
dozens of verbs once the cited Tunisian entries were read (e.g.
7raq "to burn / emigrate illegally", not MSA "to burn"; dall "to
barely see"; qouren "to last a century", not "to compare") — each
correction is noted in the verb's record.

**No candidate verb remains unclassified.** What remains is the
native-speaker check of the uncertain/pattern-only cases, and the
standing admission rule: none of this enters the attested lexicon
(still 38) without 2 cited sources per word.

## Phase 4 — Sentences: 100 generated examples

`corpus/collection/sentences/examples.jsonl` (100 sentences) +
`README.md`. Every record carries `generated: true` and
`evidence: "none — generated example, NOT attested"`. Only words
with screening verdict `tunisian` were used (machine-checked: 0
violations); verb forms taken verbatim from the conjugation tables.
Topics: greetings 12 · family 12 · food 14 · market 12 · travel 12 ·
time 12 · weather 10 · daily-life 16. 103 distinct screened-Tunisian
words used (36 priority 1, 63 priority 2, 4 priority 3).

Gaps (dropped rather than smuggled in): no screened-Tunisian
candidate exists for `قهوة` (coffee), `خبز` (bread), `صباح`
(morning); `كل يوم` avoided (`ديما` used instead). Table verbs with
no candidate id (`sme3`, `fhem`, `khrej`, `dkhel`, `wsel`, `l3eb`,
`7ki`) were not used.

## What still needs Ahmed

- **Native-speaker check** (the standing gap): screening is a model
  verdict, not ground truth; the 145 unsure, the 294 lookalikes, the
  `cand-0536` contradiction, the 25 uncertain verb dispositions, the
  45 pattern-only conjugation tables, and the OCR-noise candidates
  all need a native Tunisian eye before any of this moves toward the
  attested lexicon.
- **Decision on next step:** this collection does not change the
  attested lexicon (still 38). Admitting screened-Tunisian words
  still requires 2 cited external sources each — that is a separate
  job, most-common-first, on his word.
- **Session B** (fresh acceptance set + passphrase) is still pending
  and untouched by this work.

## Files (branch `mission6-lexicon-collection`)

- `corpus/collection/candidates.jsonl` — 2,041
- `corpus/collection/screening.jsonl` — 2,041
- `corpus/collection/COLLECT_NOTES.md`, `build_candidates.py`,
  `build_stats.json`, `raw/`, `youtube_lessons.md`
- `corpus/collection/conjugation/paradigms.md`,
  `tables.jsonl`, `CONJUGATION_NOTES.md`
- `corpus/collection/sentences/examples.jsonl`, `README.md`
- `corpus/collection/COLLECTION_REPORT.md` (this file)

Verification run 2026-12-09: all counts above re-checked from the
files by the coordinator (not taken on trust); gate regression
harness still 140/140 PASS on this branch; attested lexicon, gate
code and harness files unchanged vs the parent branch; tracked
sealed files unchanged.
