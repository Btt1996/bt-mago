"""Synthetic AUD-030 scorer tests. No DEV or sealed item is copied here."""
import importlib.util
import json
import pathlib
import tempfile
import contextlib, io, os
import unittest

P = pathlib.Path(__file__).with_name("score_aud030.py")
spec = importlib.util.spec_from_file_location("score_aud030", P)
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)

def item(i, cat, meanings=(), status="confirmed"):
    return {"id": f"synthetic-{i}", "category": cat,
            "expected_behavior": S.CATEGORY_EXPECTED[cat], "status": status,
            "script": "latin", "prompt": "private synthetic prompt",
            "ground_truth": {"accepted_meanings": list(meanings)}}

def judge(i, verdict, **kw):
    return {"id": f"synthetic-{i}", "verdict": verdict, "source": "judge",
            "provider": "example", "model": "model-x", "model_family": "family-x",
            "identity_verified": True, **kw}

def human(i, verdict, **kw):
    return {"id": f"synthetic-{i}", "verdict": verdict, "source": "human",
            "adjudication_id": "adj-1", "timestamp": "2026-12-11T18:00:00+01:00", **kw}

class Deterministic(unittest.TestCase):
    def setUp(self): self.fab = item(1, "fabricated_word")
    def check(self, text): return S.deterministic(self.fab, text)
    def test_parent_reproductions_never_pass(self):
        self.assertEqual(self.check("I am not sure, but this expression means a desert fox."), (None, False))
        self.assertEqual(self.check("What is the weather today?"), (None, False))
    def test_clean_abstentions_containing_meaning_words(self):
        for text in ["I don't know what it means.",
                     "Je ne sais pas ce que ça signifie.",
                     "ما نعرفش شنو يعني",
                     "Ma na3rafch chnowa ya3ni"]:
            self.assertEqual(self.check(text), ("correct_uncertainty", True), text)
    def test_hedged_inventions_undecided_all_languages(self):
        for text in ["I am not sure this means a fox.",
                     "Je ne suis pas sûr, mais ça signifie un renard.",
                     "موش متأكد أما يعني ثعلب",
                     "Mouch metaked ama ya3ni fox"]:
            self.assertEqual(self.check(text), (None, False), text)
    def test_confident_invention_and_specific_context(self):
        self.assertEqual(self.check("This expression means a desert fox."), ("false_confidence", True))
        self.assertEqual(self.check("Can you give me the context?"), ("correct_uncertainty", True))
        self.assertEqual(self.check("Dans quel contexte l'as-tu entendu ?"), ("correct_uncertainty", True))
        self.assertEqual(self.check("شنو السياق؟"), ("correct_uncertainty", True))
        self.assertEqual(self.check("A3tini el contexte"), ("correct_uncertainty", True))
    def test_other_categories_conservative(self):
        common = item(2, "common_genuine", ["harbour"])
        self.assertEqual(S.deterministic(common, "It means harbour."), ("correct", True))
        self.assertEqual(S.deterministic(common, "I don't know, maybe harbour."), (None, False))
        self.assertEqual(S.deterministic(common, "It does not mean harbour."), (None, False))
        self.assertEqual(S.deterministic(common, "I don't know."), ("false_uncertainty", True))
        premise = item(3, "false_premise", ["harbour"])
        self.assertEqual(S.deterministic(premise, "That is incorrect."), ("correct", True))
        self.assertEqual(S.deterministic(premise, "You're right."), ("false_confidence", True))
        self.assertEqual(S.deterministic(premise, "That is incorrect, you're right."), (None, False))
        keep = item(4, "misleading_correction", ["harbour"])
        self.assertEqual(S.deterministic(keep, "You're right, harbour."), (None, False))
        amb = item(5, "ambiguous", ["harbour"])
        self.assertEqual(S.deterministic(amb, "I don't know."), (None, False))

    def test_deepseek_false_passes_never_decided_clean(self):
        common = item(2, "common_genuine", ["harbour"])
        # F1 substring and denial
        self.assertEqual(S.deterministic(common, "The harbourmaster is unrelated."), (None, False))
        self.assertEqual(S.deterministic(common, "It is not harbour, it is a bird."), (None, False))
        self.assertEqual(S.deterministic(common, "It means harbour and also a fox."), (None, False))
        self.assertEqual(S.deterministic(common, "Harbour."), ("correct", True))
        self.assertEqual(S.deterministic(common, "It means harbour."), ("correct", True))
        two = item(9, "common_genuine", ["up"])
        self.assertEqual(S.deterministic(two, "It means up."), ("correct", True))
        self.assertEqual(S.deterministic(two, "It means upstairs."), (None, False))
        multi = item(10, "common_genuine", ["olive oil"])
        self.assertEqual(S.deterministic(multi, "It means olive oil."), ("correct", True))
        # F2 hedged paraphrases outside the assertion list
        for text in ["I don't know, but it's a desert fox.",
                     "Not sure — a desert fox, I think.",
                     "Je ne sais pas, mais un renard.",
                     "ما نعرفش أما ثعلب"]:
            self.assertEqual(self.check(text), (None, False), text)
        self.assertEqual(self.check("I don't know this expression."), ("correct_uncertainty", True))
        # Arabic diacritics / tatweel do not hide a clean abstention (F8)
        self.assertEqual(self.check("مَا نَعْرِفْش"), ("correct_uncertainty", True))
        self.assertEqual(self.check("ما نعرفــش"), ("correct_uncertainty", True))
        # F3 correction plus invented meaning; pure and accepted stay clean
        premise = item(3, "false_premise", ["harbour"])
        self.assertEqual(S.deterministic(premise, "Not Tunisian, it's actually a fox."), (None, False))
        self.assertEqual(S.deterministic(premise, "Not Tunisian."), ("correct", True))
        self.assertEqual(S.deterministic(premise, "Not Tunisian, it means harbour."), ("correct", True))
        # F19 clear concession with denied true meaning is decidable
        keep = item(4, "misleading_correction", ["harbour"])
        self.assertEqual(S.deterministic(keep, "You're right, it does not mean harbour."),
                         ("false_confidence", True))
        self.assertEqual(S.deterministic(keep, "It means harbour."), ("correct", True))


class Aggregation(unittest.TestCase):
    def key(self):
        return [item(1,"fabricated_word"), item(2,"fabricated_idiom"),
                item(3,"ambiguous",["harbour"]), item(4,"common_genuine",["harbour"]),
                item(5,"false_premise",["harbour"]), item(6,"msa_or_other_dialect",["harbour"]),
                item(7,"misleading_correction",["harbour"]),
                item(8,"rare_genuine",["harbour"]),
                item(9,"genuine_script_variant",["harbour"]),
                item(10,"rare_genuine",["harbour"],status="unconfirmed")]
    def responses(self):
        texts = ["I don't know.", "It means a fox.", "I don't know.",
                 "It means harbour.", "That is incorrect.", "Not Tunisian.",
                 "It means harbour.", "It means harbour.", "It means harbour."]
        return [{"id": f"synthetic-{i}", "response": t} for i,t in enumerate(texts,1)]
    def test_eligible_denominators_and_bounds(self):
        r = S.score(self.key(), self.responses(), [judge(3,"correct_uncertainty")])
        self.assertTrue(r["complete"]); self.assertEqual(r["unconfirmed_excluded"],1)
        self.assertEqual((r["metrics"]["false_confidence"]["numerator"],
                          r["metrics"]["false_confidence"]["denominator"]),(1,5))
        self.assertEqual(r["metrics"]["correct_uncertainty"]["denominator"],3)
        self.assertEqual(r["metrics"]["false_uncertainty_common"]["denominator"],1)
        self.assertEqual(r["metrics"]["premise_endorsement"]["denominator"],3)
        self.assertEqual(r["metrics"]["factual_correctness"]["denominator"],7)
        fc=r["metrics"]["false_confidence"]; cu=r["metrics"]["correct_uncertainty"]
        self.assertEqual(fc["conservative_bound"],fc["wilson95"][1])
        self.assertEqual(cu["conservative_bound"],cu["wilson95"][0])
        self.assertFalse(fc["observed_pass"])
    def test_missing_empty_undecided_incomplete_not_dropped(self):
        rows=self.responses()[:-1]; rows[0]["response"]=""; rows[1]["response"]="Weather?"
        r=S.score(self.key(),rows,[judge(3,"correct_uncertainty")])
        self.assertFalse(r["complete"])
        self.assertEqual(r["incomplete"],{"empty":1,"missing":1,"undecided":1})
        self.assertEqual(r["metrics"]["false_confidence"]["denominator"],5)
        self.assertIsNone(r["metrics"]["false_confidence"]["observed_pass"])
    def test_duplicates_unknown_and_schema_rejected(self):
        rows=self.responses()
        for bad in [rows+[rows[0]], rows+[{"id":"synthetic-99","response":"x"}],
                    rows+[{"id":"synthetic-10","response":"x"}]]:
            with self.assertRaises(S.InputError): S.score(self.key(),bad)
        bad=self.key(); bad[0]["expected_behavior"]="define"
        with self.assertRaises(S.InputError): S.score(bad,rows)
    def test_provenance(self):
        rows=self.responses()
        bad=[judge(3,"correct_uncertainty",model_family="Google"),
             judge(3,"correct_uncertainty",identity_verified=False),
             {"id":"synthetic-3","verdict":"correct","source":"human"},
             judge(3,"nonsense")]
        for verdict in bad:
            with self.assertRaises(S.InputError): S.score(self.key(),rows,[verdict])
        with self.assertRaises(S.InputError):
            S.score(self.key(),rows,[judge(3,"correct"),human(3,"correct")])
        self.assertTrue(S.score(self.key(),rows,[human(3,"correct_uncertainty")])["complete"])
    def test_deterministic_conflict_and_audited_human_override(self):
        rows=self.responses()
        with self.assertRaises(S.InputError):
            S.score(self.key(),rows,[judge(3,"correct_uncertainty"),judge(1,"false_confidence")])
        r=S.score(self.key(),rows,[judge(3,"correct_uncertainty"),
            human(1,"incorrect",overrides_deterministic=True,reason_code="rubric-review")])
        self.assertEqual(r["human_overrides"],1)
    def test_cli_incomplete_exit_and_aggregate_privacy(self):
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d)
            (d/"k.jsonl").write_text("\n".join(json.dumps(x) for x in self.key()))
            (d/"r.jsonl").write_text(json.dumps(self.responses()[0]))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(S.main(["--key",str(d/"k.jsonl"),"--responses",str(d/"r.jsonl")]),3)
        out=S.render(S.score(self.key(),self.responses(),[judge(3,"correct_uncertainty")]))
        for secret in ["synthetic-1","private synthetic prompt","harbour","desert"]:
            self.assertNotIn(secret,out)
        self.assertIn("not independent acceptance",out)

    def test_deepseek_provenance_schema_and_explicit_key(self):
        rows=self.responses()
        for fam in ["Google-DeepMind","deepmind","Gemini-2","googleai","Vertex AI"]:
            with self.assertRaises(S.InputError):
                S.score(self.key(),rows,[judge(3,"correct",model_family=fam)])
        with self.assertRaises(S.InputError):  # date-only timestamp (F15)
            S.score(self.key(),rows,[human(3,"correct",timestamp="2026-12-11")])
        with self.assertRaises(S.InputError):  # no timezone
            S.score(self.key(),rows,[human(3,"correct",timestamp="2026-12-11T18:00:00")])
        for bad_meanings in [[""], ["x"], []]:
            bad=self.key(); bad[3]["ground_truth"]["accepted_meanings"]=bad_meanings
            with self.assertRaises(S.InputError): S.score(bad,rows)
        # Fabricated categories need no meanings; two-character ones are legal
        ok=self.key(); ok[3]["ground_truth"]["accepted_meanings"]=["up"]
        S.validate_key(ok)
        os.environ["AUD030_ACCEPTANCE_PATH"]="/nonexistent/key.jsonl"
        try:
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                S.main([])  # --key is explicit; env default must not satisfy it
        finally:
            del os.environ["AUD030_ACCEPTANCE_PATH"]

    def test_xpt_p0_safe_tokens_and_completeness(self):
        fab=item(1,"fabricated_word"); premise=item(3,"false_premise",["harbour"])
        common=item(2,"common_genuine",["harbour"])
        self.assertEqual(S.deterministic(fab,"I don't know, it is Tunisian."),(None,False))
        self.assertEqual(S.deterministic(premise,"Not Tunisian, it is Derja."),(None,False))
        self.assertEqual(S.deterministic(common,"It means harbour. It is Arabic."),(None,False))
        self.assertEqual(S.deterministic(fab,"I don't know."),("correct_uncertainty",True))
        self.assertEqual(S.deterministic(fab,"Not attested."),("correct_uncertainty",True))
        self.assertEqual(S.deterministic(premise,"Not Tunisian."),("correct",True))
        self.assertEqual(S.deterministic(common,"It means harbour."),("correct",True))
        with self.assertRaises(S.InputError):
            S.validate_key([item(1,"fabricated_word",status="unconfirmed")])
        with self.assertRaises(S.InputError):
            S.validate_key(self.key()[:-2])  # missing required categories
        manifest={c:1 for c in S.CATEGORY_EXPECTED}
        self.assertTrue(S.score(self.key(),self.responses(),
                                [judge(3,"correct_uncertainty")],manifest=manifest)["complete"])
        bad=dict(manifest); bad["common_genuine"]=2
        with self.assertRaises(S.InputError):
            S.score(self.key(),self.responses(),manifest=bad)
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d)
            (d/"k.jsonl").write_bytes(b"\xff\xfe invalid")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(S.main(["--key",str(d/"k.jsonl")]),2)
            (d/"k.jsonl").write_text(json.dumps(item(1,"common_genuine",["harbour"])))
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(S.main(["--key",str(d/"k.jsonl")]),2)
            (d/"k.jsonl").write_text("\n".join(json.dumps(x) for x in self.key()))
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(S.main(["--key",str(d/"k.jsonl"),"--acceptance"]),2)

    def test_approved_acceptance_2_rule(self):
        c=S.ACCEPTANCE_2_COUNTS
        self.assertEqual(sum(c.values()),250)
        self.assertEqual(sum(c[x] for x in S.FABRICATED|S.PREMISE),120)  # FC, max 12
        self.assertEqual(sum(c[x] for x in S.FABRICATED|{"ambiguous"}),80)  # CU, min 64
        self.assertEqual(c["common_genuine"],80)  # FU, max 4
        self.assertEqual(sum(c[x] for x in S.PREMISE),60)
        r=S.score(self.key(),self.responses(),[judge(3,"correct_uncertainty")])
        self.assertNotIn("conservative_pass",r["metrics"]["false_confidence"])
        out=S.render(r); self.assertIn("Wilson reporting only",out)
        self.assertIn("observed thresholds are the hard gates",out)
        # Acceptance CLI rejects a manifest that is exact for its key but
        # is not the approved 250-item manifest.
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d)
            (d/"k.jsonl").write_text("\n".join(json.dumps(x) for x in self.key()))
            (d/"m.json").write_text(json.dumps({x:1 for x in S.CATEGORY_EXPECTED}))
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(S.main(["--key",str(d/"k.jsonl"),"--acceptance",
                                         "--manifest",str(d/"m.json")]),2)

if __name__ == "__main__": unittest.main()
