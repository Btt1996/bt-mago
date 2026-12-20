# Quality report

Headline: usable pilot-scale SFT data, not a gold Tunisian corpus.

The synthetic source shrank from 31,669 to 12,486. Main reasons: 8,819 strict held-out verb-form collisions (common forms such as the held-out negation make this conservative), 657 unverified explicit/sexual, and very heavy duplication across the whole build (1,662 exact pairs, 7,785 exact instructions, 163 near instructions). Raw synthetic data had only 17,637 unique raw instructions.

Deterministic seed-42 sample of 120 surviving synthetic rows: 93/120 contained at least one marker from a small Derja marker list; 16/120 contained detached definite-article orthography; median response about 27 words. Manual reading of the first 25 sampled rows found generally Derja-looking Arabic script but also category mismatches, simplistic medical advice, invented context/specifics, factual claims requiring verification, and label leakage (label-leakage rows were then filtered). The author claims native review, but MAGO did not independently verify it and the generator model is unnamed.

Proverb English was visibly garbled and omitted; Arabic explanations remain unvalidated by MAGO. Curriculum is factual titles, not conversation. Lexicon growth entries are non-native-validated. Arabizi is severely underrepresented: 12,932 Arabic-script, 1,256 mixed, 13 Latin rows by the script detector.

Recommendation: suitable for an experimental QLoRA pilot with tier weighting and native evaluation, not proof of reliable Derja or factual quality. Do not train without Ahmed's explicit training approval.
