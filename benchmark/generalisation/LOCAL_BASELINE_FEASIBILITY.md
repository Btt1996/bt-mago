# Local Qwen baseline — feasibility, status, and the prepared Kaggle job

**Status 2026-12-13: harness built and mock-tested; the real base
baseline is NOT RUN. No Qwen number exists yet.** The ~39% per-form in
`GENERALISATION_TEST.md` is prompted **Gemini** and must never be
presented as the Qwen baseline. No training, deployment, public claim
or sealed material is involved in any of this.

## What was imported, and what was not

The generalisation harness did not exist on this branch
(`mission6-pilot-gates-harness`, off `1f1579d`). Imported verbatim from
`mission6-training-pilot` (`e977346`): `run_test.py`,
`held_out_verbs.jsonl` (47 verbs, 13 irregular) + the three batch files
and `merge_batches.py`, `check_held_out.py`, `GENERALISATION_TEST.md`,
`README.md`.

**Excluded deliberately:** `results/gemini-3.5-flash-lite_*.json*` (3
files). Rationale: they are Gemini runs; leaving them out of the branch
that will hold the Qwen baseline removes the easiest mislabelling
accident. Nothing is lost — they remain on `mission6-training-pilot`,
and their numbers are already reported, correctly labelled, in
`GENERALISATION_TEST.md`. The training pilot package
(`training/pilot/`) was read for its QLoRA settings but not imported;
this lane is evaluation plumbing only.

Verified after import: `run_test.py --self-test` passes (94 prompts,
gold-as-answer 100%, trap 0/26, regular-as-answer trap 26/26);
`check_held_out.py` exits 0 — 47 verbs, **0 Tier-1 collisions** with
the teaching tables, 45 Tier-2 bare-headword audit overlaps (recorded,
not a leak; see `README.md`).

## The local provider (`run_local.py`)

Reuses `run_test.py` verbatim for the measurement — `build_prompt`
(same template, same paradigms, both conditions: `pattern-given` and
`lemma-only`), `parse_answer`, `score_record`, `aggregate`,
`validate_predictor` — so per-form, per-verb, per-class, per-evidence,
irregular-vs-regular, headline trap rate (26 validated slots) and
provisional trap rate (50 slots) are the identical metrics. The only
model-specific step is transport: the identical prompt string goes
through the tokenizer's chat template as a single user message, no
system prompt (Qwen3-Instruct is a chat model; the planned adapter
trains through that template). Recorded in every results file.

Frozen decoding, not exposed as CLI flags: greedy (`do_sample=False`,
temperature 0.0, 1 beam), seed 42, batch size 1,
`max_new_tokens=2048` (same cap as the Gemini path). Optional PEFT
adapter via `--adapter` (weights file hashed; an adapter directory
without weights is refused rather than silently scoring the base).
Hub revision is resolved to the exact commit SHA and recorded.
Results JSON carries model/revision/adapter hash/quantisation/decoding,
held-out and paradigms sha256, prompt template, library versions,
device, predictor validation, aggregates and per-verb rows with raw
answers. A provider exception aborts instead of scoring a fake 0;
`--resume` reuses a partial file only if its config fingerprint
(model, adapter, quantisation, decoding, file hashes, versions)
matches exactly. `--limit` runs are labelled `NOT a baseline`. The
script refuses to run with `AUD030_ACCEPTANCE_PATH` set, and refuses a
"complete" run if the set is not 47 verbs / 13 irregular.

Heavy imports are lazy. `test_run_local.py`: **15 stdlib unittest tests,
all passing**, mock provider only — byte-identical prompts in both
conditions, perfect mock = 100% (882 slots/condition, trap 0/26),
regular-prediction mock hits every trap slot, unparseable = 0,
exception aborts, resume/fingerprint, adapter hashing, metadata,
dry-run CLI, sealed-env refusal, lazy imports.

**Honest limit:** torch, transformers, peft, accelerate, bitsandbytes,
httpx and pytest are **not installed** in the build VM (checked
2026-12-13). The HF load/generate path has therefore never executed.
It is conventional transformers/PEFT code, but "conventional" is not
"tested" — the Kaggle smoke cell exists to catch it before the full run.

## Why the real baseline cannot run in this VM (measured)

Snapshot 2026-12-13T06:47:39Z, measured directly, not assumed:

| Resource | Measured |
|---|---|
| RAM total | 8,386,400,256 B = **7.8 GiB** |
| RAM available | 766,611,456 B = **731 MiB** (7.1 GiB used; shared VM, other work running) |
| Swap | 1.0 GiB total, 768 MiB free |
| CPUs | 4 (AMD EPYC) |
| GPU | **none** — `nvidia-smi` not found, no `/dev/nvidia*` |
| Disk | 90 GB free on the home volume (`/tmp` is a 512 MB tmpfs) |
| Python stack | 3.12.3; no torch/transformers/peft/accelerate/bitsandbytes |

`Qwen/Qwen3-4B-Instruct-2507` is 4.0B parameters (official model card,
https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/main/README.md;
4,022,468,096 by safetensors metadata reported elsewhere). bf16 weights
alone are therefore ~8.04 GB = **7.49 GiB — 96% of total RAM and ten
times what is available**, before Python, torch, tokenizer, KV cache
or activations. Even an empty VM could not hold it. 4-bit weights are
~2.0 GB raw before scales/overhead, still ~3× available RAM, and
bitsandbytes NF4 is a CUDA path — there is no GPU here. A GGUF CPU
quant would be a different quantisation from the planned QLoRA system
and would not be a comparable baseline; disk-offload CPU inference for
94 prompts in a shared 731-MiB-available VM is a thrash/OOM stunt, not
a measurement. **Verdict: not genuinely feasible here. The 4B model was
not downloaded.**

## The prepared job (NOT RUN)

`kaggle_qwen_baseline.ipynb` — free Kaggle T4, private dataset snapshot
of this branch, internet on only for the ungated HF model download, no
token/key anywhere. It checks the GPU, installs pinned-ish
transformers/peft/accelerate/bitsandbytes (never reinstalls Kaggle's
torch), verifies the held-out/paradigms hashes, runs the self-test,
mock tests and Tier-1 check, does a 1-verb smoke, then the full run.
The one command at its centre, identical for base and (plus
`--adapter`) adapter:

```bash
python3 benchmark/generalisation/run_local.py --condition both \
  --model Qwen/Qwen3-4B-Instruct-2507 \
  --load-in 4bit --compute-dtype float16 \
  --output /kaggle/working/qwen3-4b-instruct-2507-base-baseline.json
```

Precision choice, stated plainly: **4-bit NF4 + double quantisation,
float16 compute** — the same quantised base the QLoRA adapter is
planned to sit on, and float16 because a T4 has no native bf16 tensor
cores. So the frozen baseline measures the quantised system, not pure
bf16 Qwen; base-vs-adapter stays like-for-like only if the adapter is
scored with the identical settings. `--load-in bfloat16` exists for a
future bf16-capable GPU, as a separate, separately-labelled measurement.

Expected hashes at preparation time (the notebook asserts them):
held-out `f39a7dcbf47566b3fce85189a1d70427d3fd465289d13e49c8b5f8b6cd16b7ff`,
paradigms `2b1c58060682878a5df6f728bff7b637797f43228f46b7c6d2420e808c6ba717`.

## Kaggle access — records only, and Ahmed's step

Checked from Muse's records only; no login was attempted. The records
do **not** show a confirmed usable phone-verified account: a phone
verification attempt failed with "Phone number already used" (the
number is tied to a different, older Kaggle account; Kaggle allows one
account per person and emailed instructions to that existing account),
two recorded accounts are not phone-verified, and a third is untested
with stale saved passwords. GPU and internet stay locked until the
verified account is the one signed in. (Account names are kept out of
this repo file; they are in Muse's records for Ahmed.)

Ahmed's exact step: sign in himself to the older account his phone
number is already tied to (follow Kaggle's emailed instructions, reset
the password himself if stale), confirm GPU + internet are unlocked and
check the week's free GPU quota. Do not verify a second number or make
another account. Until that is confirmed, "confirm usable free
Kaggle/GPU access" (gate 4 of the gated hybrid) is **open**, and this
baseline cannot run.

## Gaps, named

- **No Qwen baseline number exists.** Harness + prepared job only.
- **HF load path unexecuted** (no stack in the VM); first real proof is
  the Kaggle smoke cell.
- **XPT not brought in.** The recommendation's independent audit of
  evaluation design (pre-training and pre-claim) has not happened; only
  Ahmed can bring XPT in, and until he does that gap stays open.
- **Native verification of the held-out gold forms is still pending**
  (`README.md` rule 5, `GENERALISATION_TEST.md` limits: 41 Wiktionary
  tables + 6 pattern-derived, no native speaker has checked the
  transcriptions). A baseline can be measured now, but a fine-tune must
  not be finally judged on unverified gold; exact match also
  undercounts legitimate spelling variants.
- Greedy GPU decoding is not bitwise-guaranteed across hardware or
  library versions; the results file records both so a drifted rerun is
  visible rather than silent.
- Training remains unauthorised: Ahmed's 2026-12-13 approval covers the
  gated hybrid starting with evaluation plumbing, not the training run.
