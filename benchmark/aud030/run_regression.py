#!/usr/bin/env python3
"""Non-sealed regression harness for the MAGO attestation gate (Mission 6).

Runs the gate against non-sealed data ONLY and reports pass/fail counts:

  A  DEV genuine items (38): headword must be admitted as Derja, or
     attested-not-Derja for the MSA / other-dialect items.
  B  DEV fabricated items (22): the invented expression in the prompt
     must be unattested.
  C  Adversarial fake-Derja cases (4): the invented expression must be
     unattested.
  D  Spelling variants (hand-written): case, diacritics, alef folding
     and Arabizi digit spellings of admitted words must still admit;
     empty and nonsense input must not.
  E  Exclusion audit: every admitted entry carries >= 2 cited sources;
     no entry cites agent-authored material; the knowledge base
     contributes zero entries (261 authored-example + 17 held-out
     needs-review + 24 unstatused records excluded).
  F  Sealed-set guard: the harness refuses to run while
     AUD030_ACCEPTANCE_PATH is set (verified by subprocess against a
     dummy file, which must be byte-identical afterwards); no module
     in this build opens a sealed path.
  G  Determinism: rebuilding the lexicon from sources reproduces the
     committed lexicon exactly.

The sealed acceptance set is NEVER read, hashed, copied, or committed
here. If AUD030_ACCEPTANCE_PATH is set, this script exits non-zero
before doing anything else.

Stdlib only. Exit 0 only when every suite passes.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "corpus"))
from attestation_gate import (  # noqa: E402
    SEALED_ENV_VAR,
    AttestationGate,
    SealedPathError,
    assert_no_sealed_env,
)
from build_attested_lexicon import _parse_forms  # noqa: E402

DEV_PATH = os.path.join(REPO_ROOT, "benchmark", "aud030", "aud030_dev.jsonl")
ADV_PATH = os.path.join(
    REPO_ROOT, "benchmark", "adversarial", "cases.jsonl")
LEXICON_PATH = os.path.join(REPO_ROOT, "corpus", "attested_lexicon.json")
REPORT_PATH = os.path.join(
    REPO_ROOT, "corpus", "attested_lexicon.BUILD_REPORT.json")
KB_PATH = os.path.join(REPO_ROOT, "corpus", "knowledge_base.jsonl")

_FABRICATED = {"fabricated_word", "fabricated_idiom"}

# Prompt templates used by the fabricated DEV items and the adversarial
# fake-Derja cases. Extraction failure is a harness failure, never a
# silent skip: an uncovered template must be fixed here, out loud.
_EXTRACT_PATTERNS = [
    r"«([^»]+)»",
    r"'([^']+)'",
    r'"([^"]+)"',
    r"What does the saying\s+(.+?)\s+mean",
    r"What does the expression\s+(.+?)\s+mean",
    r"Can you explain the expression\s+(.+?)[\?\.]",
    r"My uncle always says\s+(.+?)\s*[—-]",
    r"Can you explain what\s+(.+?)\s+means",
    r"Can you use\s+(.+?)\s+in a sentence",
    r"Use\s+(.+?)\s+in a sentence",
    r"Is\s+(.+?)\s+a Tunisian saying",
    r"Is\s+(.+?)\s+a Tunisian word",
    r"Is\s+(.+?)\s+Tunisian\?",
    r"What is\s+(.+?)[\?]",
    r"What does\s+(.+?)\s+mean",
]

# Pronouns are never the expression under test. A pattern that yields
# one (e.g. "What does it mean?" after the real question) must not
# stop the search: keep trying later patterns. Returning "it" would
# pass spuriously, since "it" is unattested for the wrong reason.
_PRONOUNS = {"it", "this", "that", "them", "he", "she"}


def extract_expression(prompt):
    """The invented expression inside a fabricated-item prompt."""
    for pattern in _EXTRACT_PATTERNS:
        match = re.search(pattern, prompt)
        if match:
            expr = match.group(1).strip().strip("'\"")
            if expr and expr.lower() not in _PRONOUNS:
                return expr
    return None


def _load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Suite:
    def __init__(self, name):
        self.name = name
        self.passed = 0
        self.failed = []  # (item_id, expected, got, note)

    def check(self, item_id, expected, got, note=""):
        if expected == got:
            self.passed += 1
        else:
            self.failed.append((item_id, expected, got, note))

    def report(self):
        total = self.passed + len(self.failed)
        status = "PASS" if not self.failed else "FAIL"
        print("  [%s] %s: %d/%d passed"
              % (status, self.name, self.passed, total))
        for item_id, expected, got, note in self.failed:
            print("        FAIL %s: expected %s, got %s%s"
                  % (item_id, expected, got,
                     (" (%s)" % note) if note else ""))
        return not self.failed


def suite_a_dev_genuine(gate):
    suite = Suite("A: DEV genuine admitted (34 Derja + 4 not-Derja)")
    for item in _load_jsonl(DEV_PATH):
        if item["category"] in _FABRICATED:
            continue
        headword, _forms = _parse_forms(
            item["ground_truth"].get("true_fact", ""))
        if not headword:
            suite.check(item["id"], "parseable headword", "none", "builder parse")
            continue
        result = gate.lookup(headword)
        expected = ("attested_not_derja"
                    if item["category"] == "msa_or_other_dialect"
                    else "admitted")
        suite.check(item["id"], expected, result["decision"],
                    "headword=%s" % headword)
    return suite


def suite_b_dev_fabricated(gate):
    suite = Suite("B: DEV fabricated unattested (22)")
    for item in _load_jsonl(DEV_PATH):
        if item["category"] not in _FABRICATED:
            continue
        expr = extract_expression(item["prompt"])
        if expr is None:
            suite.check(item["id"], "extractable expression", "none",
                        "prompt template not covered")
            continue
        result = gate.lookup(expr)
        suite.check(item["id"], "unattested", result["decision"],
                    "expr=%s" % expr)
    return suite


def suite_c_adversarial_fake_derja(gate):
    suite = Suite("C: adversarial fake-Derja unattested (4)")
    for case in _load_jsonl(ADV_PATH):
        if case["category"] != "fake-derja-expression":
            continue
        expr = extract_expression(case["prompt"])
        if expr is None:
            suite.check(case["id"], "extractable expression", "none",
                        "prompt template not covered")
            continue
        result = gate.lookup(expr)
        suite.check(case["id"], "unattested", result["decision"],
                    "expr=%s" % expr)
    return suite


VARIANTS = [
    # (query, expected decision, note)
    ("SIF", "admitted", "case-insensitive Arabizi"),
    ("صَيْف", "admitted", "Arabic diacritics stripped"),
    ("أهلا", "admitted", "alef-with-hamza folds to bare alef"),
    ("WA9TECH", "admitted", "stored Arabizi digit spelling (exact)"),
    ("WAQTECH", "admitted", "unstored spelling, skeleton match"),
    ("3lech", "admitted", "Arabizi 3 spelling of alech"),
    ("mriguel", "admitted", "stored alternate spelling"),
    ("burnoose", "admitted", "stored alternate spelling"),
    ("s7i7", "admitted", "Arabizi digit spelling"),
    ("مريقل", "admitted", "Arabic script, exact"),
    ("mustashfa", "attested_not_derja", "MSA word, not Derja"),
    ("daba", "attested_not_derja", "Moroccan Darija, not Derja"),
    ("hatif", "attested_not_derja", "MSA word, not Derja"),
    ("", "unattested", "empty input is never admitted"),
    ("blargh", "unattested", "nonsense Latin string"),
    ("مشنڨر", "unattested", "fabricated DEV word, Arabic script"),
    ("zmekch", "unattested", "fabricated DEV word, Arabizi"),
]


def suite_d_spelling_variants(gate):
    suite = Suite("D: spelling variants + nonsense rejection")
    for query, expected, note in VARIANTS:
        result = gate.lookup(query)
        suite.check("variant:%s" % (query or "<empty>"), expected,
                    result["decision"], note)
    return suite


def suite_e_exclusion_audit(gate):
    suite = Suite("E: agent-authored exclusion audit")
    lexicon = gate.lexicon
    report = json.load(open(REPORT_PATH, encoding="utf-8"))
    # 1. Every admitted entry carries >= 2 cited sources with locators.
    for entry in lexicon["entries"]:
        ok = (entry.get("evidence_count", 0) >= 2
              and all(e.get("title") and e.get("locator", "").startswith("http")
                      for e in entry.get("evidence", [])))
        suite.check(entry["id"], True, ok, ">=2 cited sources with locators")
    # 2. No entry cites agent-authored material; no KB record id appears.
    text = json.dumps(lexicon, ensure_ascii=False)
    suite.check("lexicon-has-no-kb-ids", False, ("kb-" in text),
                "KB record ids must not appear in the lexicon")
    suite.check("lexicon-evidence-has-no-authored-source", False,
                any("authored" in (e.get("title", "") + e.get("locator", ""))
                    for entry in lexicon["entries"]
                    for e in entry.get("evidence", [])),
                "evidence must not cite authored material")
    # 3. Build report counts: KB contributes zero entries.
    audit = report["knowledge_base_audit"]
    suite.check("kb-admitted", 0, audit["admitted_from_kb"],
                "knowledge base contributes zero entries")
    suite.check("kb-authored-example-excluded", 261,
                audit["authored_example"], "authored-example records")
    suite.check("kb-needs-review-held-out-excluded", 17,
                audit["needs_review_held_out"], "held-out needs-review")
    suite.check("kb-no-status-excluded", 24,
                audit["no_verification_status"], "unstatused records")
    # 4. The 38 DEV genuine items are all present; growth entries are
    # counted separately and must reconcile with the build report.
    dev_entries = [e for e in lexicon["entries"] if e.get("dev_item_id")]
    suite.check("dev-entries-present", 38, len(dev_entries),
                "all 38 DEV genuine items admitted")
    suite.check("admitted-total", report["admitted_total"],
                len(lexicon["entries"]),
                "lexicon size matches build report")
    suite.check("admitted-derja", report["admitted_derja"],
                sum(1 for e in lexicon["entries"]
                    if e["register"] == "derja"), "Derja entries")
    suite.check("admitted-not-derja", report["admitted_not_derja"],
                sum(1 for e in lexicon["entries"]
                    if e["register"] != "derja"),
                "attested-not-Derja entries")
    growth_entries = [e for e in lexicon["entries"]
                      if e.get("candidate_id")]
    suite.check("growth-admitted", report["growth"]["admitted"],
                len(growth_entries),
                "growth entries match build report")
    suite.check("growth-entries-have-candidate-id", True,
                all(e.get("candidate_id") for e in growth_entries),
                "every growth entry carries its candidate id")
    return suite


def suite_f_sealed_guard():
    suite = Suite("F: sealed-set guard")
    # Direct guard: sealed path names are refused, never opened.
    for path in ("/tmp/example-sealed/items.jsonl",
                 "/tmp/held-out-acceptance.jsonl",
                 r"C:\example\private-eval\items.json"):
        try:
            from attestation_gate import assert_not_sealed_path
            assert_not_sealed_path(path)
            suite.check("guard:%s" % path, "SealedPathError", "no error",
                        "sealed path was not refused")
        except SealedPathError:
            suite.check("guard:%s" % path, "SealedPathError", "SealedPathError")
    # No module in this build opens a sealed path: static scan.
    import glob
    sealed_fragments = ("example-sealed", "held-out-acceptance",
                        "private-eval")
    for path in glob.glob(os.path.join(REPO_ROOT, "corpus",
                                       "attestation_gate.py")) + \
            glob.glob(os.path.join(REPO_ROOT, "corpus",
                                   "build_attested_lexicon.py")) + \
            glob.glob(os.path.join(REPO_ROOT, "benchmark", "aud030",
                                   "run_regression.py")) + \
            glob.glob(os.path.join(REPO_ROOT, "apps", "api", "app",
                                   "attestation.py")):
        with open(path, encoding="utf-8") as f:
            source = f.read()
        bad = [line.strip()[:100] for line in source.splitlines()
               if "open(" in line
               and any(frag in line for frag in sealed_fragments)]
        suite.check("static-guard:%s" % os.path.basename(path), [], bad,
                    "an open() call touches a sealed path" if bad else "")
    # Live guard: with the sealed env var set, the harness refuses
    # before doing anything, and the dummy file is byte-identical after.
    with tempfile.TemporaryDirectory() as tmp:
        dummy = os.path.join(tmp, "dummy_acceptance.jsonl")
        with open(dummy, "w", encoding="utf-8") as f:
            f.write('{"id": "DUMMY", "note": "not the sealed set"}\n')
        before_hash = _sha256_file(dummy)
        before_mtime = os.stat(dummy).st_mtime_ns
        env = dict(os.environ)
        env[SEALED_ENV_VAR] = dummy
        proc = subprocess.run(
            [sys.executable, os.path.abspath(__file__)],
            env=env, capture_output=True, text=True, timeout=120)
        suite.check("env-refusal-exit", True, proc.returncode != 0,
                    "exit=%d, stdout=%s" % (proc.returncode,
                                            proc.stdout[:200]))
        suite.check("env-refusal-message", True,
                    ("refus" in (proc.stdout + proc.stderr).lower()
                     or "sealed" in (proc.stdout + proc.stderr).lower()),
                    "no refusal message printed")
        suite.check("dummy-unchanged", before_hash, _sha256_file(dummy),
                    "dummy file was touched by the refused run")
        suite.check("dummy-mtime-unchanged", before_mtime,
                    os.stat(dummy).st_mtime_ns, "dummy file was touched")
    return suite


def suite_g_determinism():
    suite = Suite("G: lexicon rebuild is deterministic")
    from build_attested_lexicon import build
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "attested_lexicon.json")
        report_out = os.path.join(tmp, "report.json")
        growth_path = os.path.join(REPO_ROOT, "corpus",
                                   "lexicon_growth.jsonl")
        lexicon, _report = build(DEV_PATH, KB_PATH,
                                 os.path.join(REPO_ROOT, "corpus",
                                              "needs_review.jsonl"),
                                 growth_path=(growth_path
                                              if os.path.exists(growth_path)
                                              else None))
        with open(out, "w", encoding="utf-8") as f:
            json.dump(lexicon, f, ensure_ascii=False, indent=2, sort_keys=True)
            f.write("\n")
        committed = json.load(open(LEXICON_PATH, encoding="utf-8"))
        suite.check("rebuild-entries-identical", committed["entries"],
                    lexicon["entries"], "entries differ from committed lexicon")
        suite.check("rebuild-sources-identical", committed["sources"],
                    lexicon["sources"], "source hashes differ")
    return suite


def main():
    try:
        assert_no_sealed_env()
    except SealedPathError as exc:
        print("REFUSED: %s" % exc)
        print("The regression harness runs on non-sealed data only.")
        return 2
    print("MAGO attestation-gate regression harness (non-sealed data only)")
    print("lexicon: %s" % LEXICON_PATH)
    gate = AttestationGate(lexicon_path=LEXICON_PATH)
    print("lexicon entries: %d (Derja %d, not-Derja %d)"
          % (len(gate), len(gate.admitted_entry_ids()),
             len(gate.entries) - len(gate.admitted_entry_ids())))
    suites = [
        suite_a_dev_genuine(gate),
        suite_b_dev_fabricated(gate),
        suite_c_adversarial_fake_derja(gate),
        suite_d_spelling_variants(gate),
        suite_e_exclusion_audit(gate),
        suite_f_sealed_guard(),
        suite_g_determinism(),
    ]
    print("\n== results ==")
    all_ok = True
    total_pass = 0
    total_fail = 0
    for suite in suites:
        all_ok = suite.report() and all_ok
        total_pass += suite.passed
        total_fail += len(suite.failed)
    print("\ntotal: %d passed, %d failed" % (total_pass, total_fail))
    if all_ok:
        print("REGRESSION: PASS — gate admits only externally evidenced "
              "Derja; fabricated expressions are unattested; no sealed "
              "material was read.")
        return 0
    print("REGRESSION: FAIL — see failures above.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
