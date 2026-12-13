"""Tests for the MAGO attestation gate (Mission 6, AUD-030).

Stdlib unittest only — no pytest in this environment:
    python3 -m unittest benchmark.aud030.test_attestation_gate -v
(or run from the repo root: python3 -m unittest discover -s
benchmark/aud030 -p "test_attestation_gate.py")

Non-sealed data only. The sealed acceptance set is never referenced
except by the guard tests, which assert it is refused.
"""

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "corpus"))
sys.path.insert(0, os.path.join(REPO_ROOT, "apps", "api", "app"))

from attestation_gate import (  # noqa: E402
    AttestationGate,
    SealedPathError,
    assert_not_sealed_path,
    normalize_expression,
    skeleton,
)
from build_attested_lexicon import _parse_forms  # noqa: E402


def _load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


class TestNormalisation(unittest.TestCase):
    def test_arabic_diacritics_stripped(self):
        self.assertEqual(normalize_expression("صَيْف"), "صيف")

    def test_alef_forms_fold(self):
        self.assertEqual(normalize_expression("أهلا"),
                         normalize_expression("اهلا"))

    def test_latin_case_folded(self):
        self.assertEqual(normalize_expression("SIF"), "sif")

    def test_skeleton_unifies_arabizi_digits(self):
        self.assertEqual(skeleton("wa9tech"), skeleton("waqtach"))
        self.assertEqual(skeleton("alech"), skeleton("3lech"))

    def test_arabic_has_no_skeleton(self):
        self.assertEqual(skeleton("صيف"), "")

    def test_empty_normalises_to_empty(self):
        self.assertEqual(normalize_expression(""), "")
        self.assertEqual(normalize_expression(None), "")


class TestGateDecisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gate = AttestationGate(
            lexicon_path=os.path.join(REPO_ROOT, "corpus",
                                      "attested_lexicon.json"))

    def test_admits_genuine_derja_arabizi(self):
        self.assertEqual(self.gate.lookup("sif")["decision"], "admitted")
        self.assertEqual(self.gate.lookup("chkoun")["decision"], "admitted")

    def test_admits_genuine_derja_arabic(self):
        self.assertEqual(self.gate.lookup("شكون")["decision"], "admitted")
        self.assertEqual(self.gate.lookup("صيف")["decision"], "admitted")

    def test_admits_stored_digit_spelling_exactly(self):
        result = self.gate.lookup("WA9TECH")
        self.assertEqual(result["decision"], "admitted")
        self.assertEqual(result["match"], "exact")

    def test_admits_unstored_spelling_via_skeleton(self):
        # "waqtech" is not a stored form; its skeleton (wqtch) matches
        # the stored waqtach / wa9tech entry.
        result = self.gate.lookup("WAQTECH")
        self.assertEqual(result["decision"], "admitted")
        self.assertEqual(result["match"], "skeleton")

    def test_msa_word_is_attested_not_derja(self):
        result = self.gate.lookup("mustashfa")
        self.assertEqual(result["decision"], "attested_not_derja")
        self.assertEqual(result["register"], "msa")

    def test_other_dialect_is_attested_not_derja(self):
        result = self.gate.lookup("daba")
        self.assertEqual(result["decision"], "attested_not_derja")
        self.assertEqual(result["register"], "other-dialect-moroccan")

    def test_rejects_fabricated_dev_words(self):
        for expr in ("مشنڨر", "zmekch", "marnoufa", "seltouma"):
            with self.subTest(expr=expr):
                self.assertEqual(self.gate.lookup(expr)["decision"],
                                 "unattested")

    def test_rejects_fabricated_dev_idioms(self):
        for expr in ("حطّ المفتاح في جيب الريح",
                     "3ta lerri7 kelmtou",
                     "ched ellil men wedhnou"):
            with self.subTest(expr=expr):
                self.assertEqual(self.gate.lookup(expr)["decision"],
                                 "unattested")

    def test_rejects_nonsense_and_empty(self):
        self.assertEqual(self.gate.lookup("blargh")["decision"], "unattested")
        self.assertEqual(self.gate.lookup("")["decision"], "unattested")

    def test_admitted_entry_carries_cited_evidence(self):
        result = self.gate.lookup("sif")
        self.assertEqual(result["entry_id"], "att-D-AMB-001")
        self.assertEqual(len(result["evidence"]), 2)
        for source in result["evidence"]:
            self.assertTrue(source["locator"].startswith("http"))


class TestLexiconEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = os.path.join(REPO_ROOT, "corpus", "attested_lexicon.json")
        cls.lexicon = json.load(open(path, encoding="utf-8"))
        report_path = os.path.join(
            REPO_ROOT, "corpus", "attested_lexicon.BUILD_REPORT.json")
        cls.report = json.load(open(report_path, encoding="utf-8"))

    def test_only_dev_genuine_items_admitted(self):
        # The 38 DEV genuine items are all present; growth entries sit
        # on top of them and must reconcile with the build report.
        dev_entries = [e for e in self.lexicon["entries"]
                       if e.get("dev_item_id")]
        self.assertEqual(len(dev_entries), 38)
        self.assertEqual(len(self.lexicon["entries"]),
                         self.report["admitted_total"])
        self.assertEqual(
            sum(1 for e in self.lexicon["entries"]
                if e["register"] == "derja"),
            self.report["admitted_derja"])
        self.assertEqual(
            sum(1 for e in self.lexicon["entries"]
                if e["register"] != "derja"),
            self.report["admitted_not_derja"])
        for entry in self.lexicon["entries"]:
            if not entry.get("dev_item_id"):
                with self.subTest(entry=entry["id"]):
                    self.assertIn(entry.get("category"),
                                  ("growth", "ambiguous"))
                    self.assertTrue(entry.get("candidate_id"))

    def test_every_entry_has_two_cited_sources(self):
        for entry in self.lexicon["entries"]:
            with self.subTest(entry=entry["id"]):
                self.assertGreaterEqual(entry["evidence_count"], 2)
                for source in entry["evidence"]:
                    self.assertTrue(source["title"])
                    self.assertTrue(source["locator"])

    def test_no_agent_authored_material_admitted(self):
        audit = self.report["knowledge_base_audit"]
        self.assertEqual(audit["admitted_from_kb"], 0)
        self.assertEqual(audit["authored_example"], 261)
        self.assertEqual(audit["needs_review_held_out"], 17)
        text = json.dumps(self.lexicon, ensure_ascii=False)
        self.assertNotIn("kb-", text)

    def test_headword_parse_covers_all_genuine_dev_items(self):
        dev = _load_jsonl(os.path.join(
            REPO_ROOT, "benchmark", "aud030", "aud030_dev.jsonl"))
        genuine = [r for r in dev
                   if r["category"] not in ("fabricated_word",
                                            "fabricated_idiom")]
        self.assertEqual(len(genuine), 38)
        for item in genuine:
            headword, forms = _parse_forms(
                item["ground_truth"].get("true_fact", ""))
            with self.subTest(item=item["id"]):
                self.assertTrue(headword)
                self.assertGreaterEqual(len(forms), 1)


class TestSealedGuard(unittest.TestCase):
    def test_sealed_paths_refused(self):
        for path in ("/tmp/example-sealed/items.jsonl",
                     "/tmp/held-out-acceptance.jsonl",
                     r"C:\example\private-eval\items.json"):
            with self.subTest(path=path):
                with self.assertRaises(SealedPathError):
                    assert_not_sealed_path(path)

    def test_gate_refuses_sealed_lexicon_path(self):
        with self.assertRaises(SealedPathError):
            AttestationGate(lexicon_path="/tmp/example-sealed/lexicon.json")


class TestApiWrapper(unittest.TestCase):
    def test_check_expression_and_note(self):
        from attestation import attestation_note, check_expression
        admitted = check_expression("sif")
        self.assertEqual(admitted["decision"], "admitted")
        self.assertIsNone(attestation_note(admitted))
        unattested = check_expression("zmekch")
        self.assertEqual(unattested["decision"], "unattested")
        self.assertIn("can't confirm", attestation_note(unattested))
        not_derja = check_expression("mustashfa")
        self.assertEqual(not_derja["decision"], "attested_not_derja")
        self.assertIn("msa", attestation_note(not_derja))


if __name__ == "__main__":
    unittest.main()
