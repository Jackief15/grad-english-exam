"""Offline Etymology Graph + Morphology + Simple English Dictionary POC pipeline.

Combines:
1. droher/etymology-db (local SQLite index, 4.22M etymological relations)
2. MorphyNet (English derivational morphology TSV)
3. Open English WordNet 2026 (local SQLite: concise definitions, examples, IPA, verb frames, derivations, synonyms, antonyms)
4. Kaikki Simple English Wiktionary (4.6 MB .jsonl.gz: plain English definitions & examples)

Produces:
- SQLite normalized knowledge base: data/processed/vocab_poc_50.sqlite
- Structured JSON: output/poc_50_enriched.json
- Review & Study Markdown report: output/poc_50_report.md
"""
from __future__ import annotations

import gzip
import json
import re
import sqlite3
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from morpheme_glossary import (
    GREEK_STEM_CANONICAL,
    LATIN_STEM_CANONICAL,
    PREFIX_ALIAS_MAP,
    PREFIX_GLOSSARY,
    ROOT_FAMILY_GLOSSARY,
    SUFFIX_ALIAS_MAP,
    SUFFIX_GLOSSARY,
    clean_morpheme_token,
    strip_accents,
)

BASE_DIR = Path(__file__).resolve().parents[1]
ETYM_DB = BASE_DIR / "data/processed/etymology_index.sqlite"
OEWN_DB = BASE_DIR / "data/raw/oewn-base-2026-sqlite-3.1.0.sqlite"
KAIKKI_EN_DB = BASE_DIR / "data/processed/kaikki_english_index.sqlite"
SIMPLE_WIKT = BASE_DIR / "data/raw/simple-extract.jsonl.gz"
MORPHYNET_TSV = BASE_DIR / "data/raw/morphynet_eng_derivational.tsv"
SELECTION_JSON = BASE_DIR / "data/processed/poc_50_selection.json"

OUT_SQLITE = BASE_DIR / "data/processed/vocab_poc_50.sqlite"
OUT_JSON = BASE_DIR / "output/poc_50_enriched.json"
OUT_REPORT = BASE_DIR / "output/poc_50_report.md"

CLASSICAL_LANGS = {
    "Latin",
    "Late Latin",
    "Medieval Latin",
    "Vulgar Latin",
    "New Latin",
    "Ancient Greek",
    "Old French",
    "Middle French",
    "French",
    "Anglo-Norman",
}

WALKABLE_RELTYPES = {
    "borrowed_from",
    "derived_from",
    "inherited_from",
    "learned_borrowing_from",
    "semi_learned_borrowing_from",
    "unadapted_borrowing_from",
    "has_prefix_with_root",
    "etymologically_related_to",
}

# "X comes from Y", as opposed to etymologically_related_to, which only says that the entry mentions Y:
# a cognate, a contrast, another word of the family, or sometimes the real source of an undocumented form.
ANCESTRAL_RELTYPES = {
    "inherited_from",
    "borrowed_from",
    "derived_from",
    "learned_borrowing_from",
    "semi_learned_borrowing_from",
    "unadapted_borrowing_from",
}
ENGLISH_STAGES = {"English", "Middle English", "Old English"}
NATIVE_LANGS = {"Old English", "Proto-West Germanic", "Proto-Germanic"}

# Productive Latinate suffixes that may remain on the English surface word when etymology-db
# records the classical participle/noun directly without an explicit suffix edge.
SURFACE_SUFFIX_RULES: list[tuple[str, str]] = [
    ("ation", "-ion/-ation"),
    ("ition", "-ion/-ation"),
    ("tion", "-ion/-ation"),
    ("sion", "-ion/-ation"),
    ("ion", "-ion/-ation"),
    ("ible", "-able/-ible"),
    ("able", "-able/-ible"),
    ("ence", "-ence/-ance"),
    ("ance", "-ence/-ance"),
    ("ment", "-ment"),
    ("ness", "-ness"),
    ("less", "-less"),
    ("ical", "-ic/-ical"),
    ("ious", "-ous"),
    ("eous", "-ous"),
    ("ous", "-ous"),
    ("ary", "-ary/-ory"),
    ("ory", "-ary/-ory"),
    ("ent", "-ent/-ant"),
    ("ant", "-ent/-ant"),
    ("ity", "-ity"),
    ("ive", "-ive"),
    ("ile", "-ile"),
    ("ize", "-ize/-ise"),
    ("ise", "-ize/-ise"),
    ("ify", "-ify"),
    ("ful", "-ful"),
    ("ism", "-ism"),
    ("ist", "-ist"),
    ("ure", "-ure"),
    ("age", "-age"),
    ("ual", "-al"),
    ("ial", "-al"),
    ("al", "-al"),
    ("ar", "-ar"),
    ("ate", "-ate"),
    ("ic", "-ic/-ical"),
    ("ly", "-ly"),
]

# Classical prefix forms used ONLY to recover an omitted prefix when a classical parent verb
# is already linked to its root in etymology-db (e.g., Latin recipio -> capio implies re-).
CLASSICAL_PREFIX_CANDIDATES: list[tuple[str, str]] = [
    ("contra", "contra-"),
    ("contro", "contra-"),
    ("circum", "circum-"),
    ("super", "super-"),
    ("trans", "trans-"),
    ("inter", "inter-"),
    ("ante", "ante-"),
    ("prae", "pre-"),
    ("pre", "pre-"),
    ("pro", "pro-"),
    ("per", "per-"),
    ("sub", "sub-"),
    ("dis", "dis-"),
    ("con", "com-"),
    ("com", "com-"),
    ("cor", "com-"),
    ("col", "com-"),
    ("ab", "ab-"),
    ("ad", "ad-"),
    ("ac", "ad-"),
    ("ag", "ad-"),
    ("ex", "ex-"),
    ("in", "in-"),
    ("re", "re-"),
    ("de", "de-"),
]


def load_morphynet() -> dict[str, list[tuple[str, str, str]]]:
    """Load MorphyNet English derivational morphology: derived -> [(base, affix, kind)]."""
    mp: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    with MORPHYNET_TSV.open("r", encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 6:
                base, derived, _bpos, _dpos, affix, kind = parts[:6]
                key = derived.lower()
                item = (base.lower(), affix.lower(), kind.lower())
                if item not in mp[key]:
                    mp[key].append(item)
    return mp


def load_simple_wiktionary(target_words: set[str]) -> dict[str, dict[str, Any]]:
    """Stream Kaikki Simple English JSONL and retain only target words."""
    data: dict[str, dict[str, Any]] = {}
    with gzip.open(SIMPLE_WIKT, "rt", encoding="utf-8") as f:
        for line in f:
            obj = json.loads(line)
            w = (obj.get("word") or "").strip().lower()
            if w not in target_words:
                continue
            rec = data.setdefault(
                w,
                {
                    "senses": [],
                    "examples": [],
                    "ipa": [],
                    "etymology_text": None,
                },
            )
            if obj.get("etymology_text") and not rec["etymology_text"]:
                rec["etymology_text"] = obj["etymology_text"]
            for snd in obj.get("sounds", []):
                ipa = snd.get("ipa")
                if ipa and ipa not in rec["ipa"]:
                    rec["ipa"].append(ipa)
            pos = obj.get("pos", "")
            for s in obj.get("senses", []):
                glosses = s.get("glosses") or []
                if glosses:
                    gloss = glosses[0].strip()
                    # Skip pure inflection cross-references like "plural of ..."
                    if not re.match(r"^(plural|past tense|past participle|present participle|third-person)\b", gloss, re.I):
                        entry = {"pos": pos, "definition": gloss, "source": "Simple English Wiktionary"}
                        if entry not in rec["senses"]:
                            rec["senses"].append(entry)
                for ex in s.get("examples", []):
                    txt = (ex.get("text") or "").strip()
                    if txt and len(txt) <= 220 and txt not in rec["examples"]:
                        rec["examples"].append(txt)
    return data


def normalize_classical_lemma(lang: str, term: str) -> tuple[str, str]:
    """Normalize a classical root token to (lang_lower, canonical_lemma)."""
    lang_norm = lang.lower()
    if "latin" in lang_norm:
        lang_norm = "latin"
    # Distinguish Latin lēgō (long ē, 1st conj. 'to depute/send', from lēx 'law') vs legō (short e, 'choose/read')
    raw_low = term.strip().lower().strip("-")
    if lang_norm == "latin" and raw_low in ("lēgō", "lēgāre", "lēgātus", "relēgō", "relēgātus", "dēlēgō", "allēgō"):
        return "latin", "lex"
    t = clean_morpheme_token(term).strip("-")
    if lang_norm == "latin" and t in LATIN_STEM_CANONICAL:
        t = LATIN_STEM_CANONICAL[t]
    elif lang_norm == "ancient greek" and t in GREEK_STEM_CANONICAL:
        t = GREEK_STEM_CANONICAL[t]
    elif lang_norm in ("old french", "middle french", "french") and t in ("poser", "pose"):
        lang_norm, t = "latin", "pono"
    elif lang_norm in ("old french", "middle french", "french") and t in ("grever", "grief"):
        lang_norm, t = "latin", "gravis"
    return lang_norm, t


def latin_verb_lemmas(infinitive: str) -> list[str]:
    """Dictionary forms an accent-stripped infinitive may belong to, likeliest first (cavere -> caveo, not cavo)."""
    stem = infinitive[:-3]
    if infinitive in ("fugere", "rapere", "cupere", "sapere", "fodere"):
        return [stem + "io"]
    if infinitive.endswith("ere") and stem:
        return [stem + "eo", stem + "o", stem + "io"]
    if infinitive.endswith("are") and stem:
        return [stem + "o"]
    if infinitive.endswith("ire") and stem:
        return [stem + "io"]
    if infinitive.endswith("ari") and stem:
        return [stem + "or"]
    return []


def lookup_etym_rows(cur: sqlite3.Cursor, lang: str, term: str) -> list[tuple]:
    """Fetch etymology-db rows for (lang, term), with accent-stripped and Latin verb-stem fallbacks."""
    rows = cur.execute(
        """
        SELECT reltype, related_lang, related_term, related_term_id, position, group_tag, parent_tag, parent_position
        FROM etym WHERE lang = ? AND term = ?
        """,
        (lang, term),
    ).fetchall()
    if rows:
        return rows

    stripped = strip_accents(term)
    lookup_langs = [lang]
    if "Latin" in lang and lang != "Latin":
        lookup_langs.append("Latin")

    candidates = [stripped]
    if "Latin" in lang:
        low = stripped.lower()
        if low in LATIN_STEM_CANONICAL:
            candidates.append(LATIN_STEM_CANONICAL[low])
        candidates.extend(latin_verb_lemmas(low))

    seen = set()
    for lg in lookup_langs:
        for cand in candidates:
            if (lg, cand) in seen or (lg == lang and cand == term):
                continue
            seen.add((lg, cand))
            rows = cur.execute(
                """
                SELECT reltype, related_lang, related_term, related_term_id, position, group_tag, parent_tag, parent_position
                FROM etym WHERE lang = ? AND term = ?
                """,
                (lg, cand),
            ).fetchall()
            if rows:
                return rows
    return []


def first_etymology(lang: str, rows: list[tuple]) -> list[tuple]:
    """Keep only the first etymology of an English entry.

    etymology-db merges all same-spelled words of a language into one entry and drops the "Etymology 1/2"
    headings, but keeps the page order. A new word has begun when the chain jumps back to Middle English,
    or when a word already traced to Proto-Germanic is suddenly taken from Latin, Greek or French.
    """
    if lang not in ENGLISH_STAGES:
        return rows
    reached_source = native_root = useful = borrowed = False
    native_group = None
    for i, (rt, rl, rterm, _rtid, _pos, _gt, pt, _ppos) in enumerate(rows):
        if rt not in ANCESTRAL_RELTYPES or not rterm:
            continue
        if rl == "Middle English" and reached_source:
            # A first word from elsewhere (compound "enclosure", from Malay) says nothing about Latin or native parts
            return rows[:i] if useful else first_etymology(lang, rows[i:])
        if native_root and rl in CLASSICAL_LANGS and (pt is None or pt != native_group):
            return rows[:i]
        if rl in CLASSICAL_LANGS or rl in NATIVE_LANGS:
            useful = True
        borrowed = borrowed or rl in CLASSICAL_LANGS
        if rl == "Proto-Germanic" and not borrowed:  # French words of Frankish origin stay French
            native_root, native_group = True, pt
        if rl not in ENGLISH_STAGES or rl == "Old English":
            reached_source = True
    return rows


def is_prefix_token(token: str, reltype: str) -> bool:
    if reltype == "has_prefix":
        return True
    if token.endswith("-") and not token.startswith("-"):
        return True
    norm = clean_morpheme_token(token)
    return norm in PREFIX_ALIAS_MAP and not token.startswith("-")


def is_suffix_token(token: str, reltype: str) -> bool:
    if reltype == "has_suffix":
        return True
    norm = clean_morpheme_token(token)
    if norm in SUFFIX_ALIAS_MAP and not token.endswith("-"):
        return True
    # Only treat unknown leading-hyphen tokens as suffixes if short (not combining forms like '-sexual')
    if token.startswith("-") and not token.endswith("-") and len(token) <= 6:
        return True
    return False


def extract_affix_groups(rows: list[tuple]) -> list[tuple[str, str, str]]:
    """Return ordered (reltype, related_lang, related_term) for explicit affix/compound relations."""
    group_types = {r[5]: r[0] for r in rows if r[5]}
    out: list[tuple[str, str, str]] = []
    for r in rows:
        rt, rl, rterm, _rtid, _pos, _gt, pt, _ppos = r
        if rt.startswith("group_") or not rterm:
            continue
        pt_type = group_types.get(pt, "")
        if pt_type == "group_related_root":
            continue
        if pt_type == "group_affix_root" or rt in (
            "has_prefix",
            "has_suffix",
            "has_affix",
            "has_prefix_with_root",
            "has_confix",
            "compound_of",
        ):
            out.append((rt, rl or "", rterm))
    return out


VI_FRAME_IDS = {1, 2, 3, 4, 12, 13, 22, 23, 27, 36, 37, 38, 39}
VLINK_FRAME_IDS = {6, 7}
VT_FRAME_IDS = {
    5, 8, 9, 10, 11, 14, 15, 16, 17, 18, 19, 20, 21,
    24, 25, 26, 28, 29, 30, 31, 32, 33, 34, 35,
}
ADJ_POS_LABELS = {
    "a": "attributive",
    "p": "predicate",
    "ip": "immediately postnominal",
}


def fetch_kaikki_info(kaikki_cur: sqlite3.Cursor | None, word: str) -> dict[str, Any]:
    """Query local Kaikki Standard English SQLite index for grammar tags (n[C]/n[U]/n[S]/n[P], vt/vi, adj pos) and examples."""
    empty = {
        "grammar_by_pos": {},
        "senses_by_pos": {},
        "examples": [],
        "ipa": "",
        "etymology_text": "",
    }
    if kaikki_cur is None:
        return empty

    rows = kaikki_cur.execute(
        "SELECT pos, grammar_summary, ipa, etymology_text, senses_json, examples_json FROM kaikki_entries WHERE word = ?",
        (word,),
    ).fetchall()
    if not rows:
        return empty

    grammar_by_pos: dict[str, list[str]] = {}
    senses_by_pos: dict[str, list[dict[str, Any]]] = {}
    examples: list[str] = []
    seen_ex: set[str] = set()
    ipa = ""
    etym_text = ""

    for pos, g_sum_json, r_ipa, r_etym, s_json, ex_json in rows:
        if r_ipa and not ipa:
            ipa = r_ipa
        if r_etym and not etym_text:
            etym_text = r_etym
        g_list = json.loads(g_sum_json) if g_sum_json else []
        dst = grammar_by_pos.setdefault(pos, [])
        for tag in g_list:
            if tag not in dst:
                dst.append(tag)
        s_list = json.loads(s_json) if s_json else []
        senses_by_pos.setdefault(pos, []).extend(s_list)
        for ex in (json.loads(ex_json) if ex_json else []):
            low = ex.lower()
            if low not in seen_ex:
                seen_ex.add(low)
                examples.append(ex)

    return {
        "grammar_by_pos": grammar_by_pos,
        "senses_by_pos": senses_by_pos,
        "examples": examples,
        "ipa": ipa,
        "etymology_text": etym_text,
    }


def enrich_oewn_senses_with_kaikki(oewn_senses: list[dict[str, Any]], kaikki: dict[str, Any]) -> None:
    """Attach Kaikki noun countability (n[C]/n[U]/n[S]/n[P]) and adj/verb tags onto OEWN senses."""
    g_by_pos = kaikki["grammar_by_pos"]
    s_by_pos = kaikki["senses_by_pos"]

    def token_set(txt: str) -> set[str]:
        return {t for t in re.findall(r"[a-z]{4,}", txt.lower())}

    for s in oewn_senses:
        pos = s["pos"]
        k_pos = "adj" if pos in ("adjective", "adjective satellite") else pos
        k_senses = s_by_pos.get(k_pos, [])
        k_summary = g_by_pos.get(k_pos, [])

        # Try matching the closest Kaikki sense by lexical overlap to get sense-specific countability/grammar tags
        matched_tags: list[str] = []
        if k_senses:
            o_toks = token_set(s["definition"])
            best_score = 0
            for ks in k_senses:
                kt = ks.get("grammar_tags") or []
                if not kt:
                    continue
                overlap = len(o_toks & token_set(ks.get("gloss", "")))
                if overlap > best_score:
                    best_score = overlap
                    matched_tags = list(kt)

        # For nouns, fall back to Kaikki noun-level countability profile (e.g., n[C], n[U]) when overlap is 0
        if pos == "noun":
            tags_to_add = matched_tags or k_summary
            for tag in tags_to_add:
                if tag not in s["grammar_tags"]:
                    s["grammar_tags"].append(tag)
        elif pos in ("adjective", "adjective satellite"):
            # Only add explicit attributive / predicate / immediately postnominal if confirmed on matched sense
            for tag in matched_tags:
                if tag in ("attributive", "predicate", "immediately postnominal") and tag not in s["grammar_tags"]:
                    s["grammar_tags"].append(tag)
        elif pos == "verb" and not s["grammar_tags"]:
            for tag in (matched_tags or k_summary):
                if tag not in s["grammar_tags"]:
                    s["grammar_tags"].append(tag)


def fetch_oewn_info(oewn_cur: sqlite3.Cursor, word: str) -> dict[str, Any]:
    """Query Open English WordNet 2026 SQLite ordered by tagcount DESC, sensenum ASC."""
    senses_rows = oewn_cur.execute(
        """
        SELECT se.senseid, sy.synsetid, p.pos, sy.definition, se.sensenum, se.tagcount
        FROM words w
        JOIN senses se ON se.wordid = w.wordid
        JOIN synsets sy ON sy.synsetid = se.synsetid
        JOIN poses p ON p.posid = sy.posid
        WHERE w.word = ?
        ORDER BY COALESCE(se.tagcount, 0) DESC, COALESCE(se.sensenum, 999) ASC, se.senseid ASC
        """,
        (word,),
    ).fetchall()

    senses = []
    examples = []
    usages = []
    seen_synset = set()
    seen_ex = set()

    for senseid, synsetid, pos, definition, sensenum, tagcount in senses_rows:
        if synsetid in seen_synset:
            continue
        seen_synset.add(synsetid)

        # Per-sense verb frames -> derive vi / vt / v[link]
        sense_frame_rows = oewn_cur.execute(
            """
            SELECT vf.frameid, vf.frame
            FROM senses_vframes sv
            JOIN words w ON w.wordid = sv.wordid
            JOIN vframes vf ON vf.frameid = sv.frameid
            WHERE w.word = ? AND sv.synsetid = ?
            """,
            (word, synsetid),
        ).fetchall()
        frame_ids = {fid for fid, _ in sense_frame_rows}
        sense_vframes = [f for _, f in sense_frame_rows]

        grammar_tags: list[str] = []
        if pos == "verb":
            has_vt = bool(frame_ids & VT_FRAME_IDS)
            has_vi = bool(frame_ids & VI_FRAME_IDS)
            has_link = bool(frame_ids & VLINK_FRAME_IDS)
            if has_vt:
                grammar_tags.append("vt")
            if has_vi:
                grammar_tags.append("vi")
            if has_link and not (has_vt or has_vi):
                grammar_tags.append("v[link]")
        elif pos in ("adjective", "adjective satellite"):
            adj_rows = oewn_cur.execute(
                """
                SELECT DISTINCT sa.positionid
                FROM senses_adjpositions sa
                JOIN words w ON w.wordid = sa.wordid
                WHERE w.word = ? AND sa.synsetid = ?
                """,
                (word, synsetid),
            ).fetchall()
            for (pid,) in adj_rows:
                if pid in ADJ_POS_LABELS:
                    grammar_tags.append(ADJ_POS_LABELS[pid])

        senses.append(
            {
                "oewn_senseid": senseid,
                "synset_id": synsetid,
                "pos": pos,
                "grammar_tags": grammar_tags,
                "sensenum": sensenum,
                "tagcount": tagcount or 0,
                "definition": definition,
                "vframes": sense_vframes,
                "source": "Open English WordNet",
            }
        )
        for (sample,) in oewn_cur.execute(
            "SELECT sample FROM samples WHERE synsetid = ?", (synsetid,)
        ):
            s_clean = sample.strip()
            if s_clean and s_clean not in seen_ex:
                seen_ex.add(s_clean)
                examples.append(s_clean)
        for (u,) in oewn_cur.execute(
            "SELECT usagenote FROM usages WHERE synsetid = ?", (synsetid,)
        ):
            if u and u.strip() not in usages:
                usages.append(u.strip())

    ipas = [
        r[0]
        for r in oewn_cur.execute(
            """
            SELECT DISTINCT pr.pronunciation
            FROM words w
            JOIN lexes_pronunciations lp ON lp.wordid = w.wordid
            JOIN pronunciations pr ON pr.pronunciationid = lp.pronunciationid
            WHERE w.word = ?
            ORDER BY CASE WHEN lp.variety = 'US' THEN 0 ELSE 1 END
            LIMIT 2
            """,
            (word,),
        )
    ]

    vframes = [
        r[0]
        for r in oewn_cur.execute(
            """
            SELECT DISTINCT vf.frame
            FROM words w
            JOIN senses_vframes sv ON sv.wordid = w.wordid
            JOIN vframes vf ON vf.frameid = sv.frameid
            WHERE w.word = ?
            LIMIT 4
            """,
            (word,),
        )
    ]

    synonyms = [
        r[0]
        for r in oewn_cur.execute(
            """
            SELECT DISTINCT w2.word
            FROM words w1
            JOIN senses s1 ON s1.wordid = w1.wordid
            JOIN senses s2 ON s2.synsetid = s1.synsetid
            JOIN words w2 ON w2.wordid = s2.wordid
            WHERE w1.word = ? AND w2.word != ?
            LIMIT 8
            """,
            (word, word),
        )
    ]

    antonyms = [
        r[0]
        for r in oewn_cur.execute(
            """
            SELECT DISTINCT w2.word
            FROM words w1
            JOIN lexrelations lr ON lr.word1id = w1.wordid
            JOIN relations rel ON rel.relationid = lr.relationid
            JOIN words w2 ON w2.wordid = lr.word2id
            WHERE w1.word = ? AND rel.relation = 'antonym'
            LIMIT 5
            """,
            (word,),
        )
    ]

    derivations = [
        r[0]
        for r in oewn_cur.execute(
            """
            SELECT DISTINCT w2.word
            FROM words w1
            JOIN lexrelations lr ON lr.word1id = w1.wordid
            JOIN relations rel ON rel.relationid = lr.relationid
            JOIN words w2 ON w2.wordid = lr.word2id
            WHERE w1.word = ? AND rel.relation = 'derivation' AND w2.word != ?
            ORDER BY LENGTH(w2.word)
            LIMIT 10
            """,
            (word, word),
        )
    ]

    return {
        "ipa": ipas,
        "senses": senses,
        "examples": examples,
        "usages": usages,
        "vframes": vframes,
        "synonyms": synonyms,
        "antonyms": antonyms,
        "derivations": derivations,
    }


SUFFIX_WORD_COMPAT: dict[str, tuple[str, ...]] = {
    "-able/-ible": ("abl", "ibl"),
    "-age": ("age",),
    "-al": ("al",),
    "-ar": ("ar",),
    "-ary/-ory": ("ar", "or"),
    "-ate": ("at",),
    "-cle/-acle": ("cl", "cul"),
    "-cy/-acy": ("cy", "cie"),
    "-ed": ("ed",),
    "-ence/-ance": ("enc", "anc"),
    "-ent/-ant": ("ent", "ant"),
    "-er/-or": ("er", "or"),
    "-ful": ("ful",),
    "-ic/-ical": ("ic",),
    "-ify": ("if",),
    "-ile": ("il",),
    "-ing": ("ing",),
    "-ion/-ation": ("ion",),
    "-ism": ("ism",),
    "-ist": ("ist",),
    "-ity": ("it",),
    "-ive": ("iv",),
    "-ize/-ise": ("iz", "is"),
    "-less": ("less",),
    "-let/-et": ("let", "et"),
    "-ly": ("ly",),
    "-ment": ("ment",),
    "-ness": ("ness",),
    "-ous": ("ous",),
    "-ure": ("ur",),
    "-y": ("y",),
}


def suffix_compatible_with_word(word: str, skey: str, word_pos_set: set[str]) -> bool:
    """Verify that a candidate suffix is actually reflected in the surface English word (not inherited from a sibling)."""
    if skey == "-er/-or" and (word.endswith("fer") or "fer" in word and not (word.endswith("er") or word.endswith("or"))):
        return False
    if skey == "-er/-or" and not (word.endswith("er") or word.endswith("or") or word.endswith("ers") or word.endswith("ors")):
        return False
    if skey == "-ly" and word_pos_set and "adverb" not in word_pos_set and "adv" not in word_pos_set and "adjective" not in word_pos_set and "adj" not in word_pos_set:
        return False
    if skey == "-ize/-ise" and (word.endswith("cise") or ("verb" not in word_pos_set and not ("iz" in word))):
        return False
    if skey == "-ure" and word_pos_set and "noun" not in word_pos_set:
        return False
    if skey == "-ile" and not word.endswith("ile"):
        return False
    if skey == "-ity" and not (word.endswith("ity") or word.endswith("ities")):
        return False
    if skey == "-ent/-ant" and not ("ent" in word or "ant" in word):
        return False
    if skey == "-ence/-ance" and not ("enc" in word or "anc" in word):
        return False
    patterns = SUFFIX_WORD_COMPAT.get(skey)
    if not patterns:
        return True
    # Check that the suffix marker appears after the first 2 characters of the word
    tail = word[2:]
    return any(p in tail for p in patterns)


def suffix_is_part_of_root(word: str, end: str, roots: list[dict[str, str]], ancestors: list[tuple[str, str, float]]) -> bool:
    """Tell a real suffix from a word ending that belongs to the root (con-sent, com-pile, criter-ion)."""
    if end == "ise" and word.endswith(("mise", "vise", "prise", "cise", "guise", "spise")):
        return True
    if end in ("ent", "ant") and word.endswith("ment") or end == "ist" and word.endswith("sist"):
        return True
    greek_endings = {"al": ("αλον", "αλος", "αλλος"), "ile": ("ιλος",), "ion": ("ιον",)}.get(end, ())
    if greek_endings and any("Greek" in lang and strip_accents(term).endswith(greek_endings) for lang, term, _d in ancestors):
        return True
    if end not in ("ent", "ant", "ile", "ive", "ure", "al"):
        return False
    for root in roots:
        lang, lemma = root["key"].split(":", 1)
        stem = re.sub(r"(io|eo|or|us|um|is|o|a)$", "", lemma) if lang == "latin" else ""
        at = word.find(stem) if len(stem) >= 3 else -1
        if at >= 0 and at + len(stem) > len(word) - len(end):
            return True
    return False


def analyze_word_morphology(
    word: str,
    etym_cur: sqlite3.Cursor,
    morphynet: dict[str, list[tuple[str, str, str]]],
    oewn_derivations: list[str],
    word_pos_set: set[str] | None = None,
) -> dict[str, Any]:
    """Extract prefix/root/suffix morphology and lineage using etymology-db + MorphyNet + OEWN links."""
    pos_set = word_pos_set or set()
    prefixes: list[dict[str, str]] = []
    suffixes: list[dict[str, str]] = []
    roots: list[dict[str, str]] = []
    compounds: list[str] = []
    pie_roots: list[str] = []
    lineage: list[str] = []
    doublets_related_en: list[str] = []

    seen_prefix_keys: set[str] = set()
    seen_suffix_keys: set[str] = set()
    seen_root_keys: set[tuple[str, str]] = set()

    def note_source(parts: list[dict[str, Any]], key: str, source: str) -> None:
        """Remember that a second place gives a part that is already listed."""
        part = next((p for p in parts if p["key"] == key), None)
        if part and source != part["source"] and source not in part.setdefault("also", []):
            part["also"].append(source)

    def add_prefix(raw_token: str, lang: str, source: str) -> None:
        norm = clean_morpheme_token(raw_token)
        key = PREFIX_ALIAS_MAP.get(norm)
        if key == "bi-" and lang in ENGLISH_STAGES and lang != "English":
            key = "be-"  # Old and Middle English bi- is be-, not Latin bi- "two"
        if not key:
            return
        if key in seen_prefix_keys:
            note_source(prefixes, key, source)
            return
        seen_prefix_keys.add(key)
        meta = PREFIX_GLOSSARY[key]
        prefixes.append(
            {
                "key": key,
                "canonical": meta["canonical"],
                "raw": raw_token,
                "lang": meta["origin"],
                "meaning": meta["meaning"],
                "source": source,
            }
        )

    def add_suffix(raw_token: str, lang: str, source: str) -> None:
        norm = clean_morpheme_token(raw_token)
        key = SUFFIX_ALIAS_MAP.get(norm)
        if not key:
            return
        if not suffix_compatible_with_word(word, key, pos_set):
            return
        if key in seen_suffix_keys:
            note_source(suffixes, key, source)
            return
        seen_suffix_keys.add(key)
        meta = SUFFIX_GLOSSARY[key]
        suffixes.append(
            {
                "key": key,
                "canonical": meta["canonical"],
                "raw": raw_token,
                "lang": lang,
                "pos_effect": meta["pos_effect"],
                "meaning": meta["meaning"],
                "source": source,
            }
        )

    def add_root(lang: str, raw_term: str, source: str) -> None:
        lang_norm, lemma = normalize_classical_lemma(lang, raw_term)
        if lang_norm == "latin" and (lang_norm, lemma) not in ROOT_FAMILY_GLOSSARY:
            for verb in latin_verb_lemmas(lemma):  # file infinitives under the verb: cavere -> caveo
                if etym_cur.execute("SELECT 1 FROM etym WHERE lang = 'Latin' AND term = ? LIMIT 1", (verb,)).fetchone():
                    lemma = raw_term = LATIN_STEM_CANONICAL.get(verb, verb)
                    break
        if len(lemma or "") < 2 or not any(ch.isalpha() for ch in lemma):  # some source rows hold only "()"
            return
        if lemma == "cum":  # the preposition behind the prefix com-
            return
        # Avoid accidentally recording a pure prefix/suffix or the English word itself as classical root
        if clean_morpheme_token(raw_term) in PREFIX_ALIAS_MAP or clean_morpheme_token(raw_term) in SUFFIX_ALIAS_MAP:
            return
        # Unify French 'bris' with Old French 'brisier' canonical key
        if (lang_norm, lemma) == ("french", "bris"):
            lang_norm, lemma = "old french", "brisier"
        key = (lang_norm, lemma)
        if key in seen_root_keys:
            return
        seen_root_keys.add(key)
        if key in ROOT_FAMILY_GLOSSARY:
            meta = ROOT_FAMILY_GLOSSARY[key]
            roots.append(
                {
                    "key": f"{lang_norm}:{lemma}",
                    "canonical": meta["canonical"],
                    "classical": meta["classical"],
                    "meaning": meta["meaning"],
                    "source": source,
                }
            )
        else:
            roots.append(
                {
                    "key": f"{lang_norm}:{lemma}",
                    "canonical": f"{lang}: {raw_term}",
                    "classical": f"{lang} {raw_term}",
                    "meaning": "",
                    "source": source,
                }
            )

    # 1) Unwind English derivational chain via MorphyNet (e.g., productivity -> productive -> produce; homosexual -> sexual -> sex)
    en_stems: list[str] = [word]
    mn_suffix_stack: list[str] = []
    cur_w = word
    visited_mn = {cur_w}
    while cur_w in morphynet and len(en_stems) < 4:
        # Prefer entries whose base is a clean English stem (length >= 3)
        candidates = [c for c in morphynet[cur_w] if len(c[0]) >= 3]
        if not candidates:
            break
        candidates.sort(key=lambda x: (0 if x[2] == "suffix" else 1, -len(x[0])))
        base, affix, kind = candidates[0]
        if kind == "prefix":
            add_prefix(affix, "English", "MorphyNet")
        elif kind == "suffix":
            mn_suffix_stack.append(affix)
        if base not in visited_mn:
            visited_mn.add(base)
            en_stems.append(base)
            cur_w = base
        else:
            break
    # Add unwound suffixes in natural inner-to-outer order (e.g. -ive then -ity)
    for aff in reversed(mn_suffix_stack):
        add_suffix(aff, "English", "MorphyNet")

    # 2) Also consider shorter OEWN derivational stem (e.g., recipient -> receive, permissible -> permit, emission -> emit)
    shorter_oewn_bases = [
        d.lower()
        for d in oewn_derivations
        if len(d) < len(word) and len(d) >= 4 and d.isalpha() and d.lower()[:3] == word[:3]
    ]
    for b in shorter_oewn_bases[:2]:
        if b not in en_stems:
            en_stems.append(b)

    # 2b) If word itself is an -ed / -ing / -ly / -s participle or derived surface form absent in etymology-db,
    #     push its stripped English verb/adj base stem so etymology-db resolves it (e.g., contained->contain, reverting->revert).
    if not lookup_etym_rows(etym_cur, "English", word):
        stripped_cands: list[tuple[str, str | None]] = []
        if word.endswith("ed") and len(word) > 5:
            st = word[:-2]
            stripped_cands.extend([(st, "-ed"), (st + "e", "-ed")])
            if len(st) >= 2 and st[-1] == st[-2]:
                stripped_cands.append((st[:-1], "-ed"))
        elif word.endswith("ing") and len(word) > 6:
            st = word[:-3]
            stripped_cands.extend([(st, "-ing"), (st + "e", "-ing")])
            if len(st) >= 2 and st[-1] == st[-2]:
                stripped_cands.append((st[:-1], "-ing"))
        elif word.endswith("ly") and len(word) > 5:
            st = word[:-2]
            stripped_cands.extend([(st, "-ly"), (st[:-1] + "y" if st.endswith("i") else st, "-ly")])
        elif word.endswith("s") and not word.endswith("ss") and len(word) > 4:
            stripped_cands.append((word[:-1], None))
        for cand_base, sfx_tok in stripped_cands:
            if len(cand_base) >= 3 and lookup_etym_rows(etym_cur, "English", cand_base):
                if cand_base not in en_stems:
                    en_stems.append(cand_base)
                if sfx_tok:
                    add_suffix(sfx_tok, "English", f"stem_strip ({word}->{cand_base})")
                break

    # 3) Multi-hop BFS over etymology-db starting from English word (and English stems)
    queue: deque[tuple[str, str, int, str]] = deque()
    visited_nodes: set[tuple[str, str]] = set()

    for idx, stem in enumerate(en_stems):
        queue.append(("English", stem, 0 if idx == 0 else 1, "direct" if idx == 0 else f"stem:{stem}"))

    classical_candidates: list[tuple[str, str, float]] = []
    affix_components_found = False

    while queue:
        lang, term, depth, origin_tag = queue.popleft()
        norm_key = (lang.lower(), strip_accents(term).lower())
        if norm_key in visited_nodes or depth > 4:
            continue
        visited_nodes.add(norm_key)

        rows = first_etymology(lang, lookup_etym_rows(etym_cur, lang, term))
        if not rows:
            continue

        # Capture PIE roots, English doublets/related, and lineage
        for rt, rl, rterm, _rtid, _pos, _gt, _pt, _ppos in rows:
            if rt == "has_root" and rl == "Proto-Indo-European" and rterm:
                if rterm not in pie_roots:
                    pie_roots.append(rterm)
            if depth == 0 and rt in ("doublet_with", "etymologically_related_to") and rl == "English" and rterm:
                if (
                    rterm.lower() != word
                    and not rterm.startswith("-")
                    and not rterm.endswith("-")
                    and rterm not in doublets_related_en
                    and len(doublets_related_en) < 6
                ):
                    doublets_related_en.append(rterm)
            if depth <= 2 and origin_tag == "direct" and rt in (
                "inherited_from",
                "borrowed_from",
                "derived_from",
                "learned_borrowing_from",
            ) and rl and rterm:
                step = f"{rl}: {rterm}"
                if step not in lineage and len(lineage) < 8:
                    lineage.append(step)

        # If we reached a known canonical classical root (e.g., Latin:specio/specula, pono, solvo, caedo),
        # record it directly and do NOT descend into its homograph/pre-Latin sub-affixes.
        if lang in CLASSICAL_LANGS:
            cur_norm_lang, cur_norm_lem = normalize_classical_lemma(lang, term)
            if (cur_norm_lang, cur_norm_lem) in ROOT_FAMILY_GLOSSARY:
                add_root(lang, term, f"etymology-db ({lang}:{term})")
                continue

        # Check explicit compounds or affixes on this node
        affix_items = extract_affix_groups(rows)

        # Pure English compound (e.g., airway = air + way, nostril = nose + thirl)
        if depth == 0 and lang == "English":
            comp_parts = [rterm for rt, rl, rterm in affix_items if rt == "compound_of" and rl == "English"]
            if len(comp_parts) >= 2:
                compounds = comp_parts
            elif all(rt == "has_affix" and rl == "English" for rt, rl, _ in affix_items) and len(affix_items) == 2:
                p1, p2 = affix_items[0][2], affix_items[1][2]
                if not is_prefix_token(p1, "") and not is_suffix_token(p2, "") and not p1.startswith("-") and not p2.startswith("-"):
                    compounds = [p1, p2]

        # Extract prefix / suffix / classical root from affix groups.
        # If a macron-stripped Latin homograph node (e.g. Latin:relego) emits BOTH short 'legō' and long 'lēgō',
        # disambiguate using the accented Latin term that led here (e.g. relēgō/relēgātus -> lēgō; sēligō -> legō).
        affix_terms_lower = {rterm.strip().lower() for _, _, rterm in affix_items if rterm}
        has_both_lego_homographs = ("legō" in affix_terms_lower and "lēgō" in affix_terms_lower)
        prefer_long_lego = bool(
            "lēg" in term.lower()
            or any("lēg" in ct.lower() for _, ct, _ in classical_candidates if ct)
            or word.endswith("legate")
        )

        group_types = {r[5]: r[0] for r in rows if r[5]}
        for rt, rl, rterm in affix_items:
            if not rterm:
                continue
            if has_both_lego_homographs and rl == "Latin":
                rt_low = rterm.strip().lower()
                if prefer_long_lego and rt_low == "legō":
                    continue
                if not prefer_long_lego and rt_low == "lēgō":
                    continue
            src = f"etymology-db ({lang}:{term})"
            if is_prefix_token(rterm, rt):
                add_prefix(rterm, rl or lang, src)
                affix_components_found = True
            elif is_suffix_token(rterm, rt):
                # Only trust suffixes from English layer or immediate borrowed classical noun/adj (depth <= 1),
                # avoiding verb inflectional endings on deep Latin roots.
                if depth <= 1:
                    add_suffix(rterm, rl or lang, src)
                    affix_components_found = True
            elif rl == "English" and rt in ("has_prefix_with_root", "has_affix") and rterm.lower() != word:
                # Follow English sub-stem (e.g., subjective -> subject, respective -> respect, homosexual -> sexual)
                sub_clean = rterm.strip("-").lower()
                if len(sub_clean) >= 3:
                    queue.append(("English", sub_clean, depth + 1, f"en_affix:{sub_clean}"))
            elif rl in CLASSICAL_LANGS:
                # If this classical term is already a known canonical root (e.g., pono, solvo, prehendo, caedo),
                # treat it directly as the root instead of splitting into archaic pre-Latin sub-roots (e.g., po- + sino).
                lang_n, lem_n = normalize_classical_lemma(rl, rterm)
                if (lang_n, lem_n) in ROOT_FAMILY_GLOSSARY:
                    add_root(rl, rterm, src)
                    affix_components_found = True
                else:
                    sub_rows = lookup_etym_rows(etym_cur, rl, rterm)
                    sub_affixes = extract_affix_groups(sub_rows)
                    has_deeper_prefix = any(is_prefix_token(t, r) for r, _, t in sub_affixes)
                    if has_deeper_prefix and depth < 4:
                        queue.append((rl, rterm, depth + 1, origin_tag))
                    else:
                        add_root(rl, lem_n if lang_n == "latin" else rterm, src)
                        affix_components_found = True

        # Continue BFS upstream to Latin / Greek / French ancestors to find hidden classical affixes & roots.
        # CRITICAL:
        # 1. Never expand prefix/suffix tokens or sideways `group_related_root` clusters.
        # 2. If a node already has direct ancestral edges (inherited_from / borrowed_from / derived_from)
        #    to a classical language, NEVER follow cross-language `etymologically_related_to` edges on that node
        #    (fixes Old French 'grief' inherited_from Latin 'gravis' vs sideways etymologically_related_to 'levis').
        # 3. A word that has an origin of its own does not come from the words its entry merely mentions
        #    (Latin habeō mentions capiō; English kin, from Old English cynn, mentions Latin genus).
        # 4. Only descend into Middle English when no direct classical ancestor is already listed.
        has_direct_classical = any(
            rl in CLASSICAL_LANGS and rt in ANCESTRAL_RELTYPES and group_types.get(pt) != "group_related_root"
            for rt, rl, rterm, _rtid, _pos, _gt, pt, _ppos in rows
            if rterm and rl
        )
        if lang in ENGLISH_STAGES:
            has_own_origin = not has_direct_classical and any(
                rt in ANCESTRAL_RELTYPES and rl in NATIVE_LANGS for rt, rl, *_ in rows
            )
        else:
            has_own_origin = bool(affix_items) or any(rt in ANCESTRAL_RELTYPES and rterm for rt, _rl, rterm, *_ in rows)
        if depth < 4 and not is_prefix_token(term, "") and not is_suffix_token(term, ""):
            cur_norm_lang, cur_norm_lem = normalize_classical_lemma(lang, term)
            cur_is_terminal_root = (cur_norm_lang, cur_norm_lem) in ROOT_FAMILY_GLOSSARY and lang in CLASSICAL_LANGS
            if not cur_is_terminal_root:
                before: tuple[str, str] | None = None  # the classical ancestor named just before a mention
                step = 0.0  # within one entry, each further ancestor is a little older than the one before
                past_prehistory = False
                for rt, rl, rterm, _rtid, _pos, _gt, pt, _ppos in rows:
                    if not rterm or not rl:
                        continue
                    if rt in ANCESTRAL_RELTYPES and rl in ("Proto-Indo-European", "Proto-Italic"):
                        past_prehistory = True  # mentions from here on are cognates
                    if rt not in WALKABLE_RELTYPES:
                        continue
                    # Skip sideways cognate / related-word clusters
                    if group_types.get(pt) == "group_related_root":
                        continue
                    # Never queue a prefix or suffix node for upstream expansion
                    if is_prefix_token(rterm, rt) or is_suffix_token(rterm, rt):
                        continue
                    if rt == "etymologically_related_to" and (has_own_origin or past_prehistory):
                        continue
                    if rl in CLASSICAL_LANGS:
                        # When a non-Latin node (e.g. Old French 'grief') already has a direct inherited/borrowed/derived
                        # ancestor (Latin 'gravis'), skip cross-language `etymologically_related_to` (Latin 'levis').
                        if rt == "etymologically_related_to" and has_direct_classical and lang != rl and not (
                            lang == "English" and "Latin" in rl
                        ):
                            continue
                        # Avoid jumping sideways across languages via loose etymologically_related_to
                        if lang in CLASSICAL_LANGS and rt == "etymologically_related_to":
                            if ("Latin" in lang and "Latin" not in rl) or ("Greek" in lang and "Greek" not in rl):
                                continue
                            t_a = strip_accents(term).lower()
                            t_b = strip_accents(rterm).lower()
                            if len(t_b) > len(t_a) + 3 or (t_a[:2] != t_b[:2] and t_b not in LATIN_STEM_CANONICAL):
                                continue
                        # "From Latin optiō, from optō": the word mentioned next is the base of the one before
                        is_base = (
                            rt == "etymologically_related_to"
                            and before is not None
                            and before[0] == rl
                            and strip_accents(before[1]).lower()[:2] == strip_accents(rterm).lower()[:2]
                        )
                        if rt in ANCESTRAL_RELTYPES:
                            step += 0.01
                            before = (rl, rterm)
                        if rt in ANCESTRAL_RELTYPES:
                            age = step
                        elif (
                            "Latin" in lang
                            and "Latin" in rl
                            and len(rterm) <= len(term)
                            and strip_accents(term).lower()[:3] == strip_accents(rterm).lower()[:3]
                        ):
                            age = 0.5  # a Latin word without an origin of its own names its base: petītiō -> petō
                        else:
                            age = step + 0.005 if is_base else 0
                        classical_candidates.append((rl, rterm, depth + 1 + age))
                        queue.append((rl, rterm, depth + 1, origin_tag))
                    elif not has_direct_classical and rl in ("Middle English", "Old English") and rt in ("inherited_from", "derived_from") and depth < 2:
                        queue.append((rl, rterm, depth + 1, origin_tag))

    # 4) Fallback root capture for words with classical ancestors that had no explicit affix split
    #    (e.g., sequence -> Latin:sequor, clause -> Latin:claudo, ponder -> Latin:pendo, marvel -> Latin:miror, alienate -> Latin:alienus)
    if not roots and not compounds:
        # Prefer known Latin/Greek root families first, else deepest Latin/Greek ancestor
        prioritized = []
        for order, (rl, rterm, d) in enumerate(classical_candidates):
            ln, lem = normalize_classical_lemma(rl, rterm)
            in_gloss = (ln, lem) in ROOT_FAMILY_GLOSSARY
            is_core_lang = rl in ("Latin", "Ancient Greek")
            prioritized.append((0 if in_gloss else 1, 0 if is_core_lang else 1, -d, order, rl, rterm))
        prioritized.sort()
        if prioritized:
            *_rank, rl, rterm = prioritized[0]
            add_root(rl, rterm, f"etymology-db (ancestor {rl}:{rterm})")

    # 5) Check for a classical prefix omitted in a Latin entry (e.g., Latin:recipio -> capio)
    #    Only triggers when we ALREADY verified a Latin root AND a Latin ancestor begins with prefix + root stem.
    has_latin_root = any(r["key"].startswith("latin:") for r in roots)
    if has_latin_root and not prefixes:
        latin_root_stems = [r["key"].split(":", 1)[1][:3] for r in roots if r["key"].startswith("latin:")]
        for rl, rterm, _d in classical_candidates:
            if "Latin" not in rl:
                continue
            low = strip_accents(rterm).lower()
            for pfx, pkey in CLASSICAL_PREFIX_CANDIDATES:
                if low.startswith(pfx) and len(low) - len(pfx) >= 4:
                    rem = low[len(pfx):]
                    # Verify remainder aligns with the Latin root's initial consonant/stem (prevents false hits like colaphus -> col-)
                    stem_match = any(rem.startswith(st[:1]) for st in latin_root_stems)
                    if stem_match and word.startswith(pfx[:2]):
                        add_prefix(pfx + "-", "Latin", f"prefix_stem_alignment ({rl}:{rterm})")
                        break
            if prefixes:
                break

    if word.endswith(("ary", "ory")) and {"-y", "-ary/-ory"} <= seen_suffix_keys:
        suffixes = [s for s in suffixes if s["key"] != "-y"]  # advis-ory, not advis-or-y

    # 6) Check productive English Latinate suffix if word clearly carries one not yet captured
    if roots and not suffixes:
        for end, skey in SURFACE_SUFFIX_RULES:
            if word.endswith(end) and len(word) - len(end) >= (3 if end == "ment" else 4):
                if suffix_is_part_of_root(word, end, roots, classical_candidates):
                    continue
                # Guard: '-eive' (conceive, perceive, receive, deceive) is the Latin root -cipere/-capere, NOT suffix -ive
                if end == "ive" and word.endswith("eive"):
                    continue
                if end == "al" and word in ("trial", "loyal", "royal", "rival"):
                    continue
                if suffix_compatible_with_word(word, skey, pos_set):
                    add_suffix("-" + end, "English/Latin", "surface_suffix_alignment")
                    break

    # Clean mutually redundant Latin root pairs (only when etymologically superseded;
    # lego vs lex is now disambiguated accurately via accented lēg vs leg above!)
    root_keys_set = {r["key"] for r in roots}
    if "latin:caedo" in root_keys_set and "latin:cado" in root_keys_set:
        roots = [r for r in roots if r["key"] != "latin:cado"]
    if "latin:libro" in root_keys_set and "latin:libero" in root_keys_set:
        roots = [r for r in roots if r["key"] != "latin:libero"]
    if "latin:specio" in root_keys_set and "latin:spes" in root_keys_set:
        roots = [r for r in roots if r["key"] != "latin:spes"]
    if "latin:lego" in root_keys_set and "latin:lex" in root_keys_set:
        # Fallback disambiguation if both entered via different hops
        has_long_leg = any("lēg" in ct.lower() for _, ct, _ in classical_candidates if ct) or word.endswith("legate")
        drop_key = "latin:lego" if has_long_leg else "latin:lex"
        roots = [r for r in roots if r["key"] != drop_key]

    # Determine morphology type
    if compounds:
        morph_type = "compound"
    elif len(roots) >= 2 and not prefixes and not suffixes:
        morph_type = "classical_compound"
    elif prefixes or suffixes:
        morph_type = "affixed"
    elif roots or pie_roots:
        morph_type = "simplex_root"
    else:
        morph_type = "simplex"

    # Keep roots concise: deduplicate and prefer known glossary roots if multiple noisy forms appeared
    if len(roots) > 2:
        gloss_roots = [r for r in roots if r["meaning"]]
        if gloss_roots:
            roots = gloss_roots[:2]
        else:
            roots = roots[:2]

    compounds = [c.split("#", 1)[0] for c in compounds]  # "lay#Etymology 3" -> "lay"

    return {
        "morphology_type": morph_type,
        "prefixes": prefixes,
        "roots": roots,
        "suffixes": suffixes,
        "compounds": compounds,
        "pie_roots": pie_roots[:2],
        "lineage": lineage,
        "doublets_related_en": doublets_related_en,
    }


def pick_best_examples(
    word: str,
    oewn_examples: list[str],
    simple_examples: list[str],
    kaikki_examples: list[str] | None = None,
    limit: int = 2,
) -> list[dict[str, str]]:
    """Select clean, natural example sentences strictly containing the target word (or its inflection)."""
    candidates: list[tuple[int, int, int, str, str]] = []
    seen = set()
    # Match target word or close inflection (e.g., precede -> preceding/preceded, conceive -> conceived, marvel -> marvelled)
    stem = word[:-1] if word.endswith("e") and len(word) >= 5 else word
    pattern = re.compile(rf"\b{re.escape(stem)}[a-z]{{0,4}}\b", re.I)

    sources = [
        (0, "Simple English Wiktionary", simple_examples),
        (1, "Open English WordNet", oewn_examples),
        (2, "Wiktionary (Kaikki)", kaikki_examples or []),
    ]
    for src_rank, src, ex_list in sources:
        for ex in ex_list:
            clean = re.sub(r"\s+", " ", ex).strip()
            low = clean.lower()
            if not clean or low in seen or len(clean) < 12 or len(clean) > 200:
                continue
            if not pattern.search(low):
                continue
            seen.add(low)
            is_sentence = 0 if len(clean.split()) >= 5 else 1
            candidates.append((is_sentence, src_rank, abs(len(clean) - 75), clean, src))

    candidates.sort(key=lambda x: (x[0], x[1], x[2]))
    return [{"sentence": c[3], "source": c[4]} for c in candidates[:limit]]


def pick_best_senses(
    oewn_senses: list[dict],
    simple_senses: list[dict],
    kaikki_info: dict[str, Any] | None = None,
    limit: int = 4,
) -> list[dict[str, Any]]:
    """Return OEWN senses strictly ranked by (tagcount DESC, sensenum ASC), plus Simple English / Kaikki fallback."""
    out: list[dict[str, Any]] = []
    seen_def = set()
    # Keep ALL OEWN senses in frequency order (caller slices for display; SQLite stores full list for WSD)
    for s in oewn_senses:
        key = s["definition"].lower()[:45]
        if key not in seen_def:
            seen_def.add(key)
            out.append(s)
    # Append Simple English Wiktionary plain glosses as supplemental entries (sensenum=None, tagcount=None)
    added_simple = 0
    for s in simple_senses:
        if added_simple >= 2:
            break
        d = s["definition"]
        if len(d) <= 180 and not d.lower().startswith("something that is "):
            key = d.lower()[:45]
            if key not in seen_def:
                seen_def.add(key)
                out.append(
                    {
                        "oewn_senseid": None,
                        "synset_id": None,
                        "pos": s["pos"],
                        "grammar_tags": [],
                        "sensenum": None,
                        "tagcount": None,
                        "definition": d,
                        "vframes": [],
                        "source": s["source"],
                    }
                )
                added_simple += 1
    # Fallback to Kaikki Standard English senses when both OEWN and Simple English had no senses (e.g., stallholder)
    if not out and kaikki_info:
        for pos, ks_list in (kaikki_info.get("senses_by_pos") or {}).items():
            summary_tags = (kaikki_info.get("grammar_by_pos") or {}).get(pos, [])
            for ks in ks_list[:3]:
                g = ks.get("gloss", "").strip()
                if g:
                    out.append(
                        {
                            "oewn_senseid": None,
                            "synset_id": None,
                            "pos": pos,
                            "grammar_tags": ks.get("grammar_tags") or summary_tags,
                            "sensenum": None,
                            "tagcount": None,
                            "definition": g,
                            "vframes": [],
                            "source": "Wiktionary (Kaikki)",
                        }
                    )
    return out


def save_to_sqlite(records: list[dict[str, Any]]) -> None:
    if OUT_SQLITE.exists():
        OUT_SQLITE.unlink()
    conn = sqlite3.connect(OUT_SQLITE)
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word TEXT UNIQUE NOT NULL,
            ceec_level INTEGER,
            ceec_pos TEXT,
            sample_group TEXT,
            ipa TEXT,
            grammar_profile TEXT,
            morphology_type TEXT,
            pie_roots TEXT,
            lineage TEXT,
            synonyms TEXT,
            antonyms TEXT,
            derivatives TEXT,
            vframes TEXT,
            usages TEXT
        );
        CREATE TABLE morphemes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL,
            mkey TEXT NOT NULL,
            canonical TEXT NOT NULL,
            classical TEXT,
            meaning TEXT,
            pos_effect TEXT,
            UNIQUE(kind, mkey)
        );
        CREATE TABLE word_morphemes (
            word_id INTEGER NOT NULL,
            morpheme_id INTEGER NOT NULL,
            raw_form TEXT,
            source TEXT,
            PRIMARY KEY (word_id, morpheme_id),
            FOREIGN KEY (word_id) REFERENCES words(id),
            FOREIGN KEY (morpheme_id) REFERENCES morphemes(id)
        );
        CREATE TABLE senses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word_id INTEGER NOT NULL,
            synset_id INTEGER,
            pos TEXT,
            grammar_tags TEXT,
            sensenum INTEGER,
            tagcount INTEGER,
            definition TEXT,
            vframes TEXT,
            source TEXT,
            FOREIGN KEY (word_id) REFERENCES words(id)
        );
        CREATE INDEX idx_senses_word_freq ON senses(word_id, tagcount DESC, sensenum ASC);
        CREATE INDEX idx_senses_synset ON senses(synset_id);
        CREATE TABLE examples (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word_id INTEGER NOT NULL,
            sentence TEXT,
            source TEXT,
            FOREIGN KEY (word_id) REFERENCES words(id)
        );
        """
    )

    morpheme_ids: dict[tuple[str, str], int] = {}

    def get_or_insert_morpheme(kind: str, mkey: str, canonical: str, classical: str, meaning: str, pos_effect: str) -> int:
        k = (kind, mkey)
        if k in morpheme_ids:
            return morpheme_ids[k]
        cur.execute(
            "INSERT OR IGNORE INTO morphemes (kind, mkey, canonical, classical, meaning, pos_effect) VALUES (?,?,?,?,?,?)",
            (kind, mkey, canonical, classical, meaning, pos_effect),
        )
        mid = cur.execute("SELECT id FROM morphemes WHERE kind=? AND mkey=?", (kind, mkey)).fetchone()[0]
        morpheme_ids[k] = mid
        return mid

    for r in records:
        cur.execute(
            """
            INSERT INTO words (word, ceec_level, ceec_pos, sample_group, ipa, grammar_profile, morphology_type, pie_roots, lineage, synonyms, antonyms, derivatives, vframes, usages)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                r["word"],
                r["ceec_level"],
                json.dumps(r["ceec_pos"], ensure_ascii=False),
                r["sample_group"],
                r["ipa"],
                json.dumps(r.get("grammar_profile", {}), ensure_ascii=False),
                r["morphology"]["morphology_type"],
                json.dumps(r["morphology"]["pie_roots"], ensure_ascii=False),
                json.dumps(r["morphology"]["lineage"], ensure_ascii=False),
                json.dumps(r["usage"]["synonyms"], ensure_ascii=False),
                json.dumps(r["usage"]["antonyms"], ensure_ascii=False),
                json.dumps(r["usage"]["derivatives"], ensure_ascii=False),
                json.dumps(r["usage"]["vframes"], ensure_ascii=False),
                json.dumps(r["usage"]["usages"], ensure_ascii=False),
            ),
        )
        wid = cur.lastrowid
        for p in r["morphology"]["prefixes"]:
            mid = get_or_insert_morpheme("prefix", p["key"], p["canonical"], p["lang"], p["meaning"], "")
            cur.execute("INSERT OR IGNORE INTO word_morphemes VALUES (?,?,?,?)", (wid, mid, p["raw"], p["source"]))
        for rt in r["morphology"]["roots"]:
            mid = get_or_insert_morpheme("root", rt["key"], rt["canonical"], rt["classical"], rt["meaning"], "")
            cur.execute("INSERT OR IGNORE INTO word_morphemes VALUES (?,?,?,?)", (wid, mid, rt["classical"], rt["source"]))
        for s in r["morphology"]["suffixes"]:
            mid = get_or_insert_morpheme("suffix", s["key"], s["canonical"], s["lang"], s["meaning"], s["pos_effect"])
            cur.execute("INSERT OR IGNORE INTO word_morphemes VALUES (?,?,?,?)", (wid, mid, s["raw"], s["source"]))
        for se in r["senses"]:
            cur.execute(
                """
                INSERT INTO senses (word_id, synset_id, pos, grammar_tags, sensenum, tagcount, definition, vframes, source)
                VALUES (?,?,?,?,?,?,?,?,?)
                """,
                (
                    wid,
                    se.get("synset_id"),
                    se["pos"],
                    json.dumps(se.get("grammar_tags", []), ensure_ascii=False),
                    se.get("sensenum"),
                    se.get("tagcount"),
                    se["definition"],
                    json.dumps(se.get("vframes", []), ensure_ascii=False),
                    se["source"],
                ),
            )
        for ex in r["examples"]:
            cur.execute("INSERT INTO examples (word_id, sentence, source) VALUES (?,?,?)", (wid, ex["sentence"], ex["source"]))

    conn.commit()
    conn.close()


def format_breakdown(m: dict[str, Any]) -> str:
    if m["compounds"]:
        return " + ".join(f"`{c}`" for c in m["compounds"]) + " *(compound)*"
    parts = []
    for p in m["prefixes"]:
        parts.append(f"**{p['canonical']}** *(prefix)*")
    for r in m["roots"]:
        parts.append(f"**{r['canonical']}** *(root)*")
    for s in m["suffixes"]:
        parts.append(f"**{s['canonical']}** *(suffix)*")
    if parts:
        return " + ".join(parts)
    if m["pie_roots"]:
        return f"*(simplex; PIE `{m['pie_roots'][0]}`)*"
    return "*(simplex / non-affixed)*"


def generate_markdown_report(records: list[dict[str, Any]], elapsed: float) -> str:
    total = len(records)
    fam_recs = [r for r in records if r["sample_group"] == "family_benchmark"]
    rnd_recs = [r for r in records if r["sample_group"] == "random_benchmark"]

    def stats(subset: list[dict[str, Any]]) -> dict[str, int]:
        return {
            "n": len(subset),
            "has_prefix": sum(1 for r in subset if r["morphology"]["prefixes"]),
            "has_root": sum(1 for r in subset if r["morphology"]["roots"]),
            "has_suffix": sum(1 for r in subset if r["morphology"]["suffixes"]),
            "has_any_morph": sum(
                1
                for r in subset
                if r["morphology"]["prefixes"]
                or r["morphology"]["roots"]
                or r["morphology"]["suffixes"]
                or r["morphology"]["compounds"]
            ),
            "has_def": sum(1 for r in subset if r["senses"]),
            "has_ex": sum(1 for r in subset if r["examples"]),
            "has_usage": sum(
                1
                for r in subset
                if r["usage"]["synonyms"] or r["usage"]["vframes"] or r["usage"]["derivatives"]
            ),
        }

    st_all = stats(records)
    st_fam = stats(fam_recs)
    st_rnd = stats(rnd_recs)

    lines: list[str] = []
    lines.append("# CEEC Level 5–6 英文單字構詞分類與英英例句試作報告（50 字 POC）\n")
    lines.append(
        f"> **全離線執行時間**：`{elapsed:.2f} 秒`（零爬蟲、零付費 API）  \n"
        "> **使用離線資料庫**：`droher/etymology-db`（422 萬筆字源關係 SQLite 索引）＋ `MorphyNet` ＋ `Open English WordNet 2026` ＋ `Kaikki English Wiktionary`（含 `n[C]/n[U]/n[S]/n[P]`、語法標籤與完整例句）＋ `Kaikki Simple English Wiktionary`\n"
    )

    lines.append("## 一、實測覆蓋率與效能總覽\n")
    lines.append("| 測試組別 | 單字數 | 抓出 Prefix | 抓出 Root | 抓出 Suffix | 任一構詞／複合拆解 | 簡明英文解釋 | 例句覆蓋 | 同義詞／衍生詞／句型 |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for label, st in [
        ("**全部 50 字**", st_all),
        ("家族代表組 (30 字)", st_fam),
        ("隨機抽樣組 (20 字)", st_rnd),
    ]:
        n = st["n"]
        lines.append(
            f"| {label} | {n} | {st['has_prefix']}/{n} ({st['has_prefix']*100//n}%) | "
            f"{st['has_root']}/{n} ({st['has_root']*100//n}%) | {st['has_suffix']}/{n} ({st['has_suffix']*100//n}%) | "
            f"{st['has_any_morph']}/{n} ({st['has_any_morph']*100//n}%) | {st['has_def']}/{n} ({st['has_def']*100//n}%) | "
            f"{st['has_ex']}/{n} ({st['has_ex']*100//n}%) | {st['has_usage']}/{n} ({st['has_usage']*100//n}%) |"
        )
    lines.append("")

    # Build Root / Prefix / Suffix taxonomies
    by_root: dict[str, list[dict[str, Any]]] = defaultdict(list)
    root_meta: dict[str, dict[str, str]] = {}
    by_prefix: dict[str, list[dict[str, Any]]] = defaultdict(list)
    prefix_meta: dict[str, dict[str, str]] = {}
    by_suffix: dict[str, list[dict[str, Any]]] = defaultdict(list)
    suffix_meta: dict[str, dict[str, str]] = {}

    for r in records:
        for rt in r["morphology"]["roots"]:
            by_root[rt["key"]].append(r)
            root_meta[rt["key"]] = rt
        for p in r["morphology"]["prefixes"]:
            by_prefix[p["key"]].append(r)
            prefix_meta[p["key"]] = p
        for s in r["morphology"]["suffixes"]:
            by_suffix[s["key"]].append(r)
            suffix_meta[s["key"]] = s

    lines.append("## 二、依「字根（Root）」自動分群結果\n")
    lines.append("### 1. 多字共享字根家族（2 字以上自動聚類）\n")
    lines.append("| 規範字根 | 古典源頭 | 核心意義 | 自動歸入之 CEEC L5–6 單字 |")
    lines.append("| :--- | :--- | :--- | :--- |")
    multi_roots = sorted(
        [(k, v) for k, v in by_root.items() if len(v) >= 2],
        key=lambda x: (-len(x[1]), x[0]),
    )
    for k, items in multi_roots:
        m = root_meta[k]
        wlist = ", ".join(f"`{x['word']}` (L{x['ceec_level']})" for x in items)
        lines.append(f"| **{m['canonical']}** | {m['classical']} | {m['meaning'] or '—'} | {wlist} |")

    lines.append("\n### 2. 單字獨立字根（1 字）\n")
    lines.append("| 單字 (級別) | 規範字根 / 古典源頭 | 核心意義 | 構詞拆解 |")
    lines.append("| :--- | :--- | :--- | :--- |")
    single_roots = sorted(
        [(k, v[0]) for k, v in by_root.items() if len(v) == 1],
        key=lambda x: x[1]["word"],
    )
    for k, item in single_roots:
        m = root_meta[k]
        lines.append(
            f"| `{item['word']}` (L{item['ceec_level']}) | **{m['canonical']}** ({m['classical']}) | "
            f"{m['meaning'] or '—'} | {format_breakdown(item['morphology'])} |"
        )

    compounds_list = [r for r in records if r["morphology"]["compounds"]]
    simplex_list = [r for r in records if not r["morphology"]["roots"] and not r["morphology"]["compounds"]]
    if compounds_list:
        lines.append("\n### 3. 英語複合詞（Compounds）\n")
        for r in compounds_list:
            lines.append(f"- **`{r['word']}`** (L{r['ceec_level']}): {format_breakdown(r['morphology'])}")
    if simplex_list:
        lines.append("\n### 4. 單純詞／非古典詞綴詞（Simplex — 不硬拆，保留真實字源）\n")
        for r in simplex_list:
            lin = " ← ".join(r["morphology"]["lineage"][:3]) or "—"
            lines.append(f"- **`{r['word']}`** (L{r['ceec_level']}): {lin}")

    lines.append("\n---\n")
    lines.append("## 三、依「字首（Prefix）」自動分類索引\n")
    lines.append("| 字首 | 語源 | 核心意義 | 對應單字 |")
    lines.append("| :--- | :--- | :--- | :--- |")
    for k, items in sorted(by_prefix.items(), key=lambda x: (-len(x[1]), x[0])):
        m = prefix_meta[k]
        wlist = ", ".join(f"`{x['word']}`" for x in items)
        lines.append(f"| **{m['canonical']}** | {m['lang']} | {m['meaning']} | {wlist} |")

    lines.append("\n---\n")
    lines.append("## 四、依「字尾（Suffix）」自動分類索引（詞性判斷用）\n")
    lines.append("| 字尾 | 詞性功能 | 核心意義 | 對應單字 |")
    lines.append("| :--- | :---: | :--- | :--- |")
    for k, items in sorted(by_suffix.items(), key=lambda x: (-len(x[1]), x[0])):
        m = suffix_meta[k]
        wlist = ", ".join(f"`{x['word']}`" for x in items)
        lines.append(f"| **{m['canonical']}** | `{m['pos_effect']}` | {m['meaning']} | {wlist} |")

    lines.append("\n---\n")
    lines.append("## 五、50 個單字完整學習卡片（含構詞、簡明英解、用法與例句）\n")
    for idx, r in enumerate(records, 1):
        ipa_str = f" `/{r['ipa']}/`" if r["ipa"] else ""
        pos_str = ", ".join(r["ceec_pos"])
        grp_tag = "家族組" if r["sample_group"] == "family_benchmark" else "隨機組"
        lines.append(f"### {idx}. {r['word']}{ipa_str}  `CEEC L{r['ceec_level']}` · `{pos_str}` · *{grp_tag}*")
        lines.append(f"- **Morphology**: {format_breakdown(r['morphology'])}")
        if r["morphology"]["lineage"]:
            lines.append(f"- **Etymology Path**: `{' ← '.join(r['morphology']['lineage'][:4])}`" + (f" (PIE `{r['morphology']['pie_roots'][0]}`)" if r["morphology"]["pie_roots"] else ""))
        elif r["morphology"]["pie_roots"]:
            lines.append(f"- **PIE Root**: `{r['morphology']['pie_roots'][0]}`")
        if r["senses"]:
            oewn_top = [s for s in r["senses"] if s["source"] == "Open English WordNet"][:3]
            simple_top = [s for s in r["senses"] if s["source"] == "Simple English Wiktionary"][:1]
            lines.append("- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:")
            for s in oewn_top:
                gtag = f" `{'/'.join(s['grammar_tags'])}`" if s.get("grammar_tags") else ""
                freq = f" `[#{s['sensenum']}, freq={s['tagcount']}]`" if s.get("sensenum") is not None else ""
                lines.append(f"  - *({s['pos']})*{gtag}{freq} {s['definition']}")
            for s in simple_top:
                lines.append(f"  - *(Plain English — {s['pos']})* {s['definition']}")
        if r["examples"]:
            lines.append("- **Examples**:")
            for ex in r["examples"]:
                lines.append(f"  - \"{ex['sentence']}\" *— {ex['source']}*")
        else:
            lines.append("- **Examples**: *(No example in OEWN / Simple English — candidate for Standard Wiktionary / Tatoeba supplement)*")
        usage_bits = []
        if r["usage"]["vframes"]:
            usage_bits.append("**Patterns**: " + "; ".join(f"`{vf}`" for vf in r["usage"]["vframes"][:2]))
        if r["usage"]["synonyms"]:
            usage_bits.append("**Synonyms**: " + ", ".join(f"`{s}`" for s in r["usage"]["synonyms"][:5]))
        if r["usage"]["antonyms"]:
            usage_bits.append("**Antonyms**: " + ", ".join(f"`{a}`" for a in r["usage"]["antonyms"][:3]))
        if r["usage"]["derivatives"]:
            usage_bits.append("**Word Family**: " + ", ".join(f"`{d}`" for d in r["usage"]["derivatives"][:5]))
        if r["morphology"]["doublets_related_en"]:
            usage_bits.append("**Etymological Cognates**: " + ", ".join(f"`{c}`" for c in r["morphology"]["doublets_related_en"][:4]))
        if usage_bits:
            lines.append("- **Usage & Links**: " + " | ".join(usage_bits))
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    t0 = time.time()
    selection = json.loads(SELECTION_JSON.read_text(encoding="utf-8"))
    target_set = {x["word"] for x in selection}

    morphynet = load_morphynet()
    simple_wikt = load_simple_wiktionary(target_set)

    etym_conn = sqlite3.connect(ETYM_DB)
    etym_cur = etym_conn.cursor()
    oewn_conn = sqlite3.connect(OEWN_DB)
    oewn_cur = oewn_conn.cursor()
    kaikki_conn = sqlite3.connect(KAIKKI_EN_DB) if KAIKKI_EN_DB.exists() else None
    kaikki_cur = kaikki_conn.cursor() if kaikki_conn else None

    records: list[dict[str, Any]] = []
    for item in selection:
        w = item["word"]
        oewn = fetch_oewn_info(oewn_cur, w)
        kaikki = fetch_kaikki_info(kaikki_cur, w)
        sw = simple_wikt.get(w, {"senses": [], "examples": [], "ipa": [], "etymology_text": None})

        enrich_oewn_senses_with_kaikki(oewn["senses"], kaikki)

        morph = analyze_word_morphology(w, etym_cur, morphynet, oewn["derivations"])
        senses = pick_best_senses(oewn["senses"], sw["senses"], limit=3)
        examples = pick_best_examples(w, oewn["examples"], sw["examples"], kaikki["examples"], limit=2)
        raw_ipa = oewn["ipa"][0] if oewn["ipa"] else (kaikki["ipa"] or (sw["ipa"][0] if sw["ipa"] else ""))
        ipa = raw_ipa.strip().strip("/")

        records.append(
            {
                "word": w,
                "ceec_level": item["ceec_level"],
                "ceec_pos": item["ceec_pos"],
                "sample_group": item["sample_group"],
                "ipa": ipa,
                "grammar_profile": kaikki["grammar_by_pos"],
                "morphology": morph,
                "senses": senses,
                "examples": examples,
                "usage": {
                    "vframes": oewn["vframes"],
                    "usages": oewn["usages"],
                    "synonyms": oewn["synonyms"],
                    "antonyms": oewn["antonyms"],
                    "derivatives": oewn["derivations"],
                },
            }
        )

    etym_conn.close()
    oewn_conn.close()
    if kaikki_conn:
        kaikki_conn.close()

    elapsed = time.time() - t0
    save_to_sqlite(records)
    OUT_JSON.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    report_md = generate_markdown_report(records, elapsed)
    OUT_REPORT.write_text(report_md, encoding="utf-8")

    print(f"Pipeline completed for {len(records)} words in {elapsed:.2f}s!")
    print(f"SQLite: {OUT_SQLITE}")
    print(f"JSON:   {OUT_JSON}")
    print(f"Report: {OUT_REPORT}")


if __name__ == "__main__":
    main()
