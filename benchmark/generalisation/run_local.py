#!/usr/bin/env python3
"""MAGO generalisation test — LOCAL Hugging Face model provider/scorer.

Scores a local HF causal LM (the planned base
``Qwen/Qwen3-4B-Instruct-2507``, optionally plus a PEFT LoRA adapter)
on the 47 held-out conjugation verbs, reusing ``run_test.py`` verbatim
for everything that defines the measurement:

* prompts: ``run_test.build_prompt`` — same ``PROMPT_TEMPLATE``, same
  paradigms text, same two conditions (``pattern-given``: class named
  in the prompt; ``lemma-only``: lemma + meaning only);
* scoring: ``run_test.parse_answer`` / ``score_record`` / ``aggregate``
  — per-form, per-verb (all scored slots right), per class, per
  evidence, irregular vs regular, headline irregular-trap rate over
  predictor-validated classes, provisional trap rate kept separate;
* predictor validation: ``run_test.validate_predictor``.

The ONLY model-specific step is transport: the identical prompt string
is sent as a single ``user`` message through the tokenizer's own chat
template (no system prompt added), because Qwen3-Instruct is a chat
model and the adapter is planned to be trained through that template.
That wrapping is recorded in every results file.

Frozen decoding (``DecodingConfig``, do not tune per run): greedy
(``do_sample=False``, temperature 0.0, 1 beam), seed 42, batch size 1,
``max_new_tokens=2048`` (same cap as ``run_test.MAX_TOKENS``). Greedy
GPU decoding is not bitwise-guaranteed across hardware/library
versions, so the results file records model revision, quantisation,
library versions and device; compare base vs adapter only under the
same recorded settings.

Discipline (unchanged from ``run_test.py`` / ``README.md``): the
held-out set is evaluation only — never training data, never teaching
material. This is NOT the sealed AUD-030 set; nothing here reads any
sealed material. The prompted-Gemini numbers in
``GENERALISATION_TEST.md`` (~39% per-form) are a Gemini result and are
NEVER the Qwen baseline. Gold forms still need native-speaker
verification before a fine-tune is judged on them.

Heavy imports (torch / transformers / peft / bitsandbytes) are lazy:
importing this module, ``--dry-run`` and the mock-provider tests work
with the standard library only.

Usage:
  python3 benchmark/generalisation/run_local.py --dry-run
      # config + hashes only; no model load, no network
  python3 benchmark/generalisation/run_local.py --condition both \
      --load-in 4bit --compute-dtype float16 \
      --output benchmark/generalisation/results/qwen3-4b-base.json
  python3 benchmark/generalisation/run_local.py --condition both \
      --adapter /path/to/adapter --output .../qwen3-4b-adapter.json
      # same command plus adapter = the adapter-vs-base comparison
  ... --resume     # reuse <output>.partial.jsonl if its config
                   # fingerprint matches exactly, else refuse
  ... --limit 1    # smoke only; result is labelled NOT a baseline
"""
import argparse
import hashlib
import json
import os
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_test  # noqa: E402  (same directory; defines the measurement)

DEFAULT_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
SCHEMA_VERSION = 1
CONDITIONS = ("pattern-given", "lemma-only")
EXPECTED_VERBS = 47
EXPECTED_IRREGULAR = 13


@dataclass(frozen=True)
class DecodingConfig:
    """Frozen decoding. Changing any field is a different measurement
    and must be a deliberate, recorded protocol change — the CLI
    deliberately exposes none of these as flags."""

    temperature: float = 0.0
    do_sample: bool = False
    num_beams: int = 1
    seed: int = 42
    max_new_tokens: int = run_test.MAX_TOKENS  # 2048, same as Gemini path
    batch_size: int = 1
    repetition_penalty: float = 1.0

    def generate_kwargs(self):
        # temperature is intentionally NOT passed: with do_sample=False
        # transformers warns/ignores sampling params. Greedy IS
        # temperature 0; the recorded config keeps both facts.
        return {
            "do_sample": self.do_sample,
            "num_beams": self.num_beams,
            "max_new_tokens": self.max_new_tokens,
            "repetition_penalty": self.repetition_penalty,
        }


DECODING = DecodingConfig()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def adapter_fingerprint(adapter_path):
    """sha256 of the adapter weights file, or None without an adapter.
    Refuses a directory with no recognisable weights rather than
    silently scoring the base model as 'the adapter'."""
    if not adapter_path:
        return None
    p = Path(adapter_path)
    for name in ("adapter_model.safetensors", "adapter_model.bin"):
        if (p / name).is_file():
            return {"path": str(p), "weights_file": name,
                    "sha256": sha256_file(p / name)}
    raise FileNotFoundError(
        f"adapter {adapter_path} has no adapter_model.safetensors/.bin")


def load_spec(load_in, compute_dtype):
    """Pure (stdlib) description of how weights will be loaded.
    ``HFLocalProvider`` translates this into torch/transformers objects;
    keeping it pure makes it testable and recordable without the stack."""
    if load_in not in ("4bit", "8bit", "bfloat16", "float16", "float32"):
        raise ValueError(f"unknown --load-in: {load_in}")
    if compute_dtype not in ("bfloat16", "float16", "float32"):
        raise ValueError(f"unknown --compute-dtype: {compute_dtype}")
    if load_in == "4bit":
        # Same NF4 + double quantisation as the planned QLoRA base
        # (training/pilot/train.py on mission6-training-pilot), so the
        # baseline measures the quantised system the adapter sits on.
        return {"load_in": "4bit", "quant_type": "nf4",
                "double_quant": True, "compute_dtype": compute_dtype}
    if load_in == "8bit":
        return {"load_in": "8bit", "compute_dtype": compute_dtype}
    return {"load_in": load_in, "compute_dtype": load_in}


class HFLocalProvider:
    """Local HF causal LM + optional PEFT adapter. All heavy imports
    happen in ``__init__``; constructing the class is the model load."""

    def __init__(self, model=DEFAULT_MODEL, revision=None, adapter=None,
                 load_in="4bit", compute_dtype="float16", device="auto",
                 decoding=DECODING):
        self.model_id = model
        self.adapter = adapter_fingerprint(adapter)
        self.spec = load_spec(load_in, compute_dtype)
        self.decoding = decoding
        self.revision = revision or self._resolve_revision(model)
        self._load(device)

    @staticmethod
    def _resolve_revision(model):
        """Pin a Hub model to the exact commit being scored. A local
        directory has no Hub revision and is recorded as such."""
        if Path(model).exists():
            return None
        from huggingface_hub import HfApi
        return HfApi().model_info(model).sha

    def _load(self, device):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        torch.manual_seed(self.decoding.seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(self.decoding.seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False

        dtype = getattr(torch, self.spec["compute_dtype"])
        kwargs = {"revision": self.revision, "torch_dtype": dtype}
        if self.spec["load_in"] in ("4bit", "8bit"):
            from transformers import BitsAndBytesConfig
            if self.spec["load_in"] == "4bit":
                kwargs["quantization_config"] = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_quant_type=self.spec["quant_type"],
                    bnb_4bit_use_double_quant=self.spec["double_quant"],
                    bnb_4bit_compute_dtype=dtype)
            else:
                kwargs["quantization_config"] = BitsAndBytesConfig(
                    load_in_8bit=True)
            kwargs["device_map"] = device
        elif device != "cpu":
            kwargs["device_map"] = device

        self.tokenizer = AutoTokenizer.from_pretrained(
            self.model_id, revision=self.revision)
        if not self.tokenizer.chat_template:
            raise RuntimeError(
                f"{self.model_id} tokenizer has no chat template; the "
                "frozen protocol sends the prompt as one user message")
        self.model = AutoModelForCausalLM.from_pretrained(
            self.model_id, **kwargs)
        if self.adapter:
            from peft import PeftModel
            self.model = PeftModel.from_pretrained(
                self.model, self.adapter["path"])
        self.model.eval()
        self._torch = torch

    def generate(self, prompt):
        torch = self._torch
        text = self.tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}],
            tokenize=False, add_generation_prompt=True)
        inputs = self.tokenizer(text, return_tensors="pt").to(
            self.model.device)
        pad = self.tokenizer.pad_token_id
        if pad is None:
            pad = self.tokenizer.eos_token_id
        with torch.no_grad():
            out = self.model.generate(
                **inputs, pad_token_id=pad,
                **self.decoding.generate_kwargs())
        new = out[0][inputs["input_ids"].shape[1]:]
        return self.tokenizer.decode(new, skip_special_tokens=True)

    def metadata(self):
        import platform

        import torch
        import transformers
        versions = {"python": platform.python_version(),
                    "torch": torch.__version__,
                    "transformers": transformers.__version__}
        for name in ("peft", "accelerate", "bitsandbytes"):
            try:
                versions[name] = __import__(name).__version__
            except Exception:  # noqa: BLE001 — absent is a fact to record
                versions[name] = None
        return {
            "provider": "hf-local",
            "model": self.model_id,
            "model_revision": self.revision,
            "adapter": self.adapter,
            "loading": self.spec,
            "device": str(self.model.device),
            "cuda_device_name": (torch.cuda.get_device_name(0)
                                 if torch.cuda.is_available() else None),
            "versions": versions,
            "prompt_wrapping": ("tokenizer chat template, single user "
                                "message, no system prompt; prompt string "
                                "identical to run_test.build_prompt"),
        }


def config_fingerprint(meta, conditions, held_out_sha, paradigms_sha):
    """Identity of a measurement. A partial file may only be resumed
    by a run with the identical fingerprint — no mixing base rows with
    adapter rows, quantisations, or edited held-out files."""
    payload = {
        "schema": SCHEMA_VERSION, "meta": meta,
        "conditions": list(conditions), "decoding": asdict(DECODING),
        "held_out_sha256": held_out_sha, "paradigms_sha256": paradigms_sha,
        "prompt_template": run_test.PROMPT_TEMPLATE,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def evaluate(provider, verbs, conditions, paradigms_text, validation,
             fingerprint, partial_path=None, resume_rows=()):
    """Score every (condition, verb) not already in ``resume_rows``.
    A provider exception aborts (partial file preserved): a local OOM
    is systematic, and scoring it as 0 would fabricate a baseline.
    Unparseable model text is a model result and scores 0, as in
    ``run_test.py``."""
    rows = list(resume_rows)
    done = {(r["condition"], r["verb"]) for r in rows}
    for condition in conditions:
        for record in verbs:
            if (condition, record["verb"]) in done:
                print(f"[{condition}] {record['verb']} — resumed, skipped",
                      flush=True)
                continue
            prompt = run_test.build_prompt(record, condition, paradigms_text)
            text = provider.generate(prompt)
            answer, err = run_test.parse_answer(text)
            row = run_test.score_record(record, answer or {})
            row.update({"condition": condition, "parse_error": err,
                        "raw_answer": text, "prompt_chars": len(prompt),
                        "config_fingerprint": fingerprint})
            rows.append(row)
            if partial_path:
                with open(partial_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"[{condition}] {record['verb']} "
                  f"{row['n_correct']}/{row['n_scored']}"
                  + (f" parse_error={err}" if err else ""), flush=True)
    aggregates = {
        c: run_test.aggregate([r for r in rows if r["condition"] == c],
                              validation)
        for c in conditions
    }
    return rows, aggregates


def load_resume(partial_path, fingerprint):
    if not partial_path or not Path(partial_path).exists():
        return []
    rows = [json.loads(l) for l in open(partial_path, encoding="utf-8")
            if l.strip()]
    bad = [r for r in rows if r.get("config_fingerprint") != fingerprint]
    if bad:
        raise RuntimeError(
            f"{partial_path}: {len(bad)}/{len(rows)} rows have a different "
            "config fingerprint (model/adapter/quantisation/decoding/"
            "held-out file changed). Refusing to mix measurements; move "
            "the partial file aside to start clean.")
    return rows


def build_results(meta, conditions, verbs, rows, aggregates, validation,
                  fingerprint, complete):
    return {
        "schema_version": SCHEMA_VERSION,
        "status": ("complete" if complete else
                   "SMOKE/LIMITED — NOT a baseline, do not quote"),
        "timestamp_utc": datetime.now(timezone.utc).strftime(
            "%Y%m%dT%H%M%SZ"),
        **meta,
        "conditions": list(conditions),
        "n_verbs": len(verbs),
        "n_irregular": sum(1 for v in verbs if v["irregular"]),
        "decoding": asdict(DECODING),
        "config_fingerprint": fingerprint,
        "held_out_path": "benchmark/generalisation/held_out_verbs.jsonl",
        "held_out_sha256": sha256_file(run_test.HELD_OUT),
        "paradigms_path": "corpus/collection/conjugation/paradigms.md",
        "paradigms_sha256": sha256_file(run_test.PARADIGMS),
        "prompt_template": run_test.PROMPT_TEMPLATE,
        "predictor_validation": validation,
        "what_this_measures": (
            "Local HF model (base, or base+adapter if 'adapter' is set) "
            "prompted with the paradigms in context on the 47 held-out "
            "verbs, greedy decoding, exact-match scoring identical to "
            "run_test.py. The prompted-Gemini ~39% in "
            "GENERALISATION_TEST.md is NOT this model's baseline. Gold "
            "forms still need native-speaker verification; exact match "
            "undercounts legitimate Derja spelling variants, so read "
            "the per-verb wrong answers before judging a fine-tune."),
        "aggregates": aggregates,
        "per_verb": rows,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--revision", default=None,
                    help="Hub commit SHA; default: resolve and record main")
    ap.add_argument("--adapter", default=None,
                    help="PEFT LoRA adapter directory (omit for base)")
    ap.add_argument("--condition", default="both",
                    choices=[*CONDITIONS, "both"])
    ap.add_argument("--load-in", default="4bit",
                    choices=["4bit", "8bit", "bfloat16", "float16", "float32"],
                    help="default 4bit NF4 = the planned QLoRA base")
    ap.add_argument("--compute-dtype", default="float16",
                    choices=["bfloat16", "float16", "float32"],
                    help="float16 on T4 (no native bf16 tensor cores)")
    ap.add_argument("--device", default="auto")
    ap.add_argument("--output", default=None)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--limit", type=int, default=None,
                    help="smoke only; result labelled NOT a baseline")
    ap.add_argument("--dry-run", action="store_true",
                    help="print config + hashes; no model load, no network")
    args = ap.parse_args(argv)

    if os.environ.get("AUD030_ACCEPTANCE_PATH"):
        raise SystemExit("AUD030_ACCEPTANCE_PATH is set; refusing to run "
                         "anywhere near sealed material.")
    conditions = list(CONDITIONS) if args.condition == "both" else [args.condition]
    verbs = run_test.load_verbs()
    paradigms_text = run_test.load_paradigms()
    held_sha = sha256_file(run_test.HELD_OUT)
    par_sha = sha256_file(run_test.PARADIGMS)

    if args.dry_run:
        print(json.dumps({
            "model": args.model, "revision": args.revision or "(resolved at load)",
            "adapter": adapter_fingerprint(args.adapter),
            "loading": load_spec(args.load_in, args.compute_dtype),
            "conditions": conditions, "decoding": asdict(DECODING),
            "n_verbs": len(verbs),
            "n_irregular": sum(1 for v in verbs if v["irregular"]),
            "held_out_sha256": held_sha, "paradigms_sha256": par_sha,
            "note": "dry run: no model loaded, nothing scored",
        }, indent=2, ensure_ascii=False))
        return 0

    complete = args.limit is None
    if complete and (len(verbs) != EXPECTED_VERBS
                     or sum(1 for v in verbs if v["irregular"]) != EXPECTED_IRREGULAR):
        raise SystemExit(
            f"held-out set is {len(verbs)} verbs / "
            f"{sum(1 for v in verbs if v['irregular'])} irregular, expected "
            f"{EXPECTED_VERBS}/{EXPECTED_IRREGULAR}; refusing to call this "
            "a baseline. Use --limit for a smoke run.")
    if args.limit:
        verbs = verbs[:args.limit]
    if not args.output:
        raise SystemExit("--output is required for a real run")

    validation = run_test.validate_predictor()
    provider = HFLocalProvider(
        model=args.model, revision=args.revision, adapter=args.adapter,
        load_in=args.load_in, compute_dtype=args.compute_dtype,
        device=args.device)
    meta = provider.metadata()
    fingerprint = config_fingerprint(meta, conditions, held_sha, par_sha)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    partial = out.with_suffix(out.suffix + ".partial.jsonl")
    resume_rows = load_resume(partial, fingerprint) if args.resume else []
    if partial.exists() and not args.resume:
        raise SystemExit(f"{partial} exists; pass --resume or move it aside")

    rows, aggregates = evaluate(
        provider, verbs, conditions, paradigms_text, validation,
        fingerprint, partial_path=partial, resume_rows=resume_rows)
    expected = len(verbs) * len(conditions)
    if len(rows) != expected:
        raise SystemExit(f"{len(rows)} rows, expected {expected}; "
                         "not writing a final results file")
    results = build_results(meta, conditions, verbs, rows, aggregates,
                            validation, fingerprint, complete)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    for c in conditions:
        a = aggregates[c]
        print(f"== {c}: per-form {a['per_form']['correct']}/"
              f"{a['per_form']['scored_slots']} | per-verb "
              f"{a['per_verb']['correct']}/{a['per_verb']['verbs']} | "
              f"trap {a['trap']['hits']}/{a['trap']['slots']} | "
              f"trap-provisional {a['trap_provisional']['hits']}/"
              f"{a['trap_provisional']['slots']}")
    print(f"results written to {out} (status: {results['status']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
