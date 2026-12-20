#!/usr/bin/env python3
"""MAGO bounded pilot QLoRA on the frozen pilot_gates subset. NOT RUN.

Adapted from training/pilot/train.py (branch mission6-training-pilot,
Mission 4A section 8): Qwen/Qwen3-4B-Instruct-2507, 4-bit NF4 double
quantisation, LoRA r=16 alpha=32 dropout 0.05 all-linear, lr 1e-4 cosine,
effective batch 32 (4 x 8), seq 1024, seed 42, gradient checkpointing,
1 pilot epoch (2 epochs was the full run), completion-only loss.

Differences, deliberate: data is the frozen hashed subset (repeat_count
expanded here, deterministically shuffled; validation is never trained on);
the data hash must match MANIFEST.json; precision follows the GPU (bf16 only
if supported, else fp16 — the old script hardcoded bf16, which a Kaggle T4
does not support in hardware); a real run refuses to start without
--explicit-training-approval-confirmed.

RUNTIME STILL TO VERIFY ON KAGGLE: the old package was compile + dry-run
only, on a machine with no GPU or training stack. Its notebook pins
transformers 4.48.3 / trl 0.15.2 / peft 0.14.0 / bitsandbytes 0.45.3 /
torch 2.5.1; whether that pinned set supports Qwen/Qwen3-4B-Instruct-2507
was never tested. TRL SFTTrainer, bitsandbytes, and compatible versions
must be proven in the actual Kaggle image before any run; do not copy those
pins blindly.

--dry-run is stdlib only: validates manifest hashes, schema, repeat
expansion, counts and steps. No model load, no GPU, no network.
"""
import argparse, hashlib, json, math, random, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL_ID = "Qwen/Qwen3-4B-Instruct-2507"
CONFIG = dict(lora_r=16, lora_alpha=32, lora_dropout=0.05,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj",
                    "up_proj", "down_proj"],
    learning_rate=1e-4, lr_scheduler="cosine", per_device_batch=4,
    grad_accum=8, max_seq_len=1024, seed=42, epochs=1, save_steps=50,
    save_total_limit=2, logging_steps=10, optimizer="paged_adamw_8bit",
    quantisation="4-bit NF4, double quantisation", completion_only_loss=True)
FORBIDDEN = {"held_out_verbs.jsonl", "aud030_dev.jsonl",
             "mission4_sealed_questions.jsonl"}

def load(split, manifest, data_dir):
    p = Path(data_dir) / f"{split}.jsonl"
    if p.name in FORBIDDEN or "sealed" in p.parts:
        sys.exit(f"refusing evaluation/sealed file as data: {p}")
    if hashlib.sha256(p.read_bytes()).hexdigest() != manifest["files"][split]["sha256"]:
        sys.exit(f"{p} sha256 does not match frozen MANIFEST.json")
    rows = [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
    for r in rows:
        assert [m["role"] for m in r["messages"]] == ["user", "assistant"]
        assert all(m["content"].strip() for m in r["messages"])
        assert isinstance(r["repeat_count"], int) and r["repeat_count"] >= 1
    assert len(rows) == manifest["counts"][split]["rows"]
    return rows

def expanded(rows):
    out = [r for r in rows for _ in range(r["repeat_count"])]
    random.Random(CONFIG["seed"]).shuffle(out)
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--data-dir", default=str(HERE / "data"))
    ap.add_argument("--manifest", default=str(HERE / "MANIFEST.json"))
    ap.add_argument("--output-dir", default="outputs/mago-pilot-gates")
    ap.add_argument("--model", default=MODEL_ID)
    ap.add_argument("--explicit-training-approval-confirmed", action="store_true",
                    help="Ahmed's separate explicit training approval, gates evidenced")
    args = ap.parse_args()
    manifest = json.loads(Path(args.manifest).read_text())
    train_rows = load("train", manifest, args.data_dir)
    val_rows = load("validation", manifest, args.data_dir)  # hash/schema only
    rows = expanded(train_rows)
    effective_batch = CONFIG["per_device_batch"] * CONFIG["grad_accum"]
    steps = math.ceil(len(rows) / effective_batch) * CONFIG["epochs"]
    print(f"model={args.model} config={json.dumps(CONFIG, sort_keys=True)}")
    print(f"train unique={len(train_rows)} effective={len(rows)} "
          f"by_tier_effective={dict(sorted(Counter(r['tier'] for r in rows).items()))}")
    print(f"validation={len(val_rows)} (never trained on, no checkpoint selection)")
    print(f"optimizer_steps={steps} effective_batch={effective_batch} "
          f"max_words={max(len((r['messages'][0]['content']+' '+r['messages'][1]['content']).split()) for r in train_rows)}")
    print("TRL SFTTrainer runtime and Qwen3-compatible versions: still to verify on Kaggle")
    if args.dry_run:
        print("DRY RUN PASS: hashes/schema/counts/steps valid. No model loaded, "
              "no GPU, no training.")
        return
    if not args.explicit_training_approval_confirmed:
        sys.exit("refusing: training needs Ahmed's separate explicit approval "
                 "once gates are evidenced (see EVALUATION_PROTOCOL.md)")
    train(args, rows)

def train(args, rows):
    import torch
    from datasets import Dataset
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from trl import SFTConfig, SFTTrainer

    bf16 = torch.cuda.is_bf16_supported()
    dtype = torch.bfloat16 if bf16 else torch.float16
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    def to_prompt_completion(r):
        return {"prompt": tokenizer.apply_chat_template(
                    [r["messages"][0]], tokenize=False, add_generation_prompt=True),
                "completion": r["messages"][1]["content"] + tokenizer.eos_token}
    model = AutoModelForCausalLM.from_pretrained(args.model, device_map="auto",
        quantization_config=BitsAndBytesConfig(load_in_4bit=True,
            bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=dtype))
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    model = get_peft_model(model, LoraConfig(r=CONFIG["lora_r"],
        lora_alpha=CONFIG["lora_alpha"], lora_dropout=CONFIG["lora_dropout"],
        target_modules=CONFIG["target_modules"], bias="none", task_type="CAUSAL_LM"))
    model.print_trainable_parameters()
    trainer = SFTTrainer(model=model, processing_class=tokenizer,
        train_dataset=Dataset.from_list([to_prompt_completion(r) for r in rows]),
        args=SFTConfig(output_dir=args.output_dir,
            per_device_train_batch_size=CONFIG["per_device_batch"],
            gradient_accumulation_steps=CONFIG["grad_accum"],
            learning_rate=CONFIG["learning_rate"],
            lr_scheduler_type=CONFIG["lr_scheduler"],
            num_train_epochs=CONFIG["epochs"], max_length=CONFIG["max_seq_len"],
            seed=CONFIG["seed"], gradient_checkpointing=True, bf16=bf16,
            fp16=not bf16, optim=CONFIG["optimizer"],
            logging_steps=CONFIG["logging_steps"], save_steps=CONFIG["save_steps"],
            save_total_limit=CONFIG["save_total_limit"],
            completion_only_loss=True, report_to=[]))
    trainer.train()
    trainer.save_model(args.output_dir)  # final checkpoint only is scored
    tokenizer.save_pretrained(args.output_dir)

if __name__ == "__main__":
    main()
