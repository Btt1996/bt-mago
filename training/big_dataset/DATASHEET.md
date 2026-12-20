# MAGO big clean dataset v1

14,201 Qwen chat rows: 12,345 train, 1,856 validation, 1,416,901 user+assistant tokens with Qwen/Qwen3-4B-Instruct-2507 tokenizer. Exact counts, rejections and hashes: MANIFEST.json. Sources/licences: SOURCES.md.

Rows contain messages, source, licence, attribution, original ID, content hash, language, script, tier, task and quality flags. Tiers are not interchangeable: 12,486 synthetic conversations dominate; verified lexicon 260, verified conjugation 129, provisional 149, cultural proverbs 902, curriculum knowledge 275.

Cleaning: pinned revisions, Unicode/whitespace normalization, length/garbled/boilerplate/category-leakage checks, PII-pattern exclusion (citation URLs ignored), unverified explicit/sexual exclusion, public DEV word-8-gram screen, strict held-out verb lemma/form token screen, exact pair and instruction dedup, MinHash-candidate near-instruction dedup at Jaccard >=0.90, dedup before split. Upstream synthetic test rows that survive remain validation; other sources use deterministic 5% hash validation.

Important contamination note: pilot paradigm text contained two forms of a held-out verb as examples; those example forms were removed before screening. Sealed acceptance material was never read, so sealed decontamination remains impossible here and must be handled only through the authorised separate process if required.

No training was run. Data and raw downloads are local/gitignored; pipeline, manifest and reports are committed.
