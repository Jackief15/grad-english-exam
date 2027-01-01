"""Build a compact local SQLite index from kaikki.org-dictionary-English.jsonl.gz.

Extracts clean English lexical entries (nouns, verbs, adjectives, adverbs, prepositions, etc.)
with normalized grammatical tags:
  - Nouns:      n[C], n[U], n[S], n[P]
  - Verbs:      vt, vi, v[link]
  - Adjectives: attributive, predicate, immediately postnominal
Plus concise definitions, target-word example sentences, usage notes, IPA, and etymology_text.
"""
from __future__ import annotations

import gzip
import json
import re
import sqlite3
import time
from pathlib import Path

BASE_DIR = Path("/Users/Jackie/Desktop/English Vocabulary")
RAW_GZ = BASE_DIR / "data/raw/kaikki-english.jsonl.gz"
OUT_DB = BASE_DIR / "data/processed/kaikki_english_index.sqlite"

ALLOWED_POS = {"noun", "verb", "adj", "adv", "prep", "conj", "det", "pron", "intj", "num"}
SKIP_SENSE_TAGS = {"form-of", "alt-of", "misspelling", "obsolete", "archaic", "dated", "rare"}

NOUN_TAG_MAP = {
    "countable": "n[C]",
    "uncountable": "n[U]",
    "singular-only": "n[S]",
    "usually-singular": "n[S]",
    "plural-only": "n[P]",
    "plurale-tantum": "n[P]",
    "plural-normally": "n[P]",
}

VERB_TAG_MAP = {
    "transitive": "vt",
    "ditransitive": "vt",
    "intransitive": "vi",
    "ambitransitive": "vt/vi",
    "ergative": "vt/vi",
    "copulative": "v[link]",
}

ADJ_TAG_MAP = {
    "attributive": "attributive",
    "predicative": "predicate",
    "postpositive": "immediately postnominal",
}

WORD_RE = re.compile(r"^[A-Za-z][A-Za-z\-']{0,45}$")


def map_sense_grammar_tags(pos: str, raw_tags: list[str]) -> list[str]:
    tags_set = {t.lower().replace(" ", "-") for t in raw_tags}
    mapped: list[str] = []

    if pos == "noun":
        for k, v in NOUN_TAG_MAP.items():
            if k in tags_set and v not in mapped:
                mapped.append(v)
    elif pos == "verb":
        for k, v in VERB_TAG_MAP.items():
            if k in tags_set:
                if v == "vt/vi":
                    for sub in ("vt", "vi"):
                        if sub not in mapped:
                            mapped.append(sub)
                elif v not in mapped:
                    mapped.append(v)
    elif pos == "adj":
        for k, v in ADJ_TAG_MAP.items():
            if k in tags_set and v not in mapped:
                mapped.append(v)

    return mapped


def extract_head_noun_tags(obj: dict) -> list[str]:
    """Extract English Wiktionary noun countability from head_templates (en-noun / en-plural noun)."""
    mapped: list[str] = []
    for ht in obj.get("head_templates") or []:
        tname = (ht.get("name") or "").lower()
        args = ht.get("args") or {}
        exp = (ht.get("expansion") or "").lower()
        if tname == "en-plural noun" or "plural only" in exp or "plurale tantum" in exp:
            if "n[P]" not in mapped:
                mapped.append("n[P]")
        if "singular only" in exp:
            if "n[S]" not in mapped:
                mapped.append("n[S]")
        if "countable and uncountable" in exp or args.get("1") == "~":
            for tag in ("n[C]", "n[U]"):
                if tag not in mapped:
                    mapped.append(tag)
        elif "usually uncountable" in exp:
            for tag in ("n[U]", "n[C]"):
                if tag not in mapped:
                    mapped.append(tag)
        elif "uncountable" in exp:
            if "n[U]" not in mapped:
                mapped.append("n[U]")
            if "plural " in exp and "n[C]" not in mapped:
                mapped.append("n[C]")
        elif "plural " in exp or tname == "en-noun":
            # In English Wiktionary, bare {{en-noun}} ("word (plural words)") denotes a standard countable noun.
            if "n[C]" not in mapped:
                mapped.append("n[C]")
    return mapped


ARCHAIC_QUOTE_RE = re.compile(
    r"(\bprithee\b|\bthyself\b|\bthou\b|\bthee\b|\bthy\b| / |^(?:Near-)?synonyms?:|^(?:antonyms|hyponyms):|^\d{4},)",
    re.I,
)
PLAY_SPEAKER_RE = re.compile(r"^[A-Z]{3,}:")
YEAR_RE = re.compile(r"\b(1[0-8]\d\d|19[0-4]\d)\b")


def is_clean_modern_example(ex: dict) -> tuple[bool, int]:
    """Return (keep, priority) where priority=0 for usage examples, 1 for modern quotations."""
    txt = re.sub(r"\s+", " ", (ex.get("text") or "")).strip()
    if not txt or len(txt) < 15 or len(txt) > 220:
        return False, 9
    if "ſ" in txt or ARCHAIC_QUOTE_RE.search(txt) or PLAY_SPEAKER_RE.match(txt):
        return False, 9
    ex_type = (ex.get("type") or "").lower()
    if ex_type == "example":
        return True, 0
    # For quotations, reject pre-1950 historical quotes via ref/year when present
    ref = (ex.get("ref") or "")
    if YEAR_RE.search(ref):
        return False, 9
    return True, 1


def build_index() -> None:
    t0 = time.time()
    if not RAW_GZ.exists():
        raise FileNotFoundError(f"Missing {RAW_GZ}")
    if OUT_DB.exists():
        OUT_DB.unlink()

    conn = sqlite3.connect(OUT_DB)
    cur = conn.cursor()
    cur.execute("PRAGMA synchronous = OFF;")
    cur.execute("PRAGMA journal_mode = MEMORY;")
    cur.execute("PRAGMA temp_store = MEMORY;")

    cur.execute(
        """
        CREATE TABLE kaikki_entries (
            word TEXT NOT NULL,
            pos TEXT NOT NULL,
            grammar_summary TEXT,
            ipa TEXT,
            etymology_text TEXT,
            senses_json TEXT,
            examples_json TEXT
        )
        """
    )

    batch = []
    scanned = 0
    kept = 0

    with gzip.open(RAW_GZ, "rt", encoding="utf-8") as f:
        for line in f:
            scanned += 1
            if scanned % 200000 == 0:
                print(f"  scanned {scanned:,} entries, kept {kept:,} ({time.time() - t0:.1f}s)...")
            obj = json.loads(line)
            pos = (obj.get("pos") or "").lower()
            if pos not in ALLOWED_POS:
                continue
            word_raw = (obj.get("word") or "").strip()
            if not WORD_RE.match(word_raw):
                continue
            word = word_raw.lower()

            raw_senses = obj.get("senses") or []
            if not raw_senses:
                continue

            head_noun_tags = extract_head_noun_tags(obj) if pos == "noun" else []
            summary_tags: list[str] = list(head_noun_tags)
            clean_senses = []
            example_candidates: list[tuple[int, str]] = []
            seen_ex = set()

            for s in raw_senses:
                s_tags = [t.lower().replace(" ", "-") for t in (s.get("tags") or [])]
                # Skip pure inflection/form-of/archaic-only senses
                if s.get("form_of") or s.get("alt_of"):
                    continue
                if any(t in SKIP_SENSE_TAGS for t in s_tags):
                    continue
                glosses = s.get("glosses") or []
                if not glosses:
                    continue
                gloss = glosses[0].strip()
                if not gloss or len(gloss) > 260:
                    continue

                g_tags = map_sense_grammar_tags(pos, s_tags)
                for gt in g_tags:
                    if gt not in summary_tags:
                        summary_tags.append(gt)

                if len(clean_senses) < 8:
                    clean_senses.append(
                        {
                            "gloss": gloss,
                            "grammar_tags": g_tags,
                        }
                    )

                for ex in s.get("examples") or []:
                    keep, prio = is_clean_modern_example(ex)
                    if not keep:
                        continue
                    txt = re.sub(r"\s+", " ", (ex.get("text") or "")).strip()
                    low = txt.lower()
                    if low not in seen_ex:
                        seen_ex.add(low)
                        example_candidates.append((prio, txt))

            example_candidates.sort(key=lambda x: x[0])
            examples = [txt for _, txt in example_candidates[:6]]

            if not clean_senses:
                continue

            ipa = ""
            for snd in obj.get("sounds") or []:
                if snd.get("ipa"):
                    ipa = snd["ipa"].strip().strip("/")
                    break

            etym_text = (obj.get("etymology_text") or "").strip()[:600]

            batch.append(
                (
                    word,
                    pos,
                    json.dumps(summary_tags, ensure_ascii=False),
                    ipa,
                    etym_text,
                    json.dumps(clean_senses, ensure_ascii=False),
                    json.dumps(examples, ensure_ascii=False),
                )
            )
            kept += 1
            if len(batch) >= 20000:
                cur.executemany(
                    "INSERT INTO kaikki_entries VALUES (?,?,?,?,?,?,?)", batch
                )
                batch.clear()

    if batch:
        cur.executemany("INSERT INTO kaikki_entries VALUES (?,?,?,?,?,?,?)", batch)
        batch.clear()

    conn.commit()
    print(f"Scanned {scanned:,} entries, kept {kept:,} in {time.time() - t0:.1f}s. Indexing...")
    cur.execute("CREATE INDEX idx_kaikki_word_pos ON kaikki_entries(word, pos);")
    conn.commit()
    conn.close()
    print(f"Done in {time.time() - t0:.1f}s -> {OUT_DB} ({OUT_DB.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    build_index()
