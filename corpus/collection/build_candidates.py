#!/usr/bin/env python3
"""Build the MAGO GPT Mission 6 candidate lexicon pool (Phase 1: COLLECT).

Bulk-download sources only (open licences):
  * EN Wiktionary, Category:Tunisian Arabic lemmas (CC BY-SA 4.0)
  * FR Wiktionary, Categorie:arabe tunisien (CC BY-SA 4.0)
  * EN Wiktionary Appendix:Tunisian Arabic Swadesh list (CC BY-SA 4.0)
  * Peace Corps English-Tunisian Arabic Dictionary (1977, US-gov
    publication, public-domain-typical), via archive.org djvu text.
Cross-check / priority only (NOT bulk-copied):
  * sa9si.com top-100 frequency ranking (read from
    https://sa9si.com/en/tunisian/ ; its A-Z list was NOT copied)
NOT used: MADAR (eval-only), Ithaca Bound (commercial),
aebWordNet-Lexicon (no licence file found -> licence unverified),
derja.tn / tounsi.cc / derja.fr / Glosbe / Almaany (cite-only).

Dedup uses the attestation gate's normalisation
(corpus/attestation_gate.py): two records are the same word if their
normalised Arabic forms match, or their normalised Latin forms match,
or their skeletons match (skeleton length >= 3 only). Sources merge;
first-seen headword is kept.

This builds the CANDIDATE pool only. It is NOT the attested lexicon:
no entry here is attested Derja until it later gains 2 cited external
sources. Never reads any sealed file.
"""
import json
import os
import re
import sys
import unicodedata
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "corpus"))
from attestation_gate import normalize_expression, skeleton, lookup_keys  # noqa: E402

# Raw bulk inputs live locally in corpus/collection/raw/ and are not
# distributed publicly (see DATA_NOTICE.md); /tmp/lexcollect is the
# fallback scratch location used on the
# first run. The English wordlist used only for the Peace Corps gloss
# filter is NOT committed (3.7 MB); it is fetched at build time from
# https://raw.githubusercontent.com/dwyl/english-words/master/words_alpha.txt
_RAW_DIRS = [os.path.join(HERE, "raw"), "/tmp/lexcollect"]


def _raw(name):
    for d in _RAW_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(name)


RAW = _RAW_DIRS[0]

EN_WIKT = "https://en.wiktionary.org/wiki/Category:Tunisian_Arabic_lemmas"
FR_WIKT = "https://fr.wiktionary.org/wiki/Cat%C3%A9gorie:arabe_tunisien"
SWADESH = "https://en.wiktionary.org/wiki/Appendix:Tunisian_Arabic_Swadesh_list"
PEACE_CORPS = "https://archive.org/stream/ED183017/ED183017_djvu.txt"
SA9SI_RANKING = "https://sa9si.com/en/tunisian/"

ARABIC_RE = re.compile(r"[\u0600-\u06ff]")
DIGITS = set("235789")


def is_arabic(s):
    return bool(ARABIC_RE.search(s))


def is_latin_word(s):
    # Latin letters (incl. accented), digits, spaces, apostrophes, hyphens.
    for ch in s:
        if ch.isascii() and (ch.isalpha() or ch.isdigit() or ch in " '-"):
            continue
        name = unicodedata.name(ch, "")
        if name.startswith("LATIN"):
            continue
        return False
    return True


def classify_form(form):
    """Return 'arabic', 'arabizi', 'latin', or None (other script)."""
    if is_arabic(form):
        return "arabic"
    if not is_latin_word(form):
        return None
    if any(d in form for d in DIGITS):
        return "arabizi"
    return "latin"


def page_url(base, title):
    return base + "/" + urllib.parse.quote(title.replace(" ", "_"))


# ---------------------------------------------------------------- sa9si top-100
# Transcribed from the published ranking on https://sa9si.com/en/tunisian/
# (read 2026-12-09). Format: (rank, arabizi, arabic-as-printed, pos-or-None)
# POS assigned only where the ranking gloss makes it unambiguous;
# otherwise None -> "unknown". barcha's POS (adverb) was verified on its
# own word page https://sa9si.com/en/tunisian/barcha/ .
SA9SI_TOP100 = [
    (1, "elli", "الي", None), (2, "allah", "الله", None),
    (3, "ena", "انا", None), (4, "ken", "كان", None),
    (5, "ey", "اي", None), (6, "tawa", "توا", "adverb"),
    (7, "enti", "انت", None), (8, "howa", "هو", None),
    (9, "7atta", "حتى", None), (10, "ih", "ايه", None),
    (11, "ah", "اه", None), (12, "kol", "كل", None),
    (13, "haya", "هيا", None), (14, "ach", "اش", None),
    (15, "behi", "باهي", "adjective"), (16, "barcha", "برشا", "adverb"),
    (17, "wa7ed", "واحد", None), (18, "hedhi", "هذي", None),
    (19, "chnowa", "شنوا", None), (20, "ti", "تي", None),
    (21, "7aja", "حاجة", "noun"), (22, "nhar", "نهار", "noun"),
    (23, "chwaya", "شوية", "adverb"), (24, "kifech", "كيفاش", "adverb"),
    (25, "zeda", "زادا", "adverb"), (26, "hakka", "هكة", "adverb"),
    (27, "labes", "لاباس", None), (28, "hak", "هاك", None),
    (29, "3lech", "علاش", "adverb"), (30, "bellehi", "بالله", "other"),
    (31, "ghodwa", "غدوة", "adverb"), (32, "win", "وين", "adverb"),
    (33, "9al", "قال", "verb"), (34, "marra", "مرة", "noun"),
    (35, "dima", "ديما", "adverb"), (36, "5ir", "خير", None),
    (37, "a7na", "احنا", None), (38, "chnia", "شنيا", None),
    (39, "chkoun", "شكون", None), (40, "houma", "هوما", None),
    (41, "t7eb", "تحب", "verb"), (42, "rajel", "راجل", "noun"),
    (43, "wa9t", "وقت", "noun"), (44, "lillah", "لله", "other"),
    (45, "weldi", "ولدي", "noun"), (46, "benti", "بنتي", "noun"),
    (47, "aya", "ايا", None), (48, "e5er", "اخر", None),
    (49, "yesser", "ياسر", "adverb"), (50, "lwa7ed", "الواحد", None),
    (51, "lbere7", "البارح", "adverb"), (52, "akther", "اكثر", None),
    (53, "se3a", "ساعة", "noun"), (54, "ta3ref", "تعرف", "verb"),
    (55, "hakeka", "هكاكة", "adverb"), (56, "7ad", "حد", None),
    (57, "sab3a", "سبعة", None), (58, "mazel", "مازال", "adverb"),
    (59, "khamsa", "خمسة", None), (60, "wa9tech", "وقتاش", "adverb"),
    (61, "7asilou", "حاصيلو", None), (62, "nosf", "نصف", None),
    (63, "9adech", "قداش", None), (64, "5ouya", "خويا", "noun"),
    (65, "nes", "ناس", "noun"), (66, "rou7i", "روحي", None),
    (67, "sid", "سيد", "noun"), (68, "si", "سي", "other"),
    (69, "arb3a", "اربعة", None), (70, "ja", "جى", "verb"),
    (71, "lezem", "لازم", None), (72, "zouz", "زوز", None),
    (73, "dar", "دار", "noun"), (74, "7keya", "حكاية", "noun"),
    (75, "hadheka", "هذاكة", None), (76, "thama", "ثمة", None),
    (77, "9ad", "قد", None), (78, "wa9tha", "وقتها", None),
    (79, "3am", "عام", "noun"), (80, "om", "ام", "noun"),
    (81, "youm", "يوم", "noun"), (82, "barabi", "بربي", "other"),
    (83, "s7i7", "صحيح", "adjective"), (84, "awel", "اول", None),
    (85, "kbir", "كبير", "adjective"), (86, "alf", "الف", None),
    (87, "sa7a", "صحة", "noun"), (88, "nafs", "نفس", None),
    (89, "3andou", "عندو", None), (90, "tes3a", "تسعة", None),
    (91, "3abd", "عبد", "noun"), (92, "yemken", "يمكن", None),
    (93, "bekri", "بكري", "adverb"), (94, "3echrin", "عشرين", None),
    (95, "bel7a9", "بالحق", None), (96, "weld", "ولد", "noun"),
    (97, "barra", "برا", "adverb"), (98, "baba", "بابا", "noun"),
    (99, "ras", "راس", "noun"), (100, "hna", "هنا", "adverb"),
]

EN_POS_ORDER = [
    ("nouns", "noun"), ("verbs", "verb"), ("adjectives", "adjective"),
    ("adverbs", "adverb"), ("conjunctions", "other"),
    ("determiners", "other"), ("interjections", "other"),
    ("numerals", "other"), ("particles", "other"),
    ("prepositions", "other"), ("pronouns", "other"),
    ("phrases", "other"), ("multiword terms", "other"),
]

# Single-token English glosses that survive the chunk rule (they occur as
# lone parentheticals like "(business)", "(general)", "(time)") and are
# NOT plausible Derja in this transcription system (Derja for these is
# e.g. 3askar not 'army', lham not 'meat', ma not 'water'). Hand-picked
# 2026-12-09 by reviewing all 135 Peace Corps tokens that also occur in
# an English wordlist; genuine Derja homographs (hat=put, kan=was,
# law=if, jar=pull, man=who, mas=touch, mat=died, min=from, rab=lord,
# rud=return, shad=hold, shi=thing, suq=market, walla=by-God, ...) stay.
PC_ENGLISH_GLOSS_STOP = set("""afar after aid aide animals army away baby ball
bank bed building business end endings eyes fast find fire fruit fruits game
general gift grammar hair hand hang has his human ibis its language letter
letters lift light lit made make mans marks meat milk net quiet rank rat sail
sat sea set side steam sub sun take than think time train tree used wall
water way wire write""".split())

EN_STOP = set("""capacity example plural singular masculine feminine literally
etc note see also one two three first second third noun verb adjective adverb
present past future person people thing things he she it they we you the and
or with from this that there here when where which what who whom whose how
why not yes no very much many more most some any all every each other
another same different new old good bad big small long short high low""".split()) | PC_ENGLISH_GLOSS_STOP


def parse_peace_corps(path, eng=None):
    """Extract phonetic-transcription tokens from (...) in the OCR text.

    Returns (Counter token->count, n_parens). Tokens are cleaned of the
    ':' length marker and split on hyphens (prefixes like n- / t- / y-
    drop out as length<3 fragments). Tokens containing OCR-confused
    digits 0/1/4/6 are dropped: the transcription only uses 2,3,5,7,8,9.

    English-gloss filter (measured 2026-12-09 on the freq>=3 tokens):
    the dictionary puts English usage glosses in parens too, e.g.
    "(of a camera)", "(act of gallopping)", "(business)". Two
    high-precision rules remove them:
      * letters c/o/p/v never occur in a genuine transcription token
        (44 c-tokens 100% English, 86 o-tokens 100%, p 96%, v 92%;
        only casualties: 'pappar', 'huwva');
      * chunk rule, when an English wordlist is supplied: a paren
        chunk whose every cleaned token is an English word is a gloss
        (dropped whole); in a mixed chunk the English words are
        intrusions (dropped); a single-token chunk is kept, so genuine
        Derja homographs ('hat' = put, 'dar' = house, 'ras' = head)
        survive.
    Some OCR garbage still survives (e.g. 'hetdlt'); the pool is
    candidates only, never attested, so that is recorded, not hidden.
    """
    from collections import Counter
    text = open(path, encoding="utf-8", errors="replace").read()
    parens = re.findall(r"\(([^()]*)\)", text)
    counts = Counter()
    for chunk in parens:
        chunk = chunk.replace(":", "")
        toks = []
        for raw in re.split(r"[\s\-/]+", chunk):
            tok = re.sub(r"[^a-z0-9]", "", raw.lower())
            if len(tok) < 3:
                continue
            if any(d in tok for d in "0146"):
                continue
            if not re.fullmatch(r"[a-z237589]+", tok):
                continue
            if tok in EN_STOP:
                continue
            if len(set(tok)) == 1:
                continue
            if any(ch in tok for ch in "copv"):
                continue
            toks.append(tok)
        if not toks:
            continue
        if eng is not None:
            if len(toks) >= 2 and all(t in eng for t in toks):
                continue  # whole chunk is an English gloss
            if any(t not in eng for t in toks):
                toks = [t for t in toks if t not in eng]
        for tok in toks:
            counts[tok] += 1
    return counts, len(parens)


def parse_swadesh(path):
    """Parse wrdNNN / traNNN pairs from the Swadesh wikitext dump."""
    wt = open(path, encoding="utf-8").read()
    out = []
    for m in re.finditer(r"\|wrd(\d+)=(.+)", wt):
        num, raw = m.group(1), m.group(2)
        tra = re.search(r"\|tra%s=([^\n|]+)" % num, wt)
        arabic = []
        for link in re.findall(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]", raw):
            a = normalize_expression(link)
            if a and len(a) >= 1:
                arabic.append(a)
        # unlinked Arabic text (e.g. wrd017 has none linked)
        plain = re.sub(r"\[\[[^\]]+\]\]", " ", raw)
        plain = re.sub(r"\{\{[^}]+\}\}", " ", plain)
        for w in plain.split():
            a = normalize_expression(w)
            if a and ARABIC_RE.search(a):
                arabic.append(a)
        latin = []
        if tra:
            for w in tra.group(1).split(","):
                w = w.strip().strip("()")
                if w:
                    latin.append(w)
        if arabic or latin:
            out.append((arabic, latin))
    return out


def main():
    records = []          # list of dicts (headword kept = first seen)
    index = {}            # lookup key -> record position
    stats = {"raw": {}, "merged": {}}

    def add(headword, forms, pos, source_name, locator, freq_rank, priority):
        """Add a candidate or merge into an existing record. Returns True if new."""
        form_lists = {"arabic": [], "arabizi": [], "latin": []}
        for f in forms:
            bucket = classify_form(f)
            if bucket is None:
                continue
            if f not in form_lists[bucket]:
                form_lists[bucket].append(f)
        if not any(form_lists.values()):
            return False
        keys = set()
        for bucket in form_lists.values():
            for f in bucket:
                keys.update(lookup_keys(f))
        hit = None
        for k in sorted(keys):  # sorted: merge target must not depend on
            if k in index:      # per-process hash order of the set
                hit = index[k]
                break
        if hit is None:
            rec = {
                "headword": headword,
                "forms": form_lists,
                "pos": pos or "unknown",
                "sources": [{"name": source_name, "locator": locator}],
                "frequency_rank": freq_rank,
                "priority": priority,
            }
            records.append(rec)
            pos_in_list = len(records) - 1
            for k in keys:
                index.setdefault(k, pos_in_list)
            return True
        rec = records[hit]
        for bucket, vals in form_lists.items():
            for v in vals:
                if v not in rec["forms"][bucket]:
                    rec["forms"][bucket].append(v)
        if not any(s["name"] == source_name and s["locator"] == locator
                   for s in rec["sources"]):
            rec["sources"].append({"name": source_name, "locator": locator})
        if freq_rank is not None and rec["frequency_rank"] is None:
            rec["frequency_rank"] = freq_rank
        if priority < rec["priority"]:
            rec["priority"] = priority
        if pos and rec["pos"] == "unknown":
            rec["pos"] = pos
        for k in keys:
            index.setdefault(k, hit)
        return False

    # --- 1. sa9si top-100 (priority 1) -------------------------------------
    raw_sa9si = 0
    for rank, arabizi, arabic, pos in SA9SI_TOP100:
        raw_sa9si += 1
        add(arabizi, [arabic, arabizi], pos, "sa9si.com top-100",
            "https://sa9si.com/en/tunisian/%s/" % arabizi, rank, 1)
    stats["raw"]["sa9si top-100"] = raw_sa9si

    # --- 2. EN Wiktionary lemmas (priority 2) -------------------------------
    en_lemmas = json.load(open(_raw("en_lemmas.json")))
    en_pos = json.load(open(_raw("en_pos.json")))
    pos_of = {}
    for cat, pos in EN_POS_ORDER:
        for t in en_pos.get(cat, []):
            pos_of.setdefault(t, pos)
    stats["raw"]["EN Wiktionary lemmas"] = len(en_lemmas)
    dropped_other_script = []
    for t in en_lemmas:
        if not is_arabic(t) and not is_latin_word(t):
            dropped_other_script.append(t)
            continue
        add(t, [t], pos_of.get(t), "EN Wiktionary",
            page_url("https://en.wiktionary.org/wiki", t), None, 2)
    stats["dropped_other_script_en"] = dropped_other_script

    # --- 3. FR Wiktionary (priority 2) --------------------------------------
    fr_lemmas = json.load(open(_raw("fr_lemmas.json")))
    stats["raw"]["FR Wiktionary (arabe tunisien)"] = len(fr_lemmas)
    dropped_fr = []
    for t in fr_lemmas:
        if len(t) < 2 or t.isdigit():
            dropped_fr.append(t)
            continue
        add(t, [t], None, "FR Wiktionary",
            page_url("https://fr.wiktionary.org/wiki", t), None, 2)
    stats["dropped_fr_single_char_digit"] = dropped_fr

    # --- 4. Swadesh list (priority 2) ---------------------------------------
    swadesh = parse_swadesh(_raw("swadesh.wikitext"))
    stats["raw"]["Wiktionary Swadesh list rows"] = len(swadesh)
    for arabic, latin in swadesh:
        head = arabic[0] if arabic else latin[0]
        add(head, arabic + latin, None, "EN Wiktionary Swadesh list",
            SWADESH, None, 2)

    # --- 5. Peace Corps (priority 3) ----------------------------------------
    eng_path = None
    for d in _RAW_DIRS + ["/tmp/lexcollect"]:
        p = os.path.join(d, "words_alpha.txt")
        if os.path.exists(p):
            eng_path = p
            break
    eng = None
    if eng_path is not None:
        eng = set(w.strip() for w in open(eng_path, encoding="utf-8") if w.strip())
        stats["english_wordlist"] = ("dwyl/english-words words_alpha.txt, "
                                     "%d words" % len(eng))
    else:
        stats["english_wordlist"] = "MISSING - gloss filter ran without wordlist"
    counts, n_parens = parse_peace_corps(_raw("peacecorps.txt"), eng)
    stats["raw"]["Peace Corps parenthetical chunks"] = n_parens
    stats["raw"]["Peace Corps distinct transcription tokens"] = len(counts)
    stats["raw"]["Peace Corps tokens freq>=3"] = sum(1 for c in counts.values() if c >= 3)
    stats["raw"]["Peace Corps tokens freq==2"] = sum(1 for c in counts.values() if c == 2)
    # freq>=3: standalone candidates; freq==2: merge-only (extra source).
    for tok, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        if c >= 3:
            add(tok, [tok], None, "Peace Corps dictionary (1977)",
                PEACE_CORPS, None, 3)
    for tok, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        if c == 2:
            # merge-only: add() creates a record only if keys are new;
            # emulate by checking the index first.
            keys = set(lookup_keys(tok))
            hit = any(k in index for k in keys)
            if hit:
                add(tok, [tok], None, "Peace Corps dictionary (1977)",
                    PEACE_CORPS, None, 3)

    # --- final ordering + ids ------------------------------------------------
    def sort_key(rec):
        return (rec["priority"],
                rec["frequency_rank"] if rec["frequency_rank"] is not None else 10 ** 9,
                rec["headword"])
    records.sort(key=sort_key)
    out = []
    for i, rec in enumerate(records, 1):
        out.append({
            "id": "cand-%04d" % i,
            "headword": rec["headword"],
            "forms": rec["forms"],
            "pos": rec["pos"],
            "sources": rec["sources"],
            "frequency_rank": rec["frequency_rank"],
            "priority": rec["priority"],
        })

    dest = os.path.join(HERE, "candidates.jsonl")
    with open(dest, "w", encoding="utf-8") as f:
        for rec in out:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # per-source counts (after dedup: records citing each source)
    per_source = {}
    for rec in out:
        for s in rec["sources"]:
            per_source[s["name"]] = per_source.get(s["name"], 0) + 1
    from collections import Counter
    stats["final_pool"] = len(out)
    stats["per_source_after_dedup"] = per_source
    stats["by_priority"] = dict(Counter(r["priority"] for r in out))
    stats["by_pos"] = dict(Counter(r["pos"] for r in out))
    stats["multi_source_records"] = sum(1 for r in out if len(r["sources"]) > 1)
    json.dump(stats, open(os.path.join(HERE, "build_stats.json"), "w"),
              ensure_ascii=False, indent=2)
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
