#!/usr/bin/env python3
"""Freeze the tier-weighted MAGO pilot subset from the big clean dataset.

Read-only on the big dataset (hashes must match its MANIFEST.json). No
training, no network, no sealed/ACCEPTANCE-2 material. Contamination
screening reuses training/big_dataset/build_dataset.py's mechanism: public
DEV word-8-grams plus the strict held-out verb lemma/form token screen,
re-run here on every kept row (counts/hashes only are reported).

Design (see README.md for rationale): synthetic rows are screened by
first-match exclusion rules below; the curriculum knowledge tier is left out
of the pilot; verified tiers are upweighted by an integer repeat_count
stored on the row (rows are never duplicated in the file); validation keeps
the big dataset's disjoint split, same exclusions, repeat_count 1.
"""
import argparse, hashlib, json, re, subprocess, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = HERE / "data"

# Integer repetition within one epoch. Verified conjugation is the pilot's
# measured skill and lexicon its attested reference; both are tiny next to
# synthetic text. Provisional and proverb explanations are not native
# validated, so they are not upweighted. Synthetic is not randomly capped:
# the exclusion rules already remove its factual/procedural/medical bulk,
# and discarding surviving conversation would only cut register diversity.
REPEAT = {"verified_conjugation": 3, "verified_lexicon": 2, "provisional": 1,
          "cultural": 1, "synthetic_conversations": 1}
EXCLUDED_TIERS = {"knowledge"}  # curriculum titles: not Derja conversation

MEDICAL = ["طبيب", "دكتور", "صيدلي", "دواء", "دوايات", "مرض", "مريض", "سكري",
    "ضغط", "كوليسترول", "نوبة قلبية", "وجع", "وجيعة", "ألم", "حمى", "سخانة",
    "كحة", "سعال", "زكام", "التهاب", "عدوى", "فيروس", "كورونا", "بكتيريا",
    "سرطان", "ورم", "حامل", "حبلة", "رضاعة", "ولادة", "جراحة", "تحليل دم",
    "سكانار", "أشعة", "لقاح", "تطعيم", "حساسية", "ربو", "ضيق تنفس", "دوخة",
    "إغماء", "صداع", "مغص", "إسهال", "إمساك", "تقيؤ", "غثيان", "حكة", "طفح",
    "أسنان", "ضرس", "معدة", "كبد", "مفاصل", "عظام", "نزيف", "تسمم", "اكتئاب",
    "انتحار", "صحة نفسية", "فيتامين", "مضاد حيوي", "أنتيبيوتيك", "مسكن",
    "جرعة", "أعراض", "تشخيص", "علاج", "مستشفى", "سبيطار", "كلينيك", "ريجيم",
    "سعرات", "تغذية", "صحة", "صحي", "دم",
    "médecin", "docteur", "pharmacie", "médicament", "maladie", "diabète",
    "cholestérol", "douleur", "fièvre", "toux", "grippe", "rhume", "infection",
    "cancer", "grossesse", "chirurgie", "vaccin", "allergie", "asthme",
    "dépression", "suicide", "vitamine", "antibiotique", "symptôme",
    "diagnostic", "traitement", "hôpital", "sécheresse oculaire",
    "tension artérielle", "medical", "doctor", "medicine", "disease",
    "diabetes", "blood pressure", "fever", "cough", "pregnant", "surgery",
    "vaccine", "allergy", "asthma", "depression", "vitamin", "antibiotic",
    "symptom", "diagnosis", "treatment", "hospital"]
ADMIN = ["رخصة", "بطاقة تعريف", "باسبور", "جواز سفر", "شهادة", "وثائق", "وثيقة",
    "بلدية", "محكمة", "محامي", "قانون", "عقد كراء", "طلاق", "سجن", "شرطة",
    "ضرائب", "ضريبة", "باتيندة", "قرض", "كريدي", "بنك", "استثمار", "أسهم",
    "بيتكوين", "تأمين", "بورص", "منحة جامعية", "فيزا", "تأشيرة", "ديوانة",
    "جمارك", "سجل تجاري", "مناقصة", "ترسيم", "مناظرة",
    "concours", "inscription", "visa", "passeport", "permis", "certificat",
    "tribunal", "avocat", "impôt", "crédit bancaire", "assurance",
    "licence", "passport", "certificate", "court", "lawyer", "tax", "loan",
    "insurance", "bitcoin"]
FACTUAL_TASKS = {"general_knowledge", "cultural_knowledge"}
SPECIFIC = re.compile(
    r"[0-9٠-٩]|%|دينار|مليم|بالمية|dinar|euros?|dollars?"
    r"|الإثنين|الثلاثاء|الأربعاء|الخميس|الجمعة|السبت|الأحد"
    r"|جانفي|فيفري|مارس|أفريل|جوان|جويلية|أوت|سبتمبر|أكتوبر|نوفمبر|ديسمبر", re.I)

def tokens(s):
    return re.findall(r"[^\W_]+", re.sub(r"[\u064b-\u0652\u0670\u0640]", "", s.lower()),
                      flags=re.UNICODE)

PREFIXES = ("وال", "بال", "فال", "هال", "لل", "ال", "و", "ب", "ل", "ف")
SUFFIXES = ("ها", "هم", "هن", "كم", "نا", "ات", "ين", "تك", "تي", "تو",
            "ة", "ه", "ي", "ك", "es", "s")

def variants(tok):
    """Token plus prefix/suffix-stripped forms, so الطبيبة matches طبيب but
    مربوطة does not match ربو (no substring matching)."""
    out = {tok}
    for p in PREFIXES:
        if tok.startswith(p) and len(tok) > len(p) + 1:
            out.add(tok[len(p):])
    for c in list(out):
        for suf in SUFFIXES:
            if c.endswith(suf) and len(c) > len(suf) + 1:
                out.add(c[:-len(suf)])
    return out

def make_matcher(terms):
    single, phrases = set(), []
    for t in terms:
        tt = tokens(t)
        (single.add(tt[0]) if len(tt) == 1 else phrases.append(tt))
    def match(toks):
        var = [variants(t) for t in toks]
        if any(v & single for v in var):
            return True
        return any(all(ph[j] in var[i + j] for j in range(len(ph)))
                   for ph in phrases for i in range(len(toks) - len(ph) + 1))
    return match

MED, ADM = make_matcher(MEDICAL), make_matcher(ADMIN)

def exclusion(row):
    """First-match rule name, or None to keep. Order is part of the freeze."""
    if row["tier"] in EXCLUDED_TIERS:
        return "tier_knowledge_curriculum_not_pilot"
    if row["tier"] != "synthetic_conversations":
        return None
    user, answer = (m["content"] for m in row["messages"])
    toks = tokens(user + " " + answer)
    if MED(toks):
        return "medical_health_keyword"
    if row["task"] in FACTUAL_TASKS:
        return "factual_synthetic_task"
    if row["task"] == "task_oriented":
        return "procedural_task_oriented"
    if ADM(toks):
        return "legal_admin_finance_keyword"
    if row["task"] != "storytelling" and SPECIFIC.search(answer):
        return "numeric_date_price_specific_in_answer"
    return None

def sha_bytes(b): return hashlib.sha256(b).hexdigest()
def sha_file(p): return sha_bytes(Path(p).read_bytes())

def contamination_refs():
    dev_path = ROOT / "benchmark/aud030/aud030_dev.jsonl"
    dev = [json.loads(x) for x in dev_path.read_text().splitlines() if x.strip()]
    dev8 = set()
    for d in dev:
        t = tokens(d["prompt"])
        dev8 |= {tuple(t[i:i+8]) for i in range(len(t) - 7)}
    ref = "mission6-generalisation-test:benchmark/generalisation/held_out_verbs.jsonl"
    raw = subprocess.check_output(["git", "show", ref], cwd=ROOT, text=True)
    held = [json.loads(x) for x in raw.splitlines() if x.strip()]
    forms = set()
    for h in held:
        forms |= {h["verb"].lower(), h["forms"]["arabic"], h["forms"]["arabizi"].lower()}
        for k in ("past", "present", "imperative"):
            forms |= {v.lower() for v in h[k].values() if v}
    meta = {"dev_rows": len(dev), "dev_8grams": len(dev8),
            "dev_sha256": sha_file(dev_path), "held_out_verbs": len(held),
            "held_out_forms_screened": len(forms),
            "held_out_file_sha256": sha_bytes(raw.encode()), "held_out_ref": ref}
    return dev8, forms, meta

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-dir", default=str(ROOT / "training/big_dataset/data"),
                    help="directory holding the big dataset train/validation jsonl")
    ap.add_argument("--out-dir", default=str(DATA))
    args = ap.parse_args()
    inp, out = Path(args.input_dir), Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    big = json.loads((ROOT / "training/big_dataset/MANIFEST.json").read_text())
    dev8, held_forms, contam = contamination_refs()

    result, exclusions, inputs = {}, {}, {}
    for split in ("train", "validation"):
        path = inp / f"{split}.jsonl"
        digest = sha_file(path)
        if digest != big["files"][split]["sha256"]:
            sys.exit(f"input {split}.jsonl sha256 {digest} != big dataset manifest")
        rows = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
        inputs[split] = {"rows": len(rows), "sha256": digest}
        kept, excl = [], Counter()
        for r in rows:
            rule = exclusion(r)
            if rule:
                excl[rule] += 1
                continue
            text = r["messages"][0]["content"] + "\n" + r["messages"][1]["content"]
            t = tokens(text)
            if {tuple(t[i:i+8]) for i in range(len(t) - 7)} & dev8:
                sys.exit(f"DEV 8-gram collision in kept row {r['id']}")
            if set(t) & held_forms:
                sys.exit(f"held-out form collision in kept row {r['id']}")
            kept.append({**r, "repeat_count":
                         REPEAT[r["tier"]] if split == "train" else 1})
        kept.sort(key=lambda r: r["id"])
        result[split], exclusions[split] = kept, dict(sorted(excl.items()))

    files = {}
    for split, rows in result.items():
        p = out / f"{split}.jsonl"
        p.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n"
                             for r in rows))
        files[split] = {"path": f"data/{split}.jsonl", "sha256": sha_file(p),
                        "bytes": p.stat().st_size, "rows": len(rows)}

    # Native-evaluation prompts: deterministic, validation only, IDs only.
    val = result["validation"]
    groups = {}
    for r in val:
        if r["tier"] == "synthetic_conversations":
            groups.setdefault(r["task"], []).append(r)
        elif r["tier"] == "cultural":
            groups.setdefault("cultural", []).append(r)
    prompts = []
    for name in sorted(groups):
        ranked = sorted(groups[name],
                        key=lambda r: hashlib.sha256(r["id"].encode()).hexdigest())
        assert len(ranked) >= 6, name
        prompts += [{"group": name, "id": r["id"]} for r in ranked[:6]]
    prompt_doc = {"count": len(prompts), "per_group": 6, "source": "frozen validation subset",
                  "selection": "lowest sha256(row id) within group", "prompts": prompts}
    (HERE / "native_prompt_ids.json").write_text(
        json.dumps(prompt_doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n")

    def counts(rows):
        return {"rows": len(rows),
                "effective_rows": sum(r["repeat_count"] for r in rows),
                "by_tier": dict(sorted(Counter(r["tier"] for r in rows).items())),
                "effective_by_tier": dict(sorted(Counter(
                    {t: sum(r["repeat_count"] for r in rows if r["tier"] == t)
                     for t in {r["tier"] for r in rows}}).items())),
                "by_task": dict(sorted(Counter(r["task"] for r in rows).items())),
                "by_script": dict(sorted(Counter(r["script"] for r in rows).items())),
                "by_source": dict(sorted(Counter(r["source"] for r in rows).items()))}

    manifest = {
        "subset": "mago pilot gates frozen tier-weighted subset v1",
        "frozen": "2026-12-13", "training_run": "none; needs Ahmed explicit approval",
        "base_model_planned": "Qwen/Qwen3-4B-Instruct-2507",
        "inputs_big_dataset": inputs,
        "big_dataset_manifest_sha256": sha_file(ROOT / "training/big_dataset/MANIFEST.json"),
        "repeat_count_by_tier_train": REPEAT, "validation_repeat_count": 1,
        "excluded_tiers": sorted(EXCLUDED_TIERS),
        "exclusion_rule_order": ["tier_knowledge_curriculum_not_pilot",
            "medical_health_keyword", "factual_synthetic_task",
            "procedural_task_oriented", "legal_admin_finance_keyword",
            "numeric_date_price_specific_in_answer"],
        "exclusions": exclusions, "counts": {s: counts(r) for s, r in result.items()},
        "files": files, "contamination": {**contam, "kept_row_collisions": 0,
            "sealed_or_acceptance2": "never read; not checked here"},
        "native_prompts": {"count": len(prompts),
                           "sha256": sha_file(HERE / "native_prompt_ids.json")},
        "evaluation_protocol_sha256": sha_file(HERE / "EVALUATION_PROTOCOL.md"),
        "scripts_sha256": {n: sha_file(HERE / n) for n in
                           ("build_subset.py", "verify_subset.py", "train_pilot.py")},
    }
    (HERE / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: manifest[k] for k in
                      ("counts", "exclusions", "files", "contamination")},
                     ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
