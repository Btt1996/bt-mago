#!/usr/bin/env python3
"""Merge the six verb-conjugation batch outputs into tables.jsonl and
dispositions.jsonl, with coordinator adjustments (see MERGE_NOTES in
CONJUGATION_NOTES.md). Deterministic and re-runnable; prints a
verification report and exits non-zero on any failure.

Adjustments applied (coordinator, 2026-12-09):
  1. Drop batch-1 jbed (candidate_id cand-0365-lemma): duplicate of the
     batch-2 record for cand-0425; forms verified identical.
  2. Drop batch-3 raSS (cand-0527): duplicate of batch-1 rass
     (cand-0374-lemma); forms verified identical modulo the S/s
     spelling. Keep the rass record, re-keyed to cand-0527 (the direct
     candidate), with the batch-3 notes merged in.
  3. Demote zraq (cand-0554) from tables to an UNCERTAIN disposition:
     the lemma rests on a garbled Peace Corps OCR line and its present
     stem vowel is unattested in any cited Tunisian source.
  4. Downgrade qawwed (cand-0802) full -> pattern-only: its Wiktionary
     table was read from a web-search snippet, not a direct page read.
  5. Downgrade danna (cand-0504) full -> pattern-only: its Tunisian
     attribution is inferred from a Group V1 Tunisian-template table;
     the dialect-section header was not visible and the entry is
     labelled '(regional)'.
"""
import json, sys, collections

BASE = 'corpus/collection/conjugation'
INPUTS = {}
for b in range(1, 7):
    for r in json.load(open(f'{BASE}/batches/batch-{b}.json')):
        INPUTS[r['id']] = b

screen = {json.loads(l)['id']: json.loads(l)
          for l in open('corpus/collection/screening.jsonl')}

existing = [json.loads(l) for l in open(f'{BASE}/tables.jsonl')]

outs, disps = [], []
for b in range(1, 7):
    for line in open(f'{BASE}/batches/batch-{b}.out.jsonl'):
        r = json.loads(line)
        r.pop('_batch', None)
        outs.append(r)
    for line in open(f'{BASE}/batches/batch-{b}.dispositions.jsonl'):
        r = json.loads(line)
        r.pop('_batch', None)
        disps.append(r)

# 1. Drop duplicate jbed (batch-1 extra-lemma copy; keep batch-2 cand-0425).
outs = [r for r in outs if r['candidate_id'] != 'cand-0365-lemma']

# 2. Merge the two rss records: keep batch-1 'rass', re-key to cand-0527.
rass = next(r for r in outs if r['candidate_id'] == 'cand-0374-lemma')
rass['candidate_id'] = 'cand-0527'
rass['notes'] += (" Also the direct candidate for this verb (cand-0527); "
                  "its screening verdict was MSA ('to pack tightly or pave'), "
                  "but the full Tunisian CVCC table attests Tunisian use. "
                  "The same page lists a causative rasses (Form II).")
outs = [r for r in outs if r['candidate_id'] != 'cand-0527' or r is rass]
# (the line above drops the batch-3 raSS record, which also had cand-0527)

# 3. Demote zraq to an uncertain disposition.
zraq = next(r for r in outs if r['candidate_id'] == 'cand-0554')
outs = [r for r in outs if r['candidate_id'] != 'cand-0554']
zraq_forms = next(json.loads(l) for l in
                 open('corpus/collection/candidates.jsonl')
                 if json.loads(l)['id'] == 'cand-0554')['forms']
disps.append({
    'candidate_id': 'cand-0554',
    'forms': zraq_forms,
    'disposition': 'uncertain',
    'target_lemma': None,
    'reason': ('Lemma rests on a garbled Peace Corps ED183017 OCR line; '
               'present stem vowel unattested in any cited Tunisian source; '
               'Form II reading (zarraq) cannot be fully excluded. '
               'Past + imperative forms from the batch work are kept in '
               'batches/batch-3.out.jsonl for reference, not admitted.'),
    'screening_verdict': screen['cand-0554']['verdict'],
})

# 4. Downgrade qawwed (snippet read, not a direct page read).
qawwed = next(r for r in outs if r['candidate_id'] == 'cand-0802')
qawwed['coverage'] = 'pattern-only'
qawwed['notes'] += (' [Coordinator downgrade: the Wiktionary table was read '
                    'from a web-search snippet, not a direct page read — '
                    'confirm by opening the page before treating as full.]')

# 5. Downgrade danna (Tunisian attribution inferred, not shown).
danna = next(r for r in outs if r['candidate_id'] == 'cand-0504')
danna['coverage'] = 'pattern-only'
danna['notes'] += (' [Coordinator downgrade: Tunisian attribution is inferred '
                   'from the Group V1 Tunisian-template table; the '
                   'dialect-section header was not visible in the fetched '
                   'text and the entry is labelled "(regional)" — '
                   'native-speaker confirmation needed.]')

# Idempotency guard: skip any batch record already present in the
# baseline tables (by candidate_id or Arabic form), so re-running this
# script never double-appends.
_existing_ids = {r.get('candidate_id') for r in existing}
_existing_ar = {r['forms'].get('arabic') for r in existing}
outs = [r for r in outs
        if r['candidate_id'] not in _existing_ids
        and r['forms'].get('arabic') not in _existing_ar]

# --- write merged files ---
new_tables = sorted(outs, key=lambda r: r['verb'])
with open(f'{BASE}/tables.jsonl', 'w') as f:
    for r in existing + new_tables:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')

merged_disps = sorted(disps, key=lambda r: r['candidate_id'])
with open(f'{BASE}/dispositions.jsonl', 'w') as f:
    for r in merged_disps:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')

# --- verification ---
errors = []
tables = [json.loads(l) for l in open(f'{BASE}/tables.jsonl')]
all_disps = [json.loads(l) for l in open(f'{BASE}/dispositions.jsonl')]

covered = collections.Counter()
for r in tables:
    if r.get('candidate_id') in INPUTS:
        covered[r['candidate_id']] += 1
for r in all_disps:
    covered[r['candidate_id']] += 1
missing = [cid for cid in INPUTS if covered[cid] == 0]
extra = [cid for cid in covered if cid not in INPUTS]
dups = [cid for cid, c in covered.items() if c > 1]
if missing:
    errors.append(f'missing candidates: {missing}')
if extra:
    errors.append(f'extra candidate ids: {extra}')
if dups:
    errors.append(f'double-covered candidates: {dups}')

lemmas = collections.Counter(r['verb'].lower() for r in tables)
dup_lemmas = {k: v for k, v in lemmas.items() if v > 1}
if dup_lemmas:
    errors.append(f'duplicate lemmas: {dup_lemmas}')
arabic = collections.Counter(r['forms'].get('arabic') for r in tables)
dup_ar = {k: v for k, v in arabic.items() if v > 1}
if dup_ar:
    errors.append(f'duplicate arabic forms: {dup_ar}')

nulls = sum(1 for r in tables for t in ('past', 'present', 'imperative')
            for v in r[t].values() if v is None)

print(f'tables.jsonl: {len(tables)} records '
      f'(existing {len(existing)} + new {len(new_tables)})')
print(f'  coverage: {dict(collections.Counter(r["coverage"] for r in tables))}')
print(f'  classes: {dict(collections.Counter(r["class"] for r in tables))}')
print(f'  null slots: {nulls}')
print(f'dispositions.jsonl: {len(all_disps)} records '
      f'{dict(collections.Counter(r["disposition"] for r in all_disps))}')
print(f'input candidates covered exactly once: '
      f'{len(INPUTS) - len(missing) - len(dups)}/{len(INPUTS)}')
if errors:
    print('ERRORS:')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('VERIFICATION PASSED')
