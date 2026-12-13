# COLLECT notes — Mission 6 candidate lexicon pool (Phase 1)

Built 2026-12-09 on branch `mission6-lexicon-collection`, by
`corpus/collection/build_candidates.py` (deterministic: two consecutive
runs produce byte-identical `candidates.jsonl`).

**This pool is NOT the attested lexicon.** It is the candidate pool only.
A word enters `corpus/attested_lexicon.json` only later, with 2 cited
external sources; no LLM output is ground truth. Nothing here is attested
Derja. The sealed acceptance set was never read, copied, opened or hashed,
and `AUD030_ACCEPTANCE_PATH` was never set.

## Final pool

- **2,041 deduplicated candidate records** in `candidates.jsonl`
  (`cand-0001` … `cand-2041`).
- By priority: **1 = 98** (sa9si top-100), **2 = 988** (Wiktionary),
  **3 = 955** (Peace Corps / other).
- By part of speech: unknown 1,221; noun 327; verb 276; adverb 111;
  other 75; adjective 31. POS is recorded only where the source states
  it (Wiktionary subcategories; a few sa9si glosses); most Peace Corps
  and FR Wiktionary records are `unknown` by design.
- **104 records cite more than one source.** 98 of the 100 sa9si top-100
  words are priority 1; see "Known skeleton collisions" for the other two.

## Counts per source

Raw inputs (before dedup) vs. records citing the source (after dedup —
a record can cite several sources, so the right column sums to more
than 2,041):

| Source | Raw | Records citing it |
|---|---|---|
| sa9si.com top-100 ranking | 100 | 100 |
| EN Wiktionary, Category:Tunisian Arabic lemmas | 806 | 805 |
| FR Wiktionary, Catégorie:arabe tunisien | 92 | 89 |
| EN Wiktionary, Appendix:Tunisian Arabic Swadesh list | 207 rows | 169 |
| Peace Corps English–Tunisian Arabic Dictionary (1977), archive.org djvu text | 25,723 parenthetical chunks; 17,131 distinct transcription tokens after filtering; 1,174 tokens at frequency ≥ 3; 1,800 at frequency == 2 | 1,009 |

Raw total across bulk sources: 100 + 806 + 92 + 207 + 1,174 = 2,379
standalone inputs (+ 1,800 frequency-2 Peace Corps tokens used
merge-only), deduplicated to 2,041 records.

## Licence verdicts applied

- **Bulk-downloaded (open licence):** EN Wiktionary lemmas (CC BY-SA 4.0,
  via MediaWiki API `categorymembers`); FR Wiktionary Tunisian categories
  (CC BY-SA 4.0, same method); Wiktionary Swadesh list (CC BY-SA 4.0,
  via API `parse` wikitext); Peace Corps dictionary (US-government
  publication, 1977, public-domain-typical, full text from archive.org).
  Attribution: each record's `sources[].locator` is the source page.
- **Cite-only (individual look-ups only, never bulk-copied):** sa9si.com
  (only its published top-100 ranking was read, from
  https://sa9si.com/en/tunisian/ ; its 3,542-word A-Z list was NOT
  copied), derja.fr, derja.tn/Qamous, tounsi.cc, Glosbe, Almaany.
  Only sa9si's top-100 contributed records; the others were not needed
  for this pass and contributed zero records.
- **Not used:** MADAR (eval-only); Ithaca Bound dictionary (commercial
  book); aebWordNet-Lexicon (GitHub repo has no licence file — GitHub API
  licence endpoint returns 404 — so its licence could not be verified,
  and it was not used despite being listed as open in the inventory).
- **Inventory consulted as a map:** belhajjamorsamar/Tunisian-Derja-NLP-
  Resources (131 entries, README fetched 2026-12-09). Follow-ups it
  suggests but this pass did NOT bulk-use: TArC (Tunisian Arabish Corpus,
  CC BY-NC-SA 4.0 — a token corpus, not a wordlist; would need a separate
  extraction pass and a licence check for pool use), derja.ninja (~17,000
  community entries — treat as cite-only, not bulk-copied), Webonary
  "Tunsi" (open web dictionary, not bulk-copied), the Tunisian-Arabic-
  Lexical-Dictionary clitics lexicon (GitHub; not evaluated this pass).

## Method

- **Dedup** uses the gate's own normalisation
  (`corpus/attestation_gate.py`: `normalize_expression`, `skeleton`,
  `lookup_keys`). Two records are the same word if their normalised
  Arabic forms match, or their normalised Latin forms match, or their
  skeletons match (skeleton length ≥ 3 only). Sources merge; the
  first-seen headword is kept. Processing order is priority order
  (sa9si top-100 → Wiktionary → Swadesh → Peace Corps), so priority-1
  headwords win.
- **Forms:** Arabic-script forms → `forms.arabic`; Latin forms containing
  an Arabizi digit (2/3/5/7/8/9) → `forms.arabizi`; other Latin forms →
  `forms.latin`. No forms were invented: Wiktionary titles are used
  as-is, Swadesh rows contribute their Arabic forms and DIN 31635
  transcriptions, Peace Corps contributes its phonetic transcription
  (e.g. `x` = kh, `3` = ayn, `:` length marker stripped).
- **POS:** from Wiktionary subcategories (nouns/verbs/adjectives/adverbs/
  …) and, for a few sa9si entries, from the ranking gloss where
  unambiguous (`9al` verb, `rajel` noun, `behi` adjective, `barcha`
  adverb — the last verified on its own sa9si word page). Everything
  else is `unknown`.
- **Priority / frequency_rank:** 1 = in the sa9si top-100 (rank recorded
  from the published ranking); 2 = in Wiktionary lemmas/Swadesh;
  3 = Peace Corps / other. A record present in several sources takes
  the lowest (most important) priority number.

## Peace Corps parsing — what was done and why it is noisy

The archive.org text is OCR of a 1977 printed dictionary (double-spaced
letters, frequent misreads: `1` for `l`, `0` for `o`, broken Arabic
script). Only the Latin phonetic transcriptions inside parentheses were
extracted (25,723 chunks). Cleaning, each step measured on the data:

1. Strip the `:` length marker; split hyphenated prefixes; drop tokens
   shorter than 3 letters, tokens containing OCR-confused digits 0/1/4/6
   (the transcription only uses 2/3/5/7/8/9), and single-character
   repetitions.
2. **Letter filter:** tokens containing `c`, `o`, `p` or `v` are dropped.
   Measured on frequency-≥3 tokens: `c` 44/44 English, `o` 86/86 English,
   `p` 96% English, `v` 92% English. Only casualties: `pappar`, `huwva`
   (an OCR misspelling of `huwwa`, which survives separately). Genuine
   `e`-tokens (`bershe`, `dhreb`, `mushkle`) were kept, so `e` was NOT
   filtered.
3. **English-gloss filter** (wordlist: dwyl/english-words
   `words_alpha.txt`, 370,105 words — fetched at build time, not
   committed): the dictionary also puts English usage glosses in parens,
   e.g. `(of a camera)`, `(act of gallopping)`, `(business)`. A chunk
   whose every cleaned token is an English word is dropped whole; in a
   mixed chunk the English words are dropped; a single-token chunk is
   kept, so genuine Derja homographs (`hat` = put, `dar` = house,
   `ras` = head, `kan` = was, `law` = if, `mas` = touch, `mat` = died,
   `min` = from, `suq` = market, `walla` = by-God) survive.
4. **Hand-picked gloss stoplist** (66 words, in `build_candidates.py` as
   `PC_ENGLISH_GLOSS_STOP`): single-token glosses that survived step 3
   and have no plausible Derja reading in this transcription system
   (`general` freq 24, `time` freq 24, `light` 10, `business`, `animals`,
   `building`, `water`, `train`, `write`, …). Chosen by reviewing all 135
   Peace Corps tokens that also occur in the English wordlist; the
   genuine homographs were deliberately kept.
5. **Frequency gate:** tokens at frequency ≥ 3 become standalone
   candidates (1,174); tokens at frequency == 2 (1,800) are merge-only —
   they only add a Peace Corps source to a record that already exists
   from another source, never create a record. This is what keeps most
   one-off OCR garbage out of the pool.

Residual noise (stated, not hidden): some OCR garbage survives at
frequency ≥ 3 (e.g. `hetdlt`, `shexslyye`, `tiehri`, `a3tlnl`), and a
few single-token English glosses may remain where the token is also a
plausible Derja spelling. The pool is candidates only, so this is
tolerable — but no Peace Corps-only record should ever be treated as
attested without the later 2-source check.

## Known skeleton collisions (dedup rule consequences)

217 records were merged ONLY via skeleton (their exact normalised forms
differ). Most are legitimate inflected variants of one lemma
(`kalb`/`klab` dog/dogs, `qtal`/`qatl`/`uqtul`, `rokba`/`irkib`/
`rakkib`). A few conflate distinct lemmas — this is the documented
weakness of skeleton matching (see `attestation_gate.py` header) and
follows the Phase-1 dedup rule as specified:

- `weld` (ولد, son; sa9si rank 96) merged into `weldi` (ولدي, my son;
  rank 45) — skeletons both `wld`. The merged record keeps rank 45.
- `5ir` (خير, better; rank 36) merged with `e5er` (اخر, other; rank 48)
  — skeletons both `khr`. The merged record keeps rank 36.
- `msha` (he went) merged with `mussh` (موش, not) — skeletons both `msh`.
- `after` (English gloss) briefly merged with `fitra` via skeleton
  `ftr` — fixed by adding `after` to the gloss stoplist.

That is why priority 1 has 98 records for 100 ranked words: all 100
words are present, but two share a record with another ranked word.

## Dropped / excluded

- EN Wiktionary lemma `צוק` (Hebrew script, Judeo-Tunisian): the
  candidate schema has no other-script bucket, so it was excluded
  rather than misfiled. 1 of 806.
- FR Wiktionary single-character digit entries `2`, `3`, `5`: not words.
- EN Wiktionary single-letter lemmas (`ب`, `ت`, `خ`, `ن`, `و`) were kept.
- Peace Corps Arabic-script text was not parsed (OCR renders it as
  unreadable junk); only the Latin transcription was used.

## What could NOT be got (blocked / failed / out of scope)

- sa9si A-Z list (3,542 words): deliberately NOT bulk-copied (cite-only).
  Only the published top-100 ranking was used.
- derja.tn/Qamous (18,192), tounsi.cc (18,349 claimed), derja.fr
  (2,106), Glosbe, Almaany: cite-only; zero records taken in bulk.
- MADAR, Ithaca Bound: excluded by licence verdict (see above).
- aebWordNet-Lexicon: licence unverifiable (no licence file); not used.
- FR Wiktionary Tunisian categories hold only 92 pages — small by
  nature, not a fetch failure.
- YouTube captions were not used as evidence for any word in this pass
  (see `youtube_lessons.md`); caption availability was verified only
  where a title/description states it.
- No Derja verb-conjugation tables were extracted in this pass; the
  YouTube lesson list is a reference list, not word data.

## Files

- `candidates.jsonl` — 2,041 records, one JSON object per line
  (schema: `id`, `headword`, `forms{arabic,arabizi,latin}`, `pos`,
  `sources[{name,locator}]`, `frequency_rank`, `priority`).
- `youtube_lessons.md` — 7 verified conjugation/listening videos.
- `build_candidates.py` — the build script (re-runnable, deterministic).
- `build_stats.json` — machine-readable counts for this run.
- `raw/` — the bulk inputs as fetched (EN/FR Wiktionary title lists and
  POS map, Swadesh wikitext, Peace Corps djvu text). The English
  wordlist used for the gloss filter is not committed; the script
  fetches it from
  https://raw.githubusercontent.com/dwyl/english-words/master/words_alpha.txt
  (or reuses `/tmp/lexcollect/words_alpha.txt`).

## Validation

- Schema check passed on the final file: 2,041 records, unique ids
  `cand-0001`…`cand-2041`, all fields present, all locators http(s),
  `frequency_rank` only on priority-1 records (98), every record has
  at least one form and one source.
- Nothing was committed (the coordinator commits), nothing was pushed,
  merged, deployed or trained. No sealed material was touched.
