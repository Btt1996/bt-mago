#!/usr/bin/env python3
"""Build the native-speaker checklist for the 239 lexicon-growth entries.

Deterministic and local: reads only corpus/attested_lexicon.json.  Model
review is not native validation; every verdict box starts empty.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    with open(os.path.join(HERE, "attested_lexicon.json"), encoding="utf-8") as f:
        lexicon = json.load(f)
    entries = [e for e in lexicon["entries"] if bool(e.get("candidate_id"))]
    entries.sort(key=lambda e: e["id"])
    lines = [
        "# Native-speaker review — MAGO lexicon growth entries",
        "",
        f"{len(entries)} cited entries, currently **non-native-validated**.",
        "For each entry, a native Tunisian Derja speaker should mark exactly",
        "one verdict and note any correction to spelling, register, region,",
        "or meaning. Do not treat model/API review as native validation.",
        "",
        "Reviewer: ____________________  Region/variety: ____________________",
        "Date: ____________________",
        "",
    ]
    for i, e in enumerate(entries, 1):
        lines += [
            f"## {i}. {e['headword']} (`{e['id']}`)",
            "",
            f"- Forms: {', '.join(e.get('forms', []))}",
            f"- Register: {e.get('register')}",
            f"- English glosses: {'; '.join(e.get('accepted_meanings', []))}",
            "- Sources:",
        ]
        lines += [f"  - {s['title']}: {s['locator']}" for s in e.get("evidence", [])]
        lines += [
            "- Verdict: [ ] correct  [ ] correct with correction  [ ] incorrect  [ ] unsure",
            "- Correction / region / notes: ________________________________________",
            "",
        ]
    out = os.path.join(HERE, "NATIVE_REVIEW_GROWTH.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"wrote {out}: {len(entries)} entries")


if __name__ == "__main__":
    main()
