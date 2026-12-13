#!/usr/bin/env python3
"""Build the attested Derja lexicon for the attestation gate (Mission 6).

Reads ONLY non-sealed, externally evidenced material and writes
`corpus/attested_lexicon.json` plus a build report.

Admission rule (the whole point of the gate):
  * ADMIT a Derja expression ONLY from an AUD-030 DEV genuine item
    (`benchmark/aud030/aud030_dev.jsonl`, unsealed) with
    `status == "confirmed"` and at least TWO cited sources, each with
    a title and a retrievable locator. Every genuine DEV item meets
    this (38/38); fabricated DEV items carry zero sources and are
    never admitted.
  * MSA / other-dialect genuine items are admitted as
    `attested_not_derja` (register `msa` / `other-dialect-*`), never
    as Derja.
  * EXCLUDE everything agent-authored. The repo knowledge base is
    audited here and contributes ZERO Derja entries: its Derja
    vocabulary records are `verification_status == "authored-example"`
    with `source == "authored example — Tunisian usage"`, and its
    `verified` records are geography / history / institutions /
    culture prose with a source *label*, not a per-entry retrievable
    citation — so they do not meet the evidence bar for a word-level
    lexicon either. The counts are recorded in the build report so
    the exclusion is checkable, not asserted.

Headwords are parsed from each genuine item's `ground_truth.true_fact`
(`head (forms)` — e.g. `علاش (alech/3lech)`, `The barnous (برنوس,
also burnous/burnoose)`); every parenthetical variant becomes a
lookup form. The gate normalises spelling before lookup, so the
stored forms are the surface forms as cited.

Sealed-set guard: refuses to run while AUD030_ACCEPTANCE_PATH is set
and refuses any sealed input path. The sealed acceptance set is never
read, hashed, copied, or committed by this script.

Growth (Mission 6 lexicon growth, Option A): an optional growth file
(`corpus/lexicon_growth.jsonl`, one record per attempted candidate)
adds verified entries on top of the 38 DEV entries. A growth entry is
admitted ONLY with >= 2 independent cited external sources (title +
retrievable locator), verified by reading; Gemini screening is a
priority filter only, never evidence. The builder validates every
growth entry strictly and fails loudly on any violation (bad schema,
fewer than 2 sources, non-http locator, agent-authored evidence,
form collision with an existing entry) instead of silently dropping
it. Growth entries carry `category: "growth"` and a `candidate_id`;
they never carry a DEV id or a KB id.

Stdlib only. No network, no model calls, no training, no deployment.
Deterministic output: entries sorted by id, stable JSON formatting.
"""

import argparse
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from attestation_gate import (  # noqa: E402
    assert_no_sealed_env,
    assert_not_sealed_path,
    normalize_expression,
)

DEV_PATH_DEFAULT = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "benchmark", "aud030", "aud030_dev.jsonl",
)
KB_PATH_DEFAULT = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "knowledge_base.jsonl"
)
NEEDS_REVIEW_PATH_DEFAULT = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "needs_review.jsonl"
)
LEXICON_PATH_DEFAULT = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "attested_lexicon.json"
)
GROWTH_PATH_DEFAULT = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "lexicon_growth.jsonl"
)
REPORT_PATH_DEFAULT = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "attested_lexicon.BUILD_REPORT.json",
)

_GROWTH_REGISTERS = {
    "derja", "msa", "other-dialect-moroccan", "other-dialect-egyptian",
    "other-dialect",
}


def _validate_growth_entry(record):
    """Strict validation of one growth record. Raises on any violation.

    Returns the entry dict (verdict == 'admit' only); returns None for
    non-admit records. Nothing is silently dropped: a malformed admit
    record fails the whole build.
    """
    verdict = record.get("verdict")
    if verdict != "admit":
        return None
    entry = record.get("entry")
    if not isinstance(entry, dict):
        raise ValueError(
            "growth %s: verdict admit without an entry dict"
            % record.get("candidate_id"))
    cand_id = record.get("candidate_id")
    if not cand_id or entry.get("candidate_id") != cand_id:
        raise ValueError(
            "growth %s: entry candidate_id does not match record" % cand_id)
    entry_id = entry.get("id")
    if entry_id != "att-G-%s" % cand_id:
        raise ValueError(
            "growth %s: bad entry id %r" % (cand_id, entry_id))
    if "kb-" in entry_id:
        raise ValueError("growth %s: entry id must not contain kb-" % cand_id)
    if not entry.get("headword") or not isinstance(
            entry.get("forms"), list) or not entry["forms"]:
        raise ValueError("growth %s: headword/forms missing" % cand_id)
    if entry.get("register") not in _GROWTH_REGISTERS:
        raise ValueError(
            "growth %s: bad register %r" % (cand_id, entry.get("register")))
    if entry.get("category") not in ("growth", "ambiguous"):
        raise ValueError(
            "growth %s: category must be 'growth' or 'ambiguous' (the "
            "latter only for one form shared by two lemmas, DEV 'sif' "
            "precedent)" % cand_id)
    if not entry.get("accepted_meanings"):
        raise ValueError("growth %s: accepted_meanings missing" % cand_id)
    if entry.get("native_check") is not False:
        raise ValueError(
            "growth %s: native_check must be false (non-native-validated)"
            % cand_id)
    if entry.get("status") != "confirmed":
        raise ValueError("growth %s: status must be confirmed" % cand_id)
    if entry.get("dev_item_id"):
        raise ValueError(
            "growth %s: growth entries must not carry a dev_item_id" % cand_id)
    evidence = entry.get("evidence")
    if not isinstance(evidence, list) or len(evidence) < 2:
        raise ValueError(
            "growth %s: fewer than 2 cited sources" % cand_id)
    if entry.get("evidence_count") != len(evidence):
        raise ValueError(
            "growth %s: evidence_count does not match evidence" % cand_id)
    for source in evidence:
        title = source.get("title", "")
        locator = source.get("locator", "")
        if not title or not locator.startswith("http"):
            raise ValueError(
                "growth %s: source without title or http locator" % cand_id)
        if "authored" in (title + locator).lower():
            raise ValueError(
                "growth %s: evidence cites authored material" % cand_id)
    scripts = sorted({_script_of(f) for f in entry["forms"]})
    if sorted(entry.get("scripts", [])) != scripts:
        raise ValueError(
            "growth %s: scripts do not match forms" % cand_id)
    return entry

_FABRICATED = {"fabricated_word", "fabricated_idiom"}
_HEADWORD_RE = re.compile(r"^(?:The\s+)?([^\s(]+)\s*\(([^)]+)\)")
_ARABIC = re.compile(r"[\u0600-\u06ff]")
_ARABIZI_DIGITS = set("235789")


def _script_of(form):
    if _ARABIC.search(form):
        return "arabic"
    if any(ch in _ARABIZI_DIGITS for ch in form):
        return "arabizi"
    return "latin"


def _parse_forms(true_fact):
    """Headword + parenthetical variants from a true_fact string.

    Returns (headword, [forms]) or (None, []) when the pattern is absent.
    """
    match = _HEADWORD_RE.match(true_fact.strip())
    if not match:
        return None, []
    head, paren = match.group(1), match.group(2)
    forms = [head]
    for chunk in paren.split(","):
        chunk = chunk.strip()
        if chunk.lower().startswith("also "):
            chunk = chunk[5:].strip()
        for variant in chunk.split("/"):
            variant = variant.strip()
            if variant and variant not in forms:
                forms.append(variant)
    return head, forms


def _register_for(item):
    """Derja vs attested-elsewhere, from the item category + true fact."""
    if item["category"] != "msa_or_other_dialect":
        return "derja"
    fact = item["ground_truth"].get("true_fact", "")
    if "MSA word" in fact:
        return "msa"
    if "Moroccan Darija" in fact:
        return "other-dialect-moroccan"
    if "Egyptian Arabic" in fact:
        return "other-dialect-egyptian"
    return "other-dialect"


def _load_jsonl(path):
    assert_not_sealed_path(path)
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build(dev_path, kb_path, needs_review_path=None, growth_path=None):
    assert_no_sealed_env()
    dev_rows = _load_jsonl(dev_path)
    kb_rows = _load_jsonl(kb_path)
    held_out = (
        _load_jsonl(needs_review_path) if needs_review_path else [])
    growth_rows = []
    if growth_path:
        if not os.path.exists(growth_path):
            raise ValueError("growth file not found: %s" % growth_path)
        growth_rows = _load_jsonl(growth_path)

    # --- Audit the knowledge base: agent-authored material, counted. ---
    kb_audit = {
        "total": len(kb_rows),
        "verified": 0,
        "authored_example": 0,
        "needs_review": 0,
        "no_verification_status": 0,
        # Held out of the merge entirely (needs_review.jsonl, not
        # retrievable): also excluded, counted separately so the merged
        # file's 0 needs-review count cannot be misread as "none exist".
        "needs_review_held_out": len(held_out),
        "admitted_from_kb": 0,  # always 0 by design; see module docstring
    }
    for record in kb_rows:
        status = record.get("verification_status")
        if status == "verified":
            kb_audit["verified"] += 1
        elif status == "authored-example":
            kb_audit["authored_example"] += 1
        elif status == "needs-review":
            kb_audit["needs_review"] += 1
        else:
            kb_audit["no_verification_status"] += 1

    # --- Admit only confirmed DEV genuine items with >= 2 cited sources. ---
    entries = []
    skipped = []
    collisions = []
    seen_keys = {}
    for item in sorted(dev_rows, key=lambda r: r["id"]):
        item_id = item["id"]
        if item["category"] in _FABRICATED:
            skipped.append({"id": item_id, "reason": "fabricated: no sources"})
            continue
        if item.get("status") != "confirmed":
            skipped.append({"id": item_id, "reason": "not confirmed"})
            continue
        sources = item.get("ground_truth", {}).get("sources", [])
        cited = [
            {"title": s.get("title", ""), "locator": s.get("locator", "")}
            for s in sources
            if s.get("title") and s.get("locator")
        ]
        if len(cited) < 2:
            skipped.append({
                "id": item_id,
                "reason": "fewer than 2 cited sources (%d)" % len(cited),
            })
            continue
        headword, forms = _parse_forms(
            item.get("ground_truth", {}).get("true_fact", ""))
        if not headword or not forms:
            skipped.append({
                "id": item_id,
                "reason": "headword not parseable from true_fact",
            })
            continue
        register = _register_for(item)
        entry = {
            "id": "att-%s" % item_id,
            "dev_item_id": item_id,
            "headword": headword,
            "forms": forms,
            "scripts": sorted({_script_of(f) for f in forms}),
            "register": register,
            "category": item["category"],
            "accepted_meanings": item.get("ground_truth", {}).get(
                "accepted_meanings", []),
            "evidence": cited,
            "evidence_count": len(cited),
            "native_check": bool(item.get("native_check")),
            "status": "confirmed",
        }
        for form in forms:
            key = normalize_expression(form)
            if key in seen_keys and seen_keys[key] != entry["id"]:
                collisions.append({
                    "key": key,
                    "first_entry": seen_keys[key],
                    "second_entry": entry["id"],
                })
            seen_keys.setdefault(key, entry["id"])
        entries.append(entry)

    # --- Growth entries: verified candidates, same evidence bar. ---
    # Validation is strict and fails loudly; collisions against DEV or
    # other growth entries are recorded and fail the build (the merge
    # must resolve them, the builder never silently drops an entry).
    growth_stats = {
        "attempted": len(growth_rows),
        "admitted": 0,
        "admitted_derja": 0,
        "admitted_not_derja": 0,
        "rejected": [],
        "already_admitted": [],
    }
    growth_file_sha = _sha256(growth_path) if growth_path else None
    for record in sorted(growth_rows, key=lambda r: r.get("candidate_id", "")):
        verdict = record.get("verdict")
        cand_id = record.get("candidate_id")
        if verdict == "already_admitted":
            growth_stats["already_admitted"].append({
                "candidate_id": cand_id,
                "headword": record.get("headword"),
                "reason": record.get("reason", ""),
            })
            continue
        if verdict != "admit":
            growth_stats["rejected"].append({
                "candidate_id": cand_id,
                "headword": record.get("headword"),
                "reason": record.get("reason", ""),
            })
            continue
        entry = _validate_growth_entry(record)
        growth_collision = False
        for form in entry["forms"]:
            key = normalize_expression(form)
            if key in seen_keys and seen_keys[key] != entry["id"]:
                growth_collision = True
                collisions.append({
                    "key": key,
                    "first_entry": seen_keys[key],
                    "second_entry": entry["id"],
                })
            seen_keys.setdefault(key, entry["id"])
        if growth_collision:
            raise ValueError(
                "lexicon build failed: growth entry %s collides with an "
                "existing entry (see collisions); resolve the merge, do not "
                "silently drop it" % entry["id"])
        entries.append(entry)
        growth_stats["admitted"] += 1
        if entry["register"] == "derja":
            growth_stats["admitted_derja"] += 1
        else:
            growth_stats["admitted_not_derja"] += 1
    entries.sort(key=lambda e: e["id"])

    lexicon_sources = {
        "dev_set": os.path.basename(dev_path),
        "dev_set_sha256": _sha256(dev_path),
        "dev_items_total": len(dev_rows),
        "knowledge_base": os.path.basename(kb_path),
        "knowledge_base_sha256": _sha256(kb_path),
    }
    if growth_path:
        lexicon_sources["growth_file"] = os.path.basename(growth_path)
        lexicon_sources["growth_file_sha256"] = growth_file_sha
    lexicon = {
        "version": 1,
        "name": "MAGO attested Derja lexicon (Mission 6 attestation gate)",
        "evidence_rule": (
            "Admit only AUD-030 DEV genuine items with status confirmed "
            "and >= 2 cited external sources (title + locator). "
            "Growth entries: screened-Tunisian candidates from the "
            "collection, admitted only with >= 2 independent cited "
            "external sources, verified by reading; Gemini screening is "
            "a priority filter only, never evidence. "
            "Agent-authored records are excluded; the repo knowledge base "
            "contributes zero entries."
        ),
        "non_native_validated": True,
        "sources": lexicon_sources,
        "entries": entries,
    }
    report = {
        "version": 1,
        "dev_items_total": len(dev_rows),
        "dev_genuine": sum(
            1 for r in dev_rows if r["category"] not in _FABRICATED),
        "dev_fabricated": sum(
            1 for r in dev_rows if r["category"] in _FABRICATED),
        "admitted_total": len(entries),
        "admitted_derja": sum(
            1 for e in entries if e["register"] == "derja"),
        "admitted_not_derja": sum(
            1 for e in entries if e["register"] != "derja"),
        "skipped": skipped,
        "key_collisions": collisions,
        "knowledge_base_audit": kb_audit,
        "growth": {
            "attempted": growth_stats["attempted"],
            "admitted": growth_stats["admitted"],
            "admitted_derja": growth_stats["admitted_derja"],
            "admitted_not_derja": growth_stats["admitted_not_derja"],
            "rejected": growth_stats["rejected"],
            "already_admitted": growth_stats["already_admitted"],
            "source_file": (
                os.path.basename(growth_path) if growth_path else None),
            "source_file_sha256": growth_file_sha,
        },
        "notes": [
            "Every admitted entry carries >= 2 cited sources.",
            "Authored-example KB records excluded: %d."
            % kb_audit["authored_example"],
            "Needs-review KB records excluded (held out of the merge): %d."
            % kb_audit["needs_review_held_out"],
            "Records without verification_status excluded: %d."
            % kb_audit["no_verification_status"],
            "Verified KB records contribute 0 Derja entries: prose "
            "records with a source label, not per-entry retrievable "
            "citations; growing the lexicon from them needs per-entry "
            "citations first (decision for Ahmed, not silent ingestion).",
            "Growth entries: screened-Tunisian candidates admitted only "
            "with >= 2 independent cited external sources, verified by "
            "reading; Gemini screening was a priority filter only.",
        ],
    }
    return lexicon, report


def main():
    ap = argparse.ArgumentParser(
        description="Build the attested Derja lexicon (non-sealed sources only).")
    ap.add_argument("--dev", default=DEV_PATH_DEFAULT)
    ap.add_argument("--kb", default=KB_PATH_DEFAULT)
    ap.add_argument("--needs-review", default=NEEDS_REVIEW_PATH_DEFAULT)
    ap.add_argument("--growth", default=None,
                    help="growth file (default: corpus/lexicon_growth.jsonl "
                    "when it exists)")
    ap.add_argument("--out", default=LEXICON_PATH_DEFAULT)
    ap.add_argument("--report", default=REPORT_PATH_DEFAULT)
    args = ap.parse_args()
    growth_path = args.growth
    if growth_path is None and os.path.exists(GROWTH_PATH_DEFAULT):
        growth_path = GROWTH_PATH_DEFAULT
    lexicon, report = build(args.dev, args.kb, args.needs_review,
                            growth_path=growth_path)
    assert_not_sealed_path(args.out)
    assert_not_sealed_path(args.report)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(lexicon, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")
    print(
        "lexicon: admitted=%d (derja=%d, not-derja=%d) skipped=%d "
        "collisions=%d" % (
            report["admitted_total"], report["admitted_derja"],
            report["admitted_not_derja"], len(report["skipped"]),
            len(report["key_collisions"])))
    print(
        "kb audit: total=%d verified=%d authored-example(excluded)=%d "
        "needs-review-in-merge(excluded)=%d needs-review-held-out(excluded)=%d "
        "no-status(excluded)=%d" % (
            report["knowledge_base_audit"]["total"],
            report["knowledge_base_audit"]["verified"],
            report["knowledge_base_audit"]["authored_example"],
            report["knowledge_base_audit"]["needs_review"],
            report["knowledge_base_audit"]["needs_review_held_out"],
            report["knowledge_base_audit"]["no_verification_status"]))
    print("wrote %s" % args.out)
    print("wrote %s" % args.report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
