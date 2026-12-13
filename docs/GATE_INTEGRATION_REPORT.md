# MAGO attestation-gate integration report — 2026-12-11

Local branch `mission6-gate-integration`, from `8933210`. No deployment,
push, merge, training, acceptance-set work, or sealed-material access.

## Behaviour

Explicit single-turn lexical questions/claims are extracted deterministically
(common English, French, Arabic-script and Arabizi meaning, translation,
identity and claimed-meaning shapes, including quoted expressions and
premise attacks). With Tunisian/Derja context the provider is never called:
cited entries return accepted English glosses and sources; unique skeleton
matches are labelled spelling variants; collisions ask for disambiguation;
attested-not-Derja is named by register; unattested expressions receive
uncertainty (absence is not presented as proof); ambiguous requests ask for
the exact expression; a missing/corrupt lexicon fails closed. Without Derja
context only exact unambiguous hits are intercepted, scoped to this lexicon;
ordinary and general lexical chat use the provider. Chat/SSE contracts and
history shape are preserved. Docker now builds from the repo root and copies
the same gate, lexicon and retrieval corpus; Docker was not executed, but the
packaged layout was simulated successfully.

Limits: not universal NLP. Implicit/multi-turn references, unusual
code-switching and free-form lexical requests may reach the provider. Fenced
code bypasses. The 277-entry lexicon remains non-native-validated; an empty
239-entry native checklist is in `corpus/NATIVE_REVIEW_GROWTH.md`.

## External model calls (advice only, never evidence)

Only a sanitized interface/design summary was sent: no repo code, credentials,
sealed material, private data, lexicon or corpus.

- SandBase `deepseek/deepseek-v4.1-flash` (gateway label unverified): model
  list read, then 2 chat calls. The first returned empty content because
  reasoning consumed its 1,400-token cap (502 prompt / 1,400 completion);
  the one repair call succeeded (517 prompt / 4,583 completion). Total
  1,019 input + 5,983 output tokens. Estimated cost at the connector doc's
  undiscounted $0.30/$1.20 per million: about US$0.0075 (about half at the
  listed discount); not bill-verified, under the US$0.10 cap.
- FreeModel-2 was used because the first FreeModel key had hit its ceiling.
  Its live list did not contain GLM, so the non-DeepSeek label
  `claude-haiku-5.5` (unverified reseller label) was attempted once. It
  returned HTTP 402, free tokens exhausted, so no review was obtained and no
  further external calls or substitutions were made.

Accepted from SandBase critique: scope absence/not-Derja claims to this
lexicon; exact-only interception without Derja context; candidate lists for
exact/skeleton collisions instead of first-match; bounded extraction and
fenced-code bypass; labelled English glosses; SSE/history parity tests;
fail-closed lexicon errors. Not adopted: treating the operator-configured
corpus environment path as user-controlled traversal input, and adding raw
expression logging. Context is still offered as a possible help after a
direct uncertainty reply, never as a demand for proof.

## Verification

- API integration tests: 38 passed.
- Full API suite: 90 passed.
- Gate regression: 383/383 passed.
- Gate unit tests: 23 passed.
- Packaged `/app/app` + `/app/corpus` layout simulation: passed.
- No configured Python lint/type check was found.

## Still open

AUD-007 was not bundled in. The exact next decision is the identity/session
model (provider or first-party accounts), then conversation ownership checks
on every conversation endpoint, persistent/shared storage, per-user quotas
and budget alarms; current per-IP in-memory rate limiting is not auth.
Ahmed still decides fresh ACCEPTANCE-2 versus keeping the set and supplies
the passphrase securely; native-speaker review, merge/push/deployment and
training also remain his decisions.
