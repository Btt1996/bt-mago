#!/usr/bin/env python3
"""Merge the three held-out batch files into held_out_verbs.jsonl.

Dedup decisions (all verified against the batch records, 2026-12-09):
- `ra` (B and C): identical forms; keep C's record (better trap note).
- `wfe` (B) vs `wfa` (C): same verb, identical forms; keep B's record
  (lemma `wfe` follows the 3s_m-past lemma convention) and append C's
  trap note to its notes.
- `shel` (B) vs `chal` (C): same verb (شال, to remove), forms differ only
  in sh/ch transcription of ش; keep B's `shel` (sh is the majority
  convention in tables.jsonl) and append C's trap note to its notes.
- `battel` vs `btol` (both بطل): DIFFERENT verbs (Form II "to cancel"
  vs CCVC "for a deal to be called off"), different forms — both kept.

Adds two fields per record:
- `evidence`: "wiktionary-table" (forms verbatim from the per-verb
  Wiktionary table) or "pattern-derived" (the 6 Peace Corps verbs whose
  forms were derived by applying the Appendix CCVV pattern to a
  dictionary-attested lemma/stem — see batch B report).
- `candidates_headword_overlap`: whether the bare Arabic headword or
  Arabizi lemma appears in corpus/collection/candidates.jsonl (bare word
  list, no conjugations — audit flag, not a held-out failure).

Deterministic and idempotent: re-running produces byte-identical output.
Usage: python3 merge_batches.py
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
PATTERN_DERIVED = {"sqa", "rma", "bka", "bna", "d3a", "qla"}

def norm(s):
    return (s or "").strip().lower()

def load_candidates():
    cands = set()
    for line in open(ROOT / "corpus/collection/candidates.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r.get("headword"):
            cands.add(norm(r["headword"]))
        for forms in (r.get("forms") or {}).values():
            for f in forms or []:
                cands.add(norm(f))
    return cands

def main():
    cands = load_candidates()
    groups = {}
    for name in ("held_out_batch_a.jsonl", "held_out_batch_b.jsonl", "held_out_batch_c.jsonl"):
        for line in open(HERE / name, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            key = (norm(r["verb"]), norm(r["forms"]["arabic"]))
            groups.setdefault(key, []).append((name, r))
    by_key = {}
    dropped = []
    for key, items in groups.items():
        if len(items) == 1:
            by_key[key] = items[0]
            continue
        # `ra` (B and C): identical forms; keep C's record (better trap note).
        if key == ("ra", "را"):
            keep = [i for i in items if i[0] == "held_out_batch_c.jsonl"][0]
            for name, r in items:
                if r is not keep[1]:
                    dropped.append((name, r["verb"], "identical duplicate; kept batch C record (better trap note)"))
            by_key[key] = keep
        else:
            by_key[key] = items[0]
            for name, r in items[1:]:
                dropped.append((name, r["verb"], "duplicate of earlier batch record"))
    # Cross-batch dedup by Arabic form + identical forms (same verb, variant lemma):
    # wfa (C) == wfe (B): keep B's wfe, merge C's trap note.
    # chal (C) == shel (B): keep B's shel, merge C's trap note.
    def merge_note(keep_key, drop_key, drop_name):
        keep = by_key[keep_key][1]
        drop = by_key[drop_key][1]
        keep["notes"] = keep["notes"].rstrip() + " [Also noted: " + drop["notes"].strip() + "]"
        del by_key[drop_key]
        dropped.append((drop_name, drop["verb"], f"same verb as {keep['verb']}; kept {keep_key[0]} spelling, trap note merged"))
    merge_note(("wfe", "وفى"), ("wfa", "وفى"), "held_out_batch_c.jsonl")
    merge_note(("shel", "شال"), ("chal", "شال"), "held_out_batch_c.jsonl")
    records = sorted(by_key.values(), key=lambda t: t[1]["verb"])
    out = []
    for name, r in records:
        r["evidence"] = "pattern-derived" if r["verb"] in PATTERN_DERIVED else "wiktionary-table"
        probes = [r["verb"], r["forms"]["arabic"], r["forms"]["arabizi"]]
        r["candidates_headword_overlap"] = any(norm(p) in cands for p in probes if p)
        out.append(r)
    with open(HERE / "held_out_verbs.jsonl", "w", encoding="utf-8") as fh:
        for r in out:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    from collections import Counter
    print(f"merged {len(out)} verbs from 3 batches; dropped {len(dropped)} duplicates:")
    for name, verb, why in dropped:
        print(f"  dropped {verb} ({name}): {why}")
    print("per class:", dict(Counter(r["class"] for r in out)))
    print("irregular:", sum(1 for r in out if r["irregular"]))
    print("evidence:", dict(Counter(r["evidence"] for r in out)))
    print("candidates_headword_overlap:", sum(1 for r in out if r["candidates_headword_overlap"]))

if __name__ == "__main__":
    main()
