#!/usr/bin/env python3
import json,re,hashlib
from pathlib import Path
H=Path(__file__).parent; m=json.load(open(H/'MANIFEST.json')); sets={}
PII=[re.compile(r'\b[\w.+-]+@[\w-]+\.[\w.-]+\b'),re.compile(r'(?<!\d)(?:\+?216[\s.-]?)?[234579]\d{7}(?!\d)')]
for n in ('train','validation'):
 p=H/m['files'][n]['path']; assert hashlib.sha256(p.read_bytes()).hexdigest()==m['files'][n]['sha256']
 sets[n]=[json.loads(x) for x in p.read_text().splitlines()]
allr=sets['train']+sets['validation']; assert len(allr)==m['counts']['total']
assert len({r['id'] for r in allr})==len(allr); assert len({r['content_sha256'] for r in allr})==len(allr)
assert not ({r['content_sha256'] for r in sets['train']} & {r['content_sha256'] for r in sets['validation']})
for r in allr:
 assert [x['role'] for x in r['messages']]==['user','assistant'] and all(x['content'].strip() for x in r['messages'])
 assert r['licence'] and r['attribution'] and r['source'] and r['tier']
 t=re.sub(r'https?://\S+','',r['messages'][0]['content']+' '+r['messages'][1]['content'])
 assert not any(p.search(t) for p in PII),r['id']
print(f"PASS {len(allr)} rows train={len(sets['train'])} validation={len(sets['validation'])} schema/licence/PII/dedup/split/hash")
