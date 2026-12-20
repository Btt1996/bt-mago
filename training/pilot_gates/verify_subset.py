#!/usr/bin/env python3
"""Verify the frozen pilot subset: hashes, schema, licences, PII, duplicates,
split disjointness, repeat counts, exclusion rules, DEV 8-gram and held-out
form screens (counts only), protocol/native-prompt hashes. No training, no
network, no sealed material."""
import hashlib, json, re, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_subset import REPEAT, contamination_refs, exclusion, sha_file, tokens

PII = [re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
       re.compile(r"(?<!\d)(?:\+?216[\s.-]?)?[234579]\d{7}(?!\d)"),
       re.compile(r"(?<!\d)\+?\d[\d\s.-]{9,}\d(?!\d)"),
       re.compile(r"\b(?:CIN|passport|passeport)\s*[:#]?\s*\d{5,}\b", re.I)]
KEYS = {"attribution", "content_sha256", "id", "language", "licence", "messages",
        "original_id", "quality_flags", "repeat_count", "script", "source",
        "task", "tier"}

def main():
    m = json.loads((HERE / "MANIFEST.json").read_text())
    assert sha_file(HERE / "EVALUATION_PROTOCOL.md") == m["evaluation_protocol_sha256"]
    assert sha_file(HERE / "native_prompt_ids.json") == m["native_prompts"]["sha256"]
    for name, digest in m["scripts_sha256"].items():
        assert sha_file(HERE / name) == digest, f"script changed since freeze: {name}"
    dev8, held_forms, contam = contamination_refs()
    for k in ("dev_rows", "dev_sha256", "held_out_verbs", "held_out_file_sha256"):
        assert contam[k] == m["contamination"][k], k

    sets = {}
    for split in ("train", "validation"):
        p = HERE / m["files"][split]["path"]
        assert sha_file(p) == m["files"][split]["sha256"], split
        sets[split] = [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
        rows = sets[split]
        assert len(rows) == m["counts"][split]["rows"]
        assert sum(r["repeat_count"] for r in rows) == m["counts"][split]["effective_rows"]
        assert dict(sorted(Counter(r["tier"] for r in rows).items())) == \
            m["counts"][split]["by_tier"]
        assert [r["id"] for r in rows] == sorted(r["id"] for r in rows)

    all_rows = sets["train"] + sets["validation"]
    assert len({r["id"] for r in all_rows}) == len(all_rows)
    assert len({r["content_sha256"] for r in all_rows}) == len(all_rows)
    assert not ({r["content_sha256"] for r in sets["train"]} &
                {r["content_sha256"] for r in sets["validation"]})
    for split, rows in sets.items():
        for r in rows:
            assert set(r) == KEYS, r["id"]
            assert [x["role"] for x in r["messages"]] == ["user", "assistant"]
            assert all(x["content"].strip() for x in r["messages"])
            assert r["licence"] and r["attribution"] and r["source"] and r["tier"]
            assert r["repeat_count"] == (REPEAT[r["tier"]] if split == "train" else 1)
            assert exclusion(r) is None, f"excluded row kept: {r['id']}"
            text = r["messages"][0]["content"] + "\n" + r["messages"][1]["content"]
            norm = " ".join(tokens(text))
            assert hashlib.sha256(norm.encode()).hexdigest() == r["content_sha256"]
            assert not any(p.search(re.sub(r"https?://\S+", "", text)) for p in PII), r["id"]
            t = tokens(text)
            assert not ({tuple(t[i:i+8]) for i in range(len(t) - 7)} & dev8), r["id"]
            assert not (set(t) & held_forms), r["id"]

    prompts = json.loads((HERE / "native_prompt_ids.json").read_text())
    val_ids = {r["id"] for r in sets["validation"]}
    assert prompts["count"] == len(prompts["prompts"]) == m["native_prompts"]["count"]
    assert all(p["id"] in val_ids for p in prompts["prompts"])
    print(f"PASS train={len(sets['train'])} "
          f"effective={sum(r['repeat_count'] for r in sets['train'])} "
          f"validation={len(sets['validation'])} native_prompts={prompts['count']} "
          "hash/schema/licence/PII/dedup/split/repeat/exclusions/DEV-8gram/"
          "held-out-disjoint/protocol")

if __name__ == "__main__":
    main()
