# MAGO GPT 🇹🇳

**Intelligence born in Carthage.**

MAGO GPT is Tunisia's own general-purpose AI assistant — named after **Mago**, the Carthaginian scientist and agricultural writer whose 28-volume work was so valued that Rome preserved it after Carthage fell. It is built for exceptional understanding of **Tunisian Derja**, Arabic, French and English, including Arabizi and Arabic/French code-switching.

> **Status (2026-12-07): working locally, NOT production-ready. Do not deploy publicly, do not train on it.**
>
> The latest independent audit (Mission 5, 2026-12-06) returned **FAIL** — on the acceptance criteria, not on the team's honesty: almost every quantitative claim from Missions 3–4 reproduced exactly. The two blocking failures are (1) the model invents confident meanings for Derja expressions it does not know, and (2) the API has no authentication. No public deployment exists and none is authorised. No training run has ever been performed and none is authorised. Total spend to date: **$0**.

## How accurate is it, honestly?

> 96–98% on a sealed, team-reviewed held-out benchmark (not yet validated by a native-speaker panel). On unfamiliar or invented Derja expressions the system currently fails: in an independent test it gave confident invented meanings for 13 of 13 fabricated expressions. It is not suitable for public use.

That wording replaces an earlier claim that no hallucinations had been detected, which Mission 5 proved false and which must not be used anywhere. The earlier Mission 3/4 "hallucination trap" numbers measured refusal of *obvious* fakes, not resistance to realistic fabricated Derja — they are relabelled "obvious-fake refusal" in the record.

## What it does

- Modern conversational UI (original MAGO identity: deep dark theme, Tyrian purple + gold)
- Streaming responses (SSE), markdown + code syntax highlighting
- Copy + regenerate response, server-side conversation history with memory across turns, new conversation
- Arabic RTL auto-direction, language selector: Auto / Derja / العربية / Français / English
- Language detection (Derja / Arabizi / Arabic / French / English) with script routing
- Thresholded retrieval from the MAGO Corpus before answering (silent when irrelevant; `MAGO_RETRIEVAL=0` kill-switch)
- Modular AI providers: `demo` (default, offline), `gemini` (Google AI Studio free tier — primary live provider), `huggingface`, `openai_compatible` (incl. a documented Groq free-tier preset in `.env.example`, config-only/untested)
- Per-IP rate limiting (20/min/IP, env `MAGO_RATE_LIMIT_PER_MIN`, 429 + `Retry-After`)

## Measured results

All numbers below were measured live and re-verified by the independent Mission 5 audit. Nothing here is a target presented as a result.

| Area | Result |
|---|---|
| **Live brain** | Gemini `gemini-3.5-flash-lite` via Google AI Studio free tier, verified live 2026-12-06. HF Inference Providers is no longer free (free accounts get zero inference credits), so HF is the model/dataset hub, not the inference brain. |
| **Mission 3 — original 50** | Keyword scorer 85.4% → **89.6% (43/48)** — the 95% keyword target was **not met**; all 5 remaining keyword failures are human-verified correct answers, and reaching it would have required gaming the scorer, which was declined. Independent v2 judge: 50/50. |
| **Mission 3 — sealed held-out (50 Qs)** | Judge **96.0% (48/50)**, human-reviewed **98.0% (49/50)**. Set was hash-frozen before optimisation and evaluated once. |
| **Mission 4 — benchmark** | **500 questions** = original 150 + 350 new, all second-pass reviewed by a different agent than their author (0 factually wrong expected answers; math re-computed 25/25; code executed). New 350: keyword 85.0%, judge sample 95.9%, human-adjusted 94.5%. |
| **Mission 4 — sealed 60** | Judge **93.3% raw / 96.7% post-correction** (two multi-turn items re-judged with full context; both passed; context-less verdicts retained and labelled). Keyword 96.2%. Sealed set contents are never read by implementers — hash-verified only. |
| **Mission 4 — independent judge** | FreeModel cross-family judge (model labelled `claude-haiku-5.5` by the reseller — identity **unverified**, not a verified Claude score) judged **332/350** expansion items at **90.4% pass**, agreeing with the Gemini judge on **96.1%**. It stopped at 332/500 on a per-key 250,000-token ceiling (HTTP 402); finishing needs the key limit raised to ≥700,000, which only Ahmed can do in the FreeModel dashboard. |
| **Corpus** | **642 authored records** (340 verified factual · 261 authored-example · 24 legacy), 625 in `corpus/knowledge_base.jsonl`; **665 in the true runtime retrieval pool** (KB + 40 seed records the loader adds). 17 needs-review records are held out of retrieval. Target of 1,000 verified records was **not** padded to. |
| **Retrieval** | Threshold 2.0 → 5.0 gave P@2 0.14 → **0.64**, R@2 **0.94**, false-injection 0.81 → **0.25** (labelled set: 48 relevant + 16 irrelevant). Reproduced exactly by Mission 5. |
| **Adversarial suite (43 cases)** | Correct refusal 84.6% (22/26) · injection leak-free 8/8 · consistency 5/5 · contradiction instruction-following 1/4 · overall human-adjusted 79.1%. |
| **Performance** | Demo chat p50 413 ms / p95 689 ms; streams 30/30 complete; 10-way concurrency 10/10; Gemini via API p50 1,552 ms; rate limiter verified live (429 at request #21). |
| **Tests** | API **52 passed** on `mission4`; benchmark + adversarial offline 15 passed, 4 xfailed (not yet mapped to finding IDs — a Mission 6 task). |
| **Cost** | **$0** — free tiers and Ahmed's existing keys only. |

## The failures that block launch

Mission 5 (independent audit, 2026-12-06): **16 findings — 0 CRITICAL, 2 HIGH, 4 MEDIUM, 8 LOW, 2 informational. Verdict: FAIL.**

- **AUD-030 (HIGH) — Derja hallucinations.** On an auditor-held 67-item battery, the model invented confident meanings for **13/13 fabricated Derja expressions (100% false confidence, 0% correct uncertainty)**, while handling genuine common Derja 12/12 correctly. It is an attestation-discrimination failure, not general Derja incompetence: retrieval off changed nothing, and a prompt attestation instruction only moved false confidence 94% → 67%. The base model is the primary locus. One invention assigned a fabricated word a defamatory meaning.
- **AUD-007 (HIGH) — no authentication.** Any unauthenticated client can list, read **and delete** any conversation (reproduced live). No conversation ownership, no quota monitoring. Rate limiting is the only control and is trivially circumvented by IP rotation. **Do not expose this API to the internet.**
- **AUD-028 (MEDIUM)** — 3 verbatim + 2 near-duplicate pairs in the legacy 150-question set (legacy set stays frozen; annotate, don't rewrite).
- **AUD-029 (MEDIUM)** — the Dockerfile omits the corpus, compose gives the API no `GEMINI_API_KEY` (so a container runs the demo stub), and sets a `DATABASE_URL` no code reads. A container does not run the benchmarked system.
- Also open: context window is a plain tail slice, not turn-aligned (AUD-031); mid-stream disconnect can leave a dangling user message (AUD-027); mobile UI has no history/new-conversation controls (AUD-019); Python deps unpinned, no lockfile; language detection misroutes digit-heavy English/French and misses unlisted Derja in Arabic script; privacy/retention posture unchanged (indefinite localStorage, draft-only legal docs); Layer S classifier generalises at 70.8% on fresh items vs 100% on its authored suite.

Full findings, reproduction log, acceptance matrix, security delta and benchmark-integrity report: `~/workspace/mago-reports/mission5/` (the audit documents live outside this repo; the auditor-held test battery is never disclosed to implementers).

## Project history

1. **Milestones 1 + 2 (2026-12-06)** — MVP: FastAPI backend, Next.js UI, 40-record corpus seed, 50-question benchmark. `main` 6c120c5.
2. **Provider correction + Gemini wiring** — HF is not free for inference; live brain is Gemini via AI Studio keys. First live benchmark 41/48 = 85.4%.
3. **First audit + fix sprint** — 25 findings (0 CRITICAL / 7 HIGH / 9 MEDIUM / 9 LOW); conversation memory fixed live (AUD-005); AUD-007 partially fixed (rate limiting only). Verdict: not production-ready.
4. **Mission 3 — reach 95% verified accuracy** — keyword target not met (89.6%), sealed held-out judge 96.0% / human 98.0%, benchmark expanded 50 → 150. `main` e80753d · `dev` 6886a61.
5. **Mission 4 — validation, expansion, production readiness** — benchmark 150 → 500, corpus 24 → 642 authored, retrieval tuned, adversarial suite, independent FreeModel judge (incomplete, see above), deployment prep on paper only. Branch `mission4` 82dff7e (snapshot; local 9e63ddc, trees identical). Report: `MISSION_4_REPORT.md`.
6. **Mission 4A — dataset acquisition & fine-tuning research (research only)** — 199 HF datasets found, 22 audited from primary sources. Licence traps documented: aggregate licences cannot override restrictive upstream subsets (MADAR/QADI inside linagora's set), aggregators can't launder licence-unknown ingredients, repackaged corpora fake volume (~4.8M naive rows is really ~40–55% unique). Usable: Layer A ~278k docs, Layer B ~33.1k pairs, Layer C ~7.1k records. Base model pick: **Qwen3-4B-Instruct-2507 (Apache-2.0)**, QLoRA ~5–7 GB, Kaggle T4×2 free, ~20–35 min/epoch on Layer B. **No dataset bulk-downloaded, no training run, no GPU spend.** Branch `mission4a` 0a48b80 (snapshot; local c1f29c6). Report: `research/mission4a/MISSION_4A_TRAINING_RESEARCH.md`.
7. **Layer S — social Derja (research only, isolated on `mission4a`)** — Reddit, X, Meta and YouTube terms all bar training use; no scraping was performed. Pipeline kept 1,524 records from licensed pre-cleaned corpora; classifier 92.3% on a hand-labelled set. Independent audit: research may continue, **bulk acquisition and all training remain blocked**; remediation (classifier unknown-Arabic handling, PII recall 51.1% → 100% at 92.2% precision, 4-status eligibility register, Organic Act 2004-63 review) is complete on the branch and awaits Ahmed's second audit. Principle: trustworthy Tunisian understanding over dataset size.
8. **Mission 5 — independent audit (2026-12-06)** — verdict **FAIL** (see above). No deployment or training authorised.
9. **Mission 6 (next, not started)** — phased repair per the Mission 6 (v2) master prompt in the project record: 6A trust & security (code-level attestation gate + fresh independent AUD-030 sets + AUD-007 auth), 6B hygiene & integrity, 6C preparation only. Branch `mission6` to be created from `mission4`. Nothing merges without Ahmed's explicit approval naming the merge.

Canonical project record (all phases, blockers, audit commission, Mission 6 prompt): `~/workspace/mago-reports/MAGO_COMPLETE_2.md`. Consolidated dossier of all source reports: `~/workspace/mago-reports/MAGO_ALL_REPORTS.md`.

## Stack

| Layer | Tech |
|---|---|
| Frontend | Next.js 14 (App Router), TypeScript, Tailwind CSS |
| Backend | Python, FastAPI |
| Database | In-memory conversations. PostgreSQL + pgvector **planned** — docker-compose provided, but the API does not read `DATABASE_URL` yet; compose untested. |
| AI | Provider interface; Gemini (AI Studio free tier) live, HF / OpenAI-compatible optional. The HF provider points at the retired `api-inference.huggingface.co` endpoint — liveness unverified. |
| Fine-tuning | QLoRA config + dry-run script (Mission 4A research; no model downloads, no training run) |

## Run it

Backend:
```bash
cd apps/api
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# http://localhost:8000/health
```

Frontend:
```bash
cd apps/web
npm install
npm run dev   # http://localhost:3000
```

Set `GEMINI_API_KEY` (Google AI Studio **free tier**) to use the live Gemini provider — verified live 2026-12-06, see `BUILD_REPORT.md`. Without a key it runs in demo mode with canned responses. Keys never go in files, logs or chat.

Tests:
```bash
cd apps/api && pip install -r requirements-dev.txt && python -m pytest -q
cd ../../benchmark && python evaluate.py
cd ../corpus && python pipeline/clean.py data/seed_examples.jsonl --out /tmp/cleaned.jsonl
```

## Rules that govern this repo

- **Stay free.** No paid services, APIs, GPU or subscriptions without Ahmed's approval.
- **Never fabricate results.** A failing number is reported as a failing number. Implemented / Tested / Verified / Production-ready are different states — never mark a feature complete because code exists.
- **No public deployment without Ahmed's separate authorisation. No training, bulk dataset acquisition or GPU spend without his explicit go.**
- **Sealed sets are sacred:** the Mission 3 held-out (50) and Mission 4 sealed-60 contents are never read by implementers — hash-verified only, never re-run for regression, never trained on.
- **Continuous independent audit:** `AUDIT_REPORT.md` + `AUDIT_LOG.md` are maintained in-repo; CRITICAL/HIGH findings are fixed immediately when safe.
- **Never commit credentials.** Keys live only in secure storage.

See `docs/`, `research/model-evaluation.md`, and `BUILD_REPORT.md` for verified results and limitations. No benchmark result in this repo is fabricated — the demo provider's benchmark score is reported honestly and is low, as expected for a canned-response demo.
