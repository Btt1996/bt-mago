<p align="center"><img src="https://raw.githubusercontent.com/Btt1996/bt-design/main/assets/icons/mago-gpt-fluid-85-15-1024.png" alt="BT MAGO icon" width="128" /></p>

![BT MAGO — Intelligence born in Carthage](docs/images/mago-brand-hero.jpg)

<div align="center">

# BT MAGO

**Morphology-Aware, Attestation-Gated Generative Orchestrator**

*BT MAGO (formerly MAGO GPT) — Derja-first language intelligence (Derja, Arabic, French, English). Intelligence born in Carthage.*

**Tunisian Derja, measured honestly.**

An open-source research prototype for the language people in Tunisia actually
use every day — in Arabic script, Arabizi, and the Arabic/French
code-switching in between.

[![License: MIT](https://img.shields.io/badge/license-MIT-66023C.svg)](LICENSE)
[![Status: research prototype](https://img.shields.io/badge/status-research%20prototype-B08D57.svg)](#current-status)

[Current status](#current-status) ·
[Evidence](#evidence-including-the-failure) ·
[Quick start](#quick-start-main) ·
[Architecture](#architecture) ·
[Contributing](#contributing)

</div>

---

BT MAGO is named after **Mago**, the Carthaginian agricultural writer whose work
Rome chose to preserve after Carthage fell. The project asks a practical
question: can a small, open, carefully audited system understand Tunisian
Derja without pretending to know words it has never seen?

That second half matters. A useful Derja assistant needs more than fluent
answers. It needs cited language evidence, benchmarks that can expose false
confidence, and the discipline to say *“I don't know”* when an expression is
not attested.

> [!IMPORTANT]
> **BT MAGO is early research software, not a production service or an accepted
> public beta.** It is not widely used, has not been validated by a
> native-speaker panel, and should not be relied on for public use yet.

## Current status

There are two public states of the project. Keeping them separate is part of
the honesty of this repository.

|  | `main` | [`mission6-frontend-team`](https://github.com/Btt1996/bt-mago/tree/mission6-frontend-team) |
|---|---|---|
| **Purpose** | The original, simple MVP | The active trust, security, and frontend branch |
| **Application** | Next.js chat UI and FastAPI API; streaming, RTL, history, provider interface | Board-v2 interface, mobile navigation, anonymous sessions, conversation ownership, SQLite persistence, and quotas |
| **Language work** | 40-record authored seed, knowledge base, retrieval, and 150-question benchmark | Attestation gate with 277 cited entries, expanded corpus work, stricter AUD-030 scoring, and a native-review checklist |
| **Safety** | Local development only; in-memory conversations and no real authentication | Session and ownership code is present, but acceptance and production proof are still pending |
| **Checks** | API tests and recorded benchmark runs | [Docker proof workflow](https://github.com/Btt1996/bt-mago/blob/mission6-frontend-team/.github/workflows/docker-proof.yml), API tests, one-origin smoke test, restart persistence, and backup/restore checks |

The active branch has **not** been merged into `main`. Its Docker proof passed
in [GitHub Actions run 49056706809](https://github.com/Btt1996/bt-mago/actions/runs/49056706809),
and the branch includes the Next.js 14.2.35 security update. Those are
engineering checks, not proof that the language system is ready for launch.

## Why Tunisian Derja?

Derja is not simply Modern Standard Arabic with a few local words. It has its
own vocabulary, grammar, regional variation, spelling habits, and frequent
movement between Arabic, French, and Latin-script Arabizi.

Low-resource language work therefore has two linked problems:

1. **Coverage** — collecting useful language material with clear provenance
   and licences.
2. **Trust** — proving that the system can distinguish a real expression
   from a plausible invention.

BT MAGO works on both, but trust comes first. Dataset size does not excuse
confident hallucination.

## Evidence, including the failure

The recorded model runs below used Gemini `gemini-3.5-flash-lite` through the
Google AI Studio free tier on 2026-12-06. They are project measurements, not
an independent leaderboard.

| Measurement | Result | How to read it |
|---|---:|---|
| Original 50 questions, keyword scorer | **89.6%** (43/48 auto-scored) | The 95% keyword target was not met |
| Expanded 150 questions, keyword scorer | **86.5%** (128/148 auto-scored) | Keyword scoring is useful, but narrow |
| Sealed held-out set, judge | **96.0%** | Team-reviewed process; no native-speaker panel |
| Same sealed set, human-reviewed | **98.0%** | A small held-out result, not a general accuracy claim |
| Offline demo provider | **29.2%** | A canned-response baseline, not a model |

Then the independent Mission 5 audit found the problem those scores missed:

> [!WARNING]
> **Audit verdict: FAIL.** The audited system gave confident invented
> meanings for **13 of 13 fabricated Derja expressions**. It handled the
> genuine common expressions in that test, but it could not reliably tell
> real Derja from realistic invention. The audited API also lacked real
> authentication and conversation ownership.

That failure changed the project. On the active branch, explicit lexical
questions can pass through a deterministic
[attestation gate](https://github.com/Btt1996/bt-mago/blob/mission6-frontend-team/corpus/ATTESTATION_GATE.md):
277 entries with cited external evidence — 273 Derja and 4 attested as
not Derja — covering 87 of a referenced top-100 list by exact match. Its
public regression report records 383/383 checks passing.

This is progress, not acceptance. Native-speaker review is complete: 419/419 judged (239 words + 180 verbs), although implicit and multi-turn lexical questions remain difficult, and a
fresh acceptance process still has to be completed before any public-use
claim.

See the [benchmark](benchmark/README.md), [audit report](AUDIT_REPORT.md),
[audit log](AUDIT_LOG.md), and [build report](BUILD_REPORT.md) for the
underlying record.

## What exists publicly

- A streaming Next.js and FastAPI chat application
- Arabic RTL support and Derja, Arabic, French, and English language choices
- An offline demo provider and a modular provider interface
- Thresholded retrieval over the public corpus and knowledge base
- Benchmark questions, evaluators, results, and audit documents
- Corpus schema, provenance rules, and a cleaning pipeline
- On the active branch: the attestation gate, cited lexicon, anonymous
  sessions, SQLite persistence, Docker proof, and mobile smoke reports
- LoRA/QLoRA scaffolding and research notes — **no trained BT MAGO model is
  claimed here**

![BT MAGO in its Tyrian purple and antique gold identity](docs/images/mago-features-alt.jpg)

## Quick start (`main`)

The demo provider needs no API key. Run the API and web app in two terminals.

**Terminal 1 — API**

```bash
cd apps/api
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Terminal 2 — web**

```bash
cd apps/web
npm install
npm run dev
```

Open <http://localhost:3000>. The API health endpoint is
<http://localhost:8000/health>.

To try the recorded live-provider path, copy [`.env.example`](.env.example),
set your own `GEMINI_API_KEY`, and keep the real key out of Git. Other provider
settings in that file include configuration that has not all been tested.

> [!CAUTION]
> Keep `main` local. It is the older MVP, uses in-memory conversations, and
> does not provide the active branch's session and ownership protections.

### Checks

```bash
cd apps/api && python -m pytest -q
cd ../../benchmark && python evaluate.py
cd ../corpus && python pipeline/clean.py data/seed_examples.jsonl --out /tmp/cleaned.jsonl
```

## Architecture

```text
Browser
  │
  ▼
Next.js web app ── JSON / SSE ──► FastAPI API
                                      │
                                      ├── language detection
                                      ├── thresholded corpus retrieval
                                      ├── provider interface
                                      │     ├── offline demo
                                      │     ├── Gemini
                                      │     └── other configured providers
                                      └── benchmark and audit tooling
```

On `mission6-frontend-team`, explicit Derja lexical questions can be answered
deterministically by the attestation gate before a model provider is called,
and conversations are owned by anonymous server-issued sessions in SQLite.

More detail is in [docs/architecture.md](docs/architecture.md) and the active
branch's [gate integration](https://github.com/Btt1996/bt-mago/blob/mission6-frontend-team/docs/GATE_INTEGRATION_REPORT.md)
and [session reports](https://github.com/Btt1996/bt-mago/blob/mission6-frontend-team/docs/AUD007_REPORT.md).

## Repository guide

| Path | What is there |
|---|---|
| [`apps/api`](apps/api) | FastAPI service, providers, retrieval, and tests |
| [`apps/web`](apps/web) | Next.js interface |
| [`benchmark`](benchmark) | Questions, evaluators, methodology, and results |
| [`corpus`](corpus) | Seed data, knowledge base, schema, and cleaning pipeline |
| [`docs`](docs) | Architecture, roadmap, model strategy, and project images |
| [`research`](research) | Model-evaluation notes |
| [`training`](training) | Dry-run LoRA/QLoRA scaffolding, not a trained release |

## Roadmap

1. Complete native review of the cited lexicon growth entries.
2. Run a fresh, clean-author acceptance process for false confidence,
   uncertainty, genuine Derja, and non-Derja regression.
3. Re-audit the gate, scorer, sessions, and deployment topology.
4. Prove the active branch on real devices and with a live provider.
5. Merge only after the evidence supports it.
6. Consider a limited public beta only after acceptance, privacy, security,
   and operational checks pass.

No launch date is promised. The gate decides, not the calendar.

## Contributing

Useful contributions include:

- cited Tunisian Derja expressions with retrievable sources
- native-speaker corrections that identify region and register
- benchmark questions that test uncertainty as well as knowledge
- reproducible bug reports, security review, and accessibility fixes
- licence and provenance review for language resources

Please do not submit scraped private conversations, unlicensed text, invented
examples presented as evidence, or benchmark answers designed to inflate a
score. A smaller cited record is worth more than a larger doubtful one.

BT MAGO is maintained by **Ahmed Taboubi**
([@Btt1996](https://github.com/Btt1996)), an independent AI researcher and
data scientist in Tunisia.

## Licence and data

The code is available under the [MIT License](LICENSE).

That licence does not automatically relicense third-party or
third-party-derived language material. The active branch's
[DATA_NOTICE.md](https://github.com/Btt1996/bt-mago/blob/mission6-frontend-team/DATA_NOTICE.md)
explains the distinction, including attribution and share-alike duties for
Wiktionary-derived records. Check the provenance of a record before reusing
it.

---

<div align="center">

**Intelligence born in Carthage. Evidence before confidence.**

</div>
