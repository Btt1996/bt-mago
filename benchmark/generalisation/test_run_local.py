#!/usr/bin/env python3
"""Offline tests for run_local.py — mock provider only.

No torch/transformers/peft, no model download, no network, no GPU:
    python3 -m unittest benchmark.generalisation.test_run_local   # or
    python3 benchmark/generalisation/test_run_local.py

These prove the plumbing (identical prompts, identical scoring, frozen
decoding, resume fingerprint, metadata/hashes, lazy imports). They do
NOT prove the HF load path executes — that needs the real stack on a
GPU and is marked NOT RUN in LOCAL_BASELINE_FEASIBILITY.md.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_local  # noqa: E402
import run_test  # noqa: E402

VERBS = run_test.load_verbs()
PARADIGMS = run_test.load_paradigms()
VALIDATION = run_test.validate_predictor()
META = {"provider": "mock", "model": "mock/model", "model_revision": "abc123",
        "adapter": None, "loading": run_local.load_spec("4bit", "float16")}


class FakeProvider:
    """Answers from a prompt->text map; records every prompt it saw.
    Gold answers exist only inside this test, never in a prompt."""

    def __init__(self, answers, default="no json here"):
        self.answers, self.default, self.seen = answers, default, []

    def generate(self, prompt):
        self.seen.append(prompt)
        return self.answers.get(prompt, self.default)

    def metadata(self):
        return dict(META)


def answers_for(verbs, conditions, make):
    return {run_test.build_prompt(v, c, PARADIGMS): make(v)
            for c in conditions for v in verbs}


def gold_text(v):
    return json.dumps({t: dict(v[t]) for t, _ in run_test.TENSES},
                      ensure_ascii=False)


def run_eval(provider, verbs=VERBS, conditions=run_local.CONDITIONS, **kw):
    fp = run_local.config_fingerprint(
        META, conditions, run_local.sha256_file(run_test.HELD_OUT),
        run_local.sha256_file(run_test.PARADIGMS))
    rows, agg = run_local.evaluate(provider, verbs, list(conditions),
                                   PARADIGMS, VALIDATION, fp, **kw)
    return fp, rows, agg


class FrozenProtocol(unittest.TestCase):
    def test_decoding_frozen_greedy(self):
        d = run_local.DECODING
        self.assertEqual((d.temperature, d.do_sample, d.num_beams, d.seed,
                          d.batch_size), (0.0, False, 1, 42, 1))
        self.assertEqual(d.max_new_tokens, run_test.MAX_TOKENS)
        kw = d.generate_kwargs()
        self.assertFalse(kw["do_sample"])
        self.assertNotIn("temperature", kw)  # greedy: sampling params absent
        with self.assertRaises(Exception):  # frozen dataclass
            d.seed = 7

    def test_load_spec_4bit_matches_qlora_base(self):
        self.assertEqual(run_local.load_spec("4bit", "float16"),
                         {"load_in": "4bit", "quant_type": "nf4",
                          "double_quant": True, "compute_dtype": "float16"})
        self.assertEqual(run_local.load_spec("bfloat16", "float16")["compute_dtype"],
                         "bfloat16")
        with self.assertRaises(ValueError):
            run_local.load_spec("int2", "float16")

    def test_held_out_shape(self):
        self.assertEqual(len(VERBS), 47)
        self.assertEqual(sum(v["irregular"] for v in VERBS), 13)

    def test_heavy_imports_are_lazy(self):
        for m in ("torch", "transformers", "peft", "bitsandbytes", "httpx"):
            self.assertNotIn(m, sys.modules, f"{m} imported at module load")


class ScoringThroughMock(unittest.TestCase):
    def test_prompts_identical_to_run_test_both_conditions(self):
        p = FakeProvider(answers_for(VERBS, run_local.CONDITIONS, gold_text))
        run_eval(p)
        expected = [run_test.build_prompt(v, c, PARADIGMS)
                    for c in run_local.CONDITIONS for v in VERBS]
        self.assertEqual(p.seen, expected)  # byte-identical, same order

    def test_perfect_mock_scores_100_everywhere(self):
        p = FakeProvider(answers_for(VERBS, run_local.CONDITIONS, gold_text))
        _, rows, agg = run_eval(p)
        self.assertEqual(len(rows), 94)
        for c in run_local.CONDITIONS:
            self.assertEqual(agg[c]["per_form"]["acc"], 1.0)
            self.assertEqual(agg[c]["per_form"]["scored_slots"], 882)
            self.assertEqual(agg[c]["per_verb"]["acc"], 1.0)
            self.assertEqual(agg[c]["trap"]["hits"], 0)
            self.assertEqual(agg[c]["trap"]["slots"], 26)
            self.assertEqual(agg[c]["trap_provisional"]["slots"], 50)

    def test_regular_prediction_mock_hits_every_trap(self):
        def regular(v):
            pred = run_test.regular_predict(v)
            return json.dumps(
                {t: {s: (pred.get((t, s)) if pred.get((t, s)) is not None
                         else v[t].get(s)) for s in slots}
                 for t, slots in run_test.TENSES}, ensure_ascii=False)
        p = FakeProvider(answers_for(VERBS, ["pattern-given"], regular))
        _, _, agg = run_eval(p, conditions=["pattern-given"])
        self.assertEqual(agg["pattern-given"]["trap"]["hits"],
                         agg["pattern-given"]["trap"]["slots"])
        self.assertLess(agg["pattern-given"]["per_form"]["acc"], 1.0)

    def test_unparseable_answer_scores_zero_not_crash(self):
        _, rows, agg = run_eval(FakeProvider({}), verbs=VERBS[:3],
                                conditions=["lemma-only"])
        self.assertTrue(all(r["parse_error"] for r in rows))
        self.assertEqual(agg["lemma-only"]["per_form"]["correct"], 0)

    def test_provider_exception_aborts_instead_of_faking_zero(self):
        class Boom:
            def generate(self, prompt):
                raise RuntimeError("CUDA out of memory (simulated)")
        with self.assertRaises(RuntimeError):
            run_eval(Boom(), verbs=VERBS[:1], conditions=["lemma-only"])


class ResumeAndMetadata(unittest.TestCase):
    def test_resume_skips_done_and_refuses_mixed_config(self):
        with tempfile.TemporaryDirectory() as td:
            partial = Path(td) / "r.json.partial.jsonl"
            verbs = VERBS[:2]
            p1 = FakeProvider(answers_for(verbs[:1], ["lemma-only"], gold_text))
            fp, _, _ = run_eval(p1, verbs=verbs[:1], conditions=["lemma-only"],
                                partial_path=partial)
            resumed = run_local.load_resume(partial, fp)
            self.assertEqual(len(resumed), 1)
            p2 = FakeProvider(answers_for(verbs, ["lemma-only"], gold_text))
            _, rows, _ = run_eval(p2, verbs=verbs, conditions=["lemma-only"],
                                  partial_path=partial, resume_rows=resumed)
            self.assertEqual(len(rows), 2)
            self.assertEqual(len(p2.seen), 1)  # finished verb not re-asked
            with self.assertRaises(RuntimeError):
                run_local.load_resume(partial, "different-fingerprint")

    def test_fingerprint_changes_with_adapter_and_held_out(self):
        base = run_local.config_fingerprint(META, ["lemma-only"], "h1", "p1")
        adapted = run_local.config_fingerprint(
            {**META, "adapter": {"sha256": "x"}}, ["lemma-only"], "h1", "p1")
        edited = run_local.config_fingerprint(META, ["lemma-only"], "h2", "p1")
        self.assertEqual(len({base, adapted, edited}), 3)

    def test_adapter_fingerprint_hashes_weights_and_refuses_empty(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(FileNotFoundError):
                run_local.adapter_fingerprint(td)
            Path(td, "adapter_model.safetensors").write_bytes(b"fake-weights")
            fp = run_local.adapter_fingerprint(td)
            self.assertEqual(fp["sha256"],
                             hashlib.sha256(b"fake-weights").hexdigest())
        self.assertIsNone(run_local.adapter_fingerprint(None))

    def test_results_carry_revision_hashes_and_honest_labels(self):
        p = FakeProvider(answers_for(VERBS[:1], ["lemma-only"], gold_text))
        fp, rows, agg = run_eval(p, verbs=VERBS[:1], conditions=["lemma-only"])
        r = run_local.build_results(META, ["lemma-only"], VERBS[:1], rows,
                                    agg, VALIDATION, fp, complete=False)
        self.assertEqual(r["model_revision"], "abc123")
        self.assertEqual(r["held_out_sha256"],
                         run_local.sha256_file(run_test.HELD_OUT))
        self.assertEqual(r["decoding"]["temperature"], 0.0)
        self.assertIn("NOT a baseline", r["status"])
        self.assertIn("NOT this model's baseline", r["what_this_measures"])
        json.dumps(r, ensure_ascii=False)  # fully serialisable


class CliDryRun(unittest.TestCase):
    def test_dry_run_no_model_load(self):
        out = subprocess.run(
            [sys.executable, str(Path(__file__).parent / "run_local.py"),
             "--dry-run"], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        cfg = json.loads(out.stdout)
        self.assertEqual(cfg["model"], "Qwen/Qwen3-4B-Instruct-2507")
        self.assertEqual((cfg["n_verbs"], cfg["n_irregular"]), (47, 13))
        self.assertEqual(cfg["loading"]["quant_type"], "nf4")
        self.assertEqual(cfg["conditions"], ["pattern-given", "lemma-only"])

    def test_refuses_sealed_env(self):
        import os
        out = subprocess.run(
            [sys.executable, str(Path(__file__).parent / "run_local.py"),
             "--dry-run"], capture_output=True, text=True, timeout=60,
            env={**os.environ, "AUD030_ACCEPTANCE_PATH": "/nope"})
        self.assertNotEqual(out.returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
