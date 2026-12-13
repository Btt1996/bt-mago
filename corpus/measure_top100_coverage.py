#!/usr/bin/env python3
"""Measure the attested lexicon's coverage of sa9si's 100 most common
Tunisian Derja words (same method as the 2026-12-09 decision memo).

The 100 words are the priority-1 candidates (frequency_rank 1..100):
98 records cover all 100 words -- two records each hold two ranked
words merged by shared skeleton (weld/weldi, ranks 45/96; 5ir/e5er,
ranks 36/48; see corpus/collection/COLLECT_NOTES.md). A word counts
as covered only on an EXACT gate match (decision admitted, match
exact); skeleton matches are reported separately, never counted.

Usage:
    python3 corpus/measure_top100_coverage.py [--lexicon PATH]
    (default: the committed corpus/attested_lexicon.json)

Stdlib only. Reads the gate + candidates; never touches sealed data.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from attestation_gate import AttestationGate  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CANDIDATES = os.path.join(HERE, "collection", "candidates.jsonl")
LEXICON = os.path.join(HERE, "attested_lexicon.json")

# Merged-away ranked words (COLLECT_NOTES.md): each lives in the
# record of the word it shares a skeleton with.
MERGED_WORDS = {"weld", "e5er"}


def top100_words():
    words = []
    with open(CANDIDATES, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("priority") != 1:
                continue
            words.append(record["headword"])
    words.extend(sorted(MERGED_WORDS))
    assert len(words) == 100, "expected 100 top words, got %d" % len(words)
    assert len(set(words)) == 100, "top-100 list has duplicates"
    return words


def main():
    ap = argparse.ArgumentParser(
        description="Top-100 Derja coverage of the attested lexicon.")
    ap.add_argument("--lexicon", default=LEXICON)
    args = ap.parse_args()
    gate = AttestationGate(lexicon_path=args.lexicon)
    words = top100_words()
    exact, skeleton, missing = [], [], []
    for word in words:
        result = gate.lookup(word)
        if result["decision"] == "admitted" and result["match"] == "exact":
            exact.append(word)
        elif result["decision"] == "admitted":
            skeleton.append(word)
        else:
            missing.append(word)
    print("top-100 coverage: %d/100 exact, %d skeleton-only, %d missing"
          % (len(exact), len(skeleton), len(missing)))
    print("admitted (exact): %s" % ", ".join(exact))
    if skeleton:
        print("admitted (skeleton only): %s" % ", ".join(skeleton))
    print("missing: %s" % ", ".join(missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
