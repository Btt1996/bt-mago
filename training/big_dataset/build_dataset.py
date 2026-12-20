#!/usr/bin/env python3
"""Build MAGO big clean dataset from pinned, licence-audited local inputs.
No training/network. Raw downloads are obtained separately at pinned revisions
recorded in SOURCES.md. Never reads sealed acceptance material.
"""
import csv, hashlib, json, re, subprocess, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
import pyarrow.parquet as pq

ROOT=Path(__file__).resolve().parents[2]; HERE=Path(__file__).resolve().parent
RAW=HERE/'raw'; DATA=HERE/'data'; DATA.mkdir(exist_ok=True)
rejections=Counter(); inputs=Counter()
PII=[re.compile(r'\b[\w.+-]+@[\w-]+\.[\w.-]+\b'),re.compile(r'(?<!\d)(?:\+?216[\s.-]?)?[234579]\d{7}(?!\d)'),re.compile(r'(?<!\d)\+?\d[\d\s.-]{9,}\d(?!\d)'),re.compile(r'\b(?:CIN|passport|passeport)\s*[:#]?\s*\d{5,}\b',re.I)]
EXPLICIT=re.compile(r'\b(?:porn|porno|xxx|sex tape|nude|nudity|bestiality|zoophilia|rape|raped|penis|vagina|masturbat\w*|erotic)\b|إباحي|اباحي|جنس مع|اغتصاب|قضيب|مهبل|استمناء|عاري[ةا]?|سكس',re.I)
BOILER=re.compile(r'(?:as an ai|language model|click here|subscribe now|lorem ipsum|todo:|placeholder|cultural_knowledge|advice_guidance|general_knowledge|task_oriented|emotional_support|everyday_conversation|student_life|opinions_recommendations)',re.I)

def clean(s): return re.sub(r'\s+',' ',unicodedata.normalize('NFC',str(s or ''))).strip()
def tokens(s): return re.findall(r'[^\W_]+',re.sub(r'[\u064b-\u0652\u0670\u0640]','',s.lower()),flags=re.UNICODE)
def norm(s): return ' '.join(tokens(s))
def sha(s): return hashlib.sha256(s.encode()).hexdigest()
def gitshow(ref): return subprocess.check_output(['git','show',ref],cwd=ROOT,text=True)
def script_lang(s):
 ar=len(re.findall(r'[\u0600-\u06ff]',s)); la=len(re.findall(r'[A-Za-z]',s))
 script='arabic' if ar>=la else 'latin'
 if ar and la>ar*.15: script='mixed'
 lang='aeb' if ar else 'mixed'
 return lang,script

# contamination references: public DEV prompts only + held-out verb lemmas/forms
dev=[json.loads(x) for x in (ROOT/'benchmark/aud030/aud030_dev.jsonl').read_text().splitlines() if x.strip()]
dev8=set()
for d in dev:
 t=tokens(d['prompt']); dev8|={tuple(t[i:i+8]) for i in range(len(t)-7)}
held=[json.loads(x) for x in gitshow('mission6-generalisation-test:benchmark/generalisation/held_out_verbs.jsonl').splitlines()]
held_forms=set()
for h in held:
 held_forms|={h['verb'].lower(),h['forms']['arabic'],h['forms']['arabizi'].lower()}
 for k in ('past','present','imperative'): held_forms|={v.lower() for v in h[k].values() if v}

rows=[]
def add(source,licence,attribution,oid,tier,task,user,assistant,split_hint=None,flags=None,skip_held=False):
 inputs[source]+=1; user,assistant=clean(user),clean(assistant); text=user+'\n'+assistant
 reason=None
 if len(tokens(user))<2 or len(tokens(assistant))<2: reason='too_short'
 elif len(text)>6000: reason='too_long'
 elif '\ufffd' in text or len(re.findall(r'[^\w\s\u0600-\u06ff.,!?؟:;()\[\]{}"\'«»/+\-–—%°<>@#*=|]',text))>20: reason='garbled'
 elif BOILER.search(text): reason='boilerplate'
 elif any(p.search(re.sub(r'https?://\S+','',text)) for p in PII): reason='pii_pattern'
 elif EXPLICIT.search(text): reason='unverified_explicit'
 elif not re.search(r'[\u0600-\u06ffA-Za-z]',text): reason='no_language'
 else:
  t=tokens(text)
  if {tuple(t[i:i+8]) for i in range(len(t)-7)} & dev8: reason='dev_8gram'
  elif not skip_held and set(t)&held_forms: reason='held_out_verb_form'
 if reason: rejections[f'{source}:{reason}']+=1; return
 lang,scr=script_lang(text)
 rows.append({'id':f"{source}:{oid}",'messages':[{'role':'user','content':user},{'role':'assistant','content':assistant}],
 'source':source,'licence':licence,'attribution':attribution,'original_id':str(oid),'content_sha256':sha(norm(text)),
 'language':lang,'script':scr,'tier':tier,'task':task,'quality_flags':flags or [],'_split_hint':split_hint})

# Syrine synthetic SFT, pinned revision; preserve upstream test as validation hint
for split in ('train','test'):
 for i,r in enumerate(pq.read_table(RAW/f'syrine-{split}.parquet').to_pylist()):
  add('syrinesmati_question_response','CC-BY-4.0','Syrine Smati, Tunisian Question-Response Dataset, Hugging Face, CC BY 4.0',f'{split}-{i}','synthetic_conversations',r.get('category') or 'conversation',r['instruction'],r['response'],'validation' if split=='test' else 'train',['ai_generated','generator_model_unnamed','native_review_claimed_by_author_not_independently_verified','not_factual_knowledge_base'])

# Proverbs: Arabic proverb/explanation only; garbled English and images omitted
for i,r in enumerate(csv.DictReader(open(RAW/'proverbs.csv',encoding='utf-8-sig'))):
 add('tunisian_proverbs','CC-BY-4.0','Abderrahim Habiba, Hedi Ayadi and Fadoua Ouamani (2025), Tunisian Proverbs with Image Associations, DOI 10.57967/hf/5189',i,'cultural','proverb_explanation',f"شنوّة معنى المثل التونسي: {clean(r['tunisan_proverb'])}؟",r['proverb_arabic_explaination'],flags=['english_fields_omitted_garbled','explanation_not_native_validated_by_mago'])

# Curriculum aggregated by class+subject, facts/titles only
groups=defaultdict(list)
for r in csv.DictReader(open(RAW/'curriculum_chapters.csv',encoding='utf-8-sig')):
 groups[(r['class_key'],r['level_fr'],r['section_fr'],r['subject_code'],r['subject_fr'],r['subject_ar'])].append(r)
for key,rs in sorted(groups.items()):
 rs=sorted(rs,key=lambda r:int(r['chapter_order'] or 0)); chapters='؛ '.join(clean(r['chapter']) for r in rs if clean(r['chapter']))
 add('tunisian_official_curriculum','CC-BY-4.0','Tunisian Official Curriculum dataset, by Israaelhouch (2026), CC BY 4.0','/'.join(key[::3]),'knowledge','curriculum',f"شنوّة دروس {key[5]} ({key[4]}) في {key[1]}, {key[2]} في تونس؟",f"الدروس المذكورة في البرنامج الرسمي: {chapters}.",flags=['chapter_titles_facts_only','not_derja_conversation'])

# Current lexicon
lex=json.loads((ROOT/'corpus/attested_lexicon.json').read_text())
for e in lex['entries']:
 forms=' / '.join(e['forms']); meanings='; '.join(e['accepted_meanings'])
 sources='; '.join(f"{x['title']} <{x['locator']}>" for x in e['evidence'])
 reg=e['register']
 ans=(f"In Tunisian Derja, '{e['headword']}' means: {meanings}. Sources: {sources}." if reg=='derja' else f"This is not Tunisian Derja; register: {reg}. '{e['headword']}' means: {meanings}. Sources: {sources}.")
 # Lexicon is the attested reference itself; held-out verb screen still applies
 add('mago_attested_lexicon','MIT (MAGO code/records); cited sources retain their licences','MAGO attested lexicon; per-entry citations in response',e['id'],'verified_lexicon','meaning',f"What does '{e['headword']}' ({forms}) mean, and is it Tunisian Derja? Name the sources.",ans,flags=['two_cited_sources','non_native_validated'] if not e.get('native_check') else ['two_cited_sources'])

# Pilot rows except superseded 38-entry lexicon; already pilot-decontaminated, re-screened here
pilot=[json.loads(x) for x in gitshow('mission6-training-pilot:training/pilot/data/pilot_sft.jsonl').splitlines()]
for r in pilot:
 r=dict(r); r['instruction']=r['instruction'].replace('(3ammret, 3ammru)','').replace('3ammret','').replace('3ammru',''); r['response']=r['response'].replace('(3ammret, 3ammru)','').replace('3ammret','').replace('3ammru','')
 if r['task']=='meaning' and r['tier']==1: continue
 tier='verified_conjugation' if r['task']=='conjugation' and r['tier']==1 else 'provisional'
 add('mago_pilot_assets','MIT (MAGO records); cited sources retain their licences','MAGO conjugation/pilot assets; provenance: '+r['provenance'],r['source_id'],tier,r['task'],r['instruction'],r['response'],flags=['pilot_tier_'+str(r['tier'])]+(['provisional'] if r['tier']==2 else []))

# Exact dedup by normalized pair, then exact instruction
def dedup(rs,key,label):
 seen=set(); out=[]
 for r in rs:
  k=key(r)
  if k in seen: rejections[label]+=1; continue
  seen.add(k); out.append(r)
 return out
rows=dedup(rows,lambda r:r['content_sha256'],'dedup:exact_pair')
rows=dedup(rows,lambda r:norm(r['messages'][0]['content']),'dedup:exact_instruction')

# Near dedup instructions: deterministic MinHash LSH candidates, Jaccard >= .90
def minhash(s):
 t=set(tokens(s)); vals=[]
 for seed in range(32): vals.append(min((int(hashlib.sha256(f'{seed}:{x}'.encode()).hexdigest()[:8],16) for x in t),default=0))
 return vals
bands=defaultdict(list); kept=[]
for r in rows:
 s=set(tokens(r['messages'][0]['content'])); mh=minhash(r['messages'][0]['content'])
 cand=set()
 for b in range(8): cand.update(bands[(b,tuple(mh[b*4:(b+1)*4]))])
 dup=False
 for j in cand:
  o=set(tokens(kept[j]['messages'][0]['content']))
  if s and o and len(s&o)/len(s|o)>=.90: dup=True; break
 if dup: rejections['dedup:near_instruction_jaccard_0.90']+=1; continue
 j=len(kept); kept.append(r)
 for b in range(8): bands[(b,tuple(mh[b*4:(b+1)*4]))].append(j)
rows=kept

# Split after dedup: upstream test stays validation; deterministic 5% of others
train=[]; val=[]
for r in sorted(rows,key=lambda x:x['id']):
 hint=r.pop('_split_hint')
 isval=hint=='validation' or (hint is None and int(r['content_sha256'][:8],16)%20==0)
 (val if isval else train).append(r)

def write(name,rs):
 p=DATA/name; p.write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in rs)); return p
files={'train':write('train.jsonl',train),'validation':write('validation.jsonl',val)}
allrows=train+val
try:
 from transformers import AutoTokenizer
 tok=AutoTokenizer.from_pretrained('Qwen/Qwen3-4B-Instruct-2507',local_files_only=True)
 tokens_count=sum(len(tok(r['messages'][0]['content']+'\n'+r['messages'][1]['content'])['input_ids']) for r in allrows)
except Exception as e: tokens_count=None
manifest={'inputs':dict(inputs),'rejections':dict(sorted(rejections.items())),'counts':{'total':len(allrows),'train':len(train),'validation':len(val),
'by_source':dict(Counter(r['source'] for r in allrows)),'by_tier':dict(Counter(r['tier'] for r in allrows)),
'by_language':dict(Counter(r['language'] for r in allrows)),'by_script':dict(Counter(r['script'] for r in allrows)),
'by_task':dict(Counter(r['task'] for r in allrows))},'tokenizer':'Qwen/Qwen3-4B-Instruct-2507','tokens_user_plus_assistant':tokens_count,
'files':{k:{'path':f'data/{p.name}','sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for k,p in files.items()},
'raw_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(RAW.iterdir())}}
(HERE/'MANIFEST.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
print(json.dumps(manifest,ensure_ascii=False,indent=2))
