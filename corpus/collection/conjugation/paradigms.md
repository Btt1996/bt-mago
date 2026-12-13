# Tunisian Darija verb paradigms

Scope: conjugation patterns for the ~30 most common everyday verbs in
`tables.jsonl`. Forms are given in Arabizi (digits 2/3/5/7/9) and Arabic
script. Derja has no standardised spelling; Arabic forms here use the
common unvocalised spellings found in `candidates.jsonl` and the cited
sources. Variant spellings exist and are not errors.

## Sources (all verified to exist, 2026-12-09)

- [S1] Wiktionary, "Appendix:Tunisian Verb Groups",
  https://en.wiktionary.org/wiki/Appendix:Tunisian_Verb_Groups — 7 verb
  groups (CVCC doubled, CCVC sound, CCVV final-weak, CVVC hollow,
  V1/V2/V3 derived), with full worked examples ḥabb, qrob, nsee, qaal,
  ʕabbe, ḥaṣṣel, ṣṭaad. The "infinitive" is the 3s_m past form.
- [S2] Lingualism, "Tunisian Arabic Grammar",
  https://resources.lingualism.com/maghrebi-arabic/tunisian-arabic-grammar/
  (publ. 2018, upd. 2025-12-30) — past/present/imperative/negative and
  future with the model verb ktib (to write); vowel-shift and
  imperative-vowel rules.
- [S3] Peace Corps, "Tunisian Arabic" (Ben Abdelkader et al., 1988),
  ERIC ED401742, https://archive.org/stream/ERIC_ED401742/ERIC_ED401742_djvu.txt
  — grammar points: present simple, imperative, past tense groups 1–2,
  "to be (ku:n)". The related dictionary is ED183017,
  https://archive.org/stream/ED183017/ED183017_djvu.txt (Ben Abdelkader
  et al., July 1977); its lexicon section states the grammar points.
- [S4] Scholes & Abida, "Spoken Tunisian Arabic" (Peace Corps/Indiana
  Univ., 1966), ED294424 — 12-week course, grammar/morphology notes.
- [S5] Univ. of Wisconsin LCTL, "The Verb Forms of Tunisian Arabic",
  https://wisc.pb.unizin.org/lctlresources/chapter/the-verb-forms-of-tunisian-arabic/
  — MSA verb forms I–X as used in Tunisian, incl. passive tfaʕʕal.
- [S6] wali.com.tn, "Do You Need to Learn Tunisian Arabic Tenses…",
  https://wali.com.tn/blog/do-you-need-to-learn-tunisian-arabic-tenses-to-speak-fluently-a-complete-guide-to-past-present-and-future-in-derja
  — full past/present tables for mcha (to go); future = bech + present.

## Shared rules (all classes)

- Past suffixes [S2]: 1s/2s *-t* (identical), 3s_m bare stem, 3s_f *-et*
  (with stem-vowel shift), 1p *-na*, 2p *-tu*, 3p *-u* (with stem-vowel
  shift). Gender is distinguished only in 3s; 2s has ONE pronoun, inti,
  for m/f [S2].
- Present prefixes [S2]: 1s/1p *n-*, 2s/3s_f *t-*, 3s_m/3p *y-*;
  plural suffix *-u*; the stem vowel is lost in plural forms [S2].
  2s and 3s_f present forms are identical [S2].
- Imperative = present stem minus the person prefix [S1], + *-u* for
  plural [S2]. Exceptions: jee (to come), klee (to eat), ḵḏee (to
  take) [S1] — their imperatives are NOT so derived (see tables.jsonl).
- Future = *bech/bāš* + present [S2][S6]; negative = *mā … -š* [S2];
  progressive = *qāʕed/qāʕda/qāʕdīn* + present [S2]. Not tabulated.
- Present-tense "to be" has NO copula: equational sentences use no verb
  ("il-bēb kbīr", the door is big) [S2]; *kūn* forms are used for past,
  future and conditional only [S3].

## Classes used in tables.jsonl

- **CCVC-sound** (Wiktionary CCVC/V2; [S1][S2]): kteb, 3raf, khdem,
  shreb, sme3, fhem, 3mel, rja3, khrej, dkhel, wsel, l3eb. Past as
  above; 3s_f/3p shift the stem vowel (ktib → kitbit/kitbu [S2]).
  Present stem vowel varies per verb (i/e/a/o/u) and must be learned
  per verb; the vowel in the imperative is the same vowel as inside
  the verb [S2] (e.g. xraj → uxruj [S2]).
- **CVCC-doubled** ([S1] ḥabb table): 7ebb, 7att. Past inserts *-ī-*
  before 1s/2s/1p/2p suffixes (ḥabbīt, ḥabbīna); present nḥebb etc.
  with stem vowel e or o.
- **CVVC-hollow** ([S1] qaal table, weakness pair (o,u)): 9al, ken,
  chouf, jeb, 9oum. Past stem shortens before consonant suffixes
  (qāl → qolt, qolnə); present keeps the long vowel (nqūl).
  3ich is hollow but its weakness pair is not in [S1]'s list, so it
  is pattern-only by analogy.
- **CCVV-final-weak** ([S1] nsee table): mcha, ja, kle, nsa, 9ra,
  3ta, bda, 7ki. Past 1s/2s *-īt*, 3s_f *-t*, 3p *-w*; present stem
  ends in *-i* (nemchi) or *-a* (naqra) per verb.
- **V3-derived / Form III** ([S1] V3; [S5] Form III fāʕal): 3awen.
  Long-vowel stem, regular suffixes; present keeps the stem.
- **V1/V2-derived**: the largest class in the full set (80 verbs) —
  Form I sound verbs and Form II (V2) doubled/causative verbs,
  conjugated by the Appendix V1/V2 tables and the per-verb Wiktionary
  Tunisian entry.
- **special**: 3and (to have) is NOT a verb — it is the preposition
  ʕand + pronoun suffixes (ʕandi, ʕandek, ʕandu…) [S6-adjacent
  learner sources; cf. 17-minute-languages Tunisian verb trainer].
  Past = ken + ʕand phrase. Imperative: none. Also in this class:
  **tsel** (to owe, passive hollow, Wiktionary Group PCVVC — the
  passive of sīl; no class covers a passive hollow verb, so it is
  filed as special rather than forced into CVVC-hollow) and **qna3**
  (to convince/satisfy, Peace Corps-derived paradigm, pattern-only).

Spelling convention: ṣ is written as plain "s" in arabizi (wsel ←
وصل, 7sol ← حصل, rass ← رص). A batch-3 record that wrote it as
capital S (raSS) was respelled to "rass" at merge time.

## Tunisian vs Algerian / Moroccan — differences noted

- 1s present prefix is *n-* in Tunisian and Algerian, but Moroccan
  also uses *n-*; the distinctive Tunisian marker is the 1p present
  *n-…-u* (niktbu) vs Moroccan *n-…-u* — same here. Do NOT use
  these tables for Moroccan: Moroccan 2s_f present keeps a distinct
  *-i* (tiktbi) and Moroccan past 2s_f is *-ti*; Tunisian merges 2s
  m/f in both tenses [S2]. Algerian past 1p is *-na* like Tunisian,
  but Algerian present often drops the *n-* 1s prefix in rapid speech
  and uses *rāni/rāk* progressives; Tunisian uses *qāʕed* [S2].
- *bech* future particle is Tunisian (also Algerian *raḥ*/*ɣādi* in
  the west); Moroccan future is *ɣādi* [S6]. Negation *mā … -š* is
  shared across the Maghreb [S2].
- Lexical traps (same root, different verb): Tunisian *mcha* = to go
  (MSA "to walk"); Tunisian *ja* = to come; *chouf* = to see/look.
  *kle* (to eat) imperative is irregular in Tunisian [S1] — do not
  import the Moroccan *kūl* assumption without a Tunisian source.
- Sfax dialect: past *-īt* is *-ayt* [S1]. Tables give the Tunis
  standard.

## Honest limits

- Stem-vowel choice in CCVC present (e vs o vs u, e.g. khrej/dkhel)
  varies by region and is the least certain part of these tables;
  affected verbs are marked pattern-only.
- Imperatives of ja and kle are set to null: [S1] flags them as
  exceptions but the cited pages do not give the Tunisian forms.
- No passive, causative, or participle forms are tabulated; [S1]/[S5]
  describe them but per-verb attestation was out of scope.
- These tables cover ~30 verbs only; the other ~246 candidate verbs
  are unclassified and unconjugated.
