#!/usr/bin/env python3
"""Two-tier held-out check for the generalisation test.

Tier 1 (HARD, must pass): the verb's lemma, Arabic form and every
conjugated form must be absent from corpus/collection/conjugation/
tables.jsonl — the TEACHING set. A collision here means the model was
shown this verb's conjugation, and the verb is not held out.

Tier 2 (AUDIT, reported, not blocking): whether the verb's bare Arabic
headword (or Arabizi lemma) appears in corpus/collection/candidates.jsonl.
candidates.jsonl is a bare word list (headword + sources, no conjugations,
no paradigm) — it teaches nothing about conjugation, and every Tunisian
verb sourced from Wiktionary will appear there as a bare headword, so
requiring absence from it would admit zero verbs. The overlap is
therefore recorded, not hidden, and the merged held_out_verbs.jsonl
carries a `candidates_headword_overlap` flag per verb.

Usage: python3 check_held_out.py FILE.jsonl
Exit 0 iff zero Tier-1 collisions.
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TABLES = ROOT / "corpus/collection/conjugation/tables.jsonl"
CANDS = ROOT / "corpus/collection/candidates.jsonl"

def norm(s):
    return (s or "").strip().lower()

def load_tables_forbidden():
    forbidden = set()
    for line in open(TABLES, encoding="utf-8"):
        r = json.loads(line)
        forbidden.add(norm(r["verb"]))
        for f in r.get("forms", {}).values():
            forbidden.add(norm(f))
        for tense in ("past", "present", "imperative"):
            for v in (r.get(tense) or {}).values():
                if v:
                    forbidden.add(norm(v))
    return forbidden

def load_candidates():
    cands = set()
    for line in open(CANDS, encoding="utf-8"):
        r = json.loads(line)
        if r.get("headword"):
            cands.add(norm(r["headword"]))
        for forms in (r.get("forms") or {}).values():
            for f in forms or []:
                cands.add(norm(f))
    return cands

def check(path):
    tables_forbidden = load_tables_forbidden()
    cands = load_candidates()
    total, hard_bad, audit_hits = 0, [], []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        total += 1
        r = json.loads(line)
        verb = r.get("verb") or r.get("lemma")
        hard, audit = [], []
        probes = [r.get("verb"), r.get("lemma")] + list((r.get("forms") or {}).values())
        for tense in ("past", "present", "imperative"):
            for slot, v in (r.get(tense) or {}).items():
                if v:
                    probes.append(f"{tense}.{slot}={v}")
        for p in probes:
            if not p:
                continue
            plain = p.split("=", 1)[-1]
            if norm(plain) in tables_forbidden:
                hard.append(p)
            if norm(plain) in cands:
                audit.append(p)
        if hard:
            hard_bad.append((verb, hard))
        if audit:
            audit_hits.append((verb, audit))
    print(f"checked {total} verbs; Tier-1 (tables) collisions: {len(hard_bad)}; "
          f"Tier-2 (candidates headword) overlap: {len(audit_hits)}")
    for verb, hits in hard_bad:
        print(f"  HARD {verb}: {hits[:6]}")
    for verb, hits in audit_hits:
        print(f"  AUDIT {verb}: bare headword in candidates.jsonl: {hits[:3]}")
    return 1 if hard_bad else 0

if __name__ == "__main__":
    sys.exit(check(sys.argv[1]))
