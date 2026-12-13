# Example sentences — GENERATED, NOT evidence

> **WARNING — READ FIRST.** Every sentence in `examples.jsonl` is a **generated
> example**. Each record carries `"generated": true` and
> `"evidence": "none — generated example, NOT attested"`. These sentences are
> **NOT attested Derja** and must **never** be presented as attested, never be
> merged into the attested lexicon (`corpus/attested_lexicon.json`, untouched by
> this phase), and never be used as evidence for admitting a word. They are
> teaching/illustration material only.

## What this is

100 short, everyday Tunisian Derja example sentences (Arabic script, Arabizi,
English gloss), built for MAGO GPT Mission 6, Phase 4 (SENTENCES).

| Topic | Count |
|---|---|
| greetings | 12 |
| family | 12 |
| food | 14 |
| market | 12 |
| travel | 12 |
| time | 12 |
| weather | 10 |
| daily-life | 16 |
| **Total** | **100** |

## Generation rule

1. **Words only from screened-Tunisian candidates.** Every content word in a
   sentence maps to a candidate id in `corpus/collection/candidates.jsonl`
   whose verdict in `corpus/collection/screening.jsonl` is `tunisian`.
   Verdicts `moroccan`, `algerian`, `msa`, `other`, `unsure` were never used.
   103 distinct screened-Tunisian words are used: 36 priority 1, 63 priority
   2, 4 priority 3. The 4 priority-3 words are all still verdict `tunisian`
   (`3raf`/`عرف`, `3ta`/`عطى`, `rja3`/`رجع`, `mtar`/`مطر`); they were used
   only where no priority 1/2 word existed for the meaning (e.g. no
   priority 1/2 word for "rain" or "to return"). Every `words_used` id was
   machine-checked against `screening.jsonl` before delivery.
2. **Verb forms only from the conjugation tables.**
   Every conjugated verb in a sentence is a form listed in
   `corpus/collection/conjugation/tables.jsonl` (30 verbs). 27 distinct table
   forms are used (e.g. `nemchi`, `yemchi`, `jet`, `kunt`, `tiktib`,
   `n7ebb`, `na3ref`). If a needed form was null/missing in the tables (e.g.
   the imperatives of `ja` and `kle`), a different verb or a simpler sentence
   was used instead. Verbs with no candidate id at all (e.g. `sme3`, `fhem`,
   `khrej`, `dkhel`, `wsel`, `l3eb`, `7ki`) were **not** used, even though
   their tables exist — there was no screened-Tunisian candidate id to cite.
3. **Coverage gaps (honest).** Some everyday words have no screened-Tunisian
   candidate at all, so sentences needing them were dropped rather than
   smuggled in: `قهوة` (coffee), `خبز` (bread), `ماء` as a standalone word is
   covered via `ماي` (cand-0900), `صباح` (morning), `شمس` (covered via
   `سمش`, cand-0599), `على` is covered only via priority-3 `3la` and was
   avoided — sentences use `في` / `مع` / `من` / `قدام` / `بعد` instead.
   `كل يوم` ("every day") was avoided because bare `يوم` has no candidate;
   `ديما` is used instead.
4. **Arabic spelling of conjugated verbs.** The tables give conjugated forms
   in Arabizi only; the Arabic-script renderings in `derja_arabic`
   (e.g. `نمشي` for `nemchi`, `جات` for `jet`) are the standard Tunisian
   spellings of those exact table forms. Attached clitics are the usual ones:
   definite `الـ`, prepositions `لـ`/`بـ`, pronoun suffixes (`ـي`, `ـك`) on
   `امي`/`امورك`, feminine `ـة` on adjectives (`باهية`, `بنينة`, `حلوة`).

## Files

- `examples.jsonl` — one JSON object per line: `id` (`sent-001` … `sent-100`),
  `derja_arabic`, `derja_arabizi`, `english`, `words_used` (candidate ids),
  `topic`, `generated: true`, `evidence: "none — generated example, NOT attested"`.
- `README.md` — this file.

## Verification performed

A validation script checked the delivered file: 100 records, sequential ids,
all topics in the allowed set, every `words_used` id exists and has verdict
`tunisian`, every Arabic token traces to a listed candidate's Arabic form (or
a table verb form / the 4 noted priority-3 words), every Arabizi token traces
to a listed candidate's Latin form or a table verb form, and every conjugated
verb form appears in `tables.jsonl`. Result: no errors. The sealed acceptance
set was never read, copied, or referenced, and `AUD030_ACCEPTANCE_PATH` was
never set. Nothing was committed.
