"""Build unified NTU Part I Vocabulary SQLite database and export static JSON for GitHub Pages.

Reads all Part I vocabulary questions (section_type = 'vocabulary') from:
  data/processed/past_exams/exam_questions.sqlite

Enriches every vocabulary lemma using our offline Track A databases:
  - droher/etymology-db (SQLite index)
  - MorphyNet (English derivational TSV)
  - Open English WordNet 2026 (SQLite, ranked by tagcount DESC, sensenum ASC)
  - Kaikki Standard English Wiktionary (SQLite: n[C]/n[U]/n[S]/n[P], vt/vi, adj pos, modern examples)
  - Kaikki Simple English Wiktionary (plain English glosses & examples)
  - CEEC 108 Edition 6K Reference Vocabulary List (Level 1-6 badges)

Outputs:
  - data/processed/vocab_ntu.sqlite
  - docs/data/vocab_data.json
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

BASE_DIR = Path("/Users/Jackie/Desktop/English Vocabulary")
sys.path.insert(0, str(BASE_DIR / "src"))
sys.path.insert(0, str(BASE_DIR / ".agents/skills/exam-vocab-analyzer/scripts"))

import pipeline as pl
from exam_bridge import lemmatize_option

EXAM_DB = BASE_DIR / "data/processed/past_exams/exam_questions.sqlite"
CEEC_JSON = BASE_DIR / "data/raw/ceec_108_6k.json"
OUT_SQLITE = BASE_DIR / "data/processed/vocab_ntu.sqlite"
OUT_SITE_JSON = BASE_DIR / "docs/data/vocab_data.json"

STOP_WORDS = {
    "a", "an", "the", "it", "to", "of", "in", "on", "at", "by", "for",
    "up", "out", "off", "down", "back", "through", "with", "between", "about",
    "into", "from", "over", "under", "that", "this", "these", "those",
}

# Preferred spelling canonicalization for rare spelling-variant lemmatizations
LEMMA_OVERRIDES = {
    "tiro": "tyro",
    "hurdles": "hurdle",
    "rafts": "raft",
}


def load_ceec_levels() -> dict[str, dict[str, Any]]:
    raw = json.loads(CEEC_JSON.read_text(encoding="utf-8"))
    out: dict[str, dict[str, Any]] = {}
    for entry in raw:
        w = entry["Word"].strip().lower()
        lvl = int(entry["Level"])
        if w not in out or lvl < out[w]["level"]:
            out[w] = {"level": lvl, "pos": entry.get("PartsOfSpeech", [])}
    return out


def extract_ntu_part1_vocab(exam_conn: sqlite3.Connection, oewn_cur: sqlite3.Cursor) -> tuple[list[dict], list[dict], dict[str, list[dict]]]:
    """Return (exams_list, questions_list, word_occurrences_map)."""
    exams = [
        {
            "id": r[0],
            "school": r[1],
            "exam": r[2],
            "year_roc": r[3],
            "year_ad": r[4],
            "subject": r[5],
        }
        for r in exam_conn.execute(
            "SELECT id, school, exam, year_roc, year_ad, subject FROM exams ORDER BY year_roc"
        )
    ]

    # Check whether Track B question_analyses exists in exam_questions.sqlite
    has_qa = bool(
        exam_conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='question_analyses'"
        ).fetchone()
    )
    qa_map: dict[str, dict[str, Any]] = {}
    if has_qa:
        for r in exam_conn.execute(
            """
            SELECT question_id, predicted_answer, confidence, needs_human_review,
                   answer_lemma, matched_sense_id, matched_synset_id,
                   pos_in_context, collocation_in_stem, context_cue, trap_type
            FROM question_analyses
            """
        ):
            qa_map[r[0]] = {
                "predicted_answer": r[1],
                "confidence": r[2],
                "needs_human_review": bool(r[3]),
                "answer_lemma": r[4],
                "matched_sense_id": r[5],
                "matched_synset_id": r[6],
                "pos_in_context": r[7],
                "collocation_in_stem": r[8],
                "context_cue": r[9],
                "trap_type": r[10],
            }

    q_rows = exam_conn.execute(
        """
        SELECT q.id, q.exam_id, q.number, q.section, q.instruction, q.stem, q.answer
        FROM exam_questions q
        JOIN exams e ON e.id = q.exam_id
        WHERE q.section_type = 'vocabulary'
        ORDER BY e.year_roc, q.number
        """
    ).fetchall()

    questions: list[dict[str, Any]] = []
    word_occurrences: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for qid, exam_id, num, section, instruction, stem, official_answer in q_rows:
        opt_rows = exam_conn.execute(
            "SELECT label, text FROM exam_options WHERE question_id = ? ORDER BY label",
            (qid,),
        ).fetchall()

        options_list = []
        for label, otext in opt_rows:
            clean = otext.strip()
            linked_lemmas: list[str] = []

            if " " not in clean:
                lem = lemmatize_option(clean, set(), oewn_cur)
                lem = LEMMA_OVERRIDES.get(lem, lem)
                if lem:
                    linked_lemmas.append(lem)
                    word_occurrences[lem].append(
                        {
                            "question_id": qid,
                            "exam_id": exam_id,
                            "number": num,
                            "option_label": label,
                            "surface_text": clean,
                            "is_phrase_token": False,
                        }
                    )
            else:
                # Extract high-value academic vocabulary words from multi-word academic phrases (e.g., NTU_115_Q18-Q20)
                toks = re.findall(r"[A-Za-z]+(?:-[A-Za-z]+)?", clean.lower())
                if any(len(t) >= 7 for t in toks):
                    for tok in toks:
                        if tok in STOP_WORDS or len(tok) < 5:
                            continue
                        lem = lemmatize_option(tok, set(), oewn_cur)
                        lem = LEMMA_OVERRIDES.get(lem, lem)
                        if lem and lem not in linked_lemmas:
                            linked_lemmas.append(lem)
                            word_occurrences[lem].append(
                                {
                                    "question_id": qid,
                                    "exam_id": exam_id,
                                    "number": num,
                                    "option_label": label,
                                    "surface_text": clean,
                                    "is_phrase_token": True,
                                }
                            )

            options_list.append(
                {
                    "label": label,
                    "text": clean,
                    "lemmas": linked_lemmas,
                }
            )

        questions.append(
            {
                "id": qid,
                "exam_id": exam_id,
                "number": num,
                "section": section,
                "instruction": instruction,
                "stem": stem,
                "official_answer": official_answer,
                "analysis": qa_map.get(qid),
                "options": options_list,
            }
        )

    return exams, questions, word_occurrences


def save_unified_sqlite(
    exams: list[dict],
    questions: list[dict],
    records: list[dict[str, Any]],
) -> None:
    if OUT_SQLITE.exists():
        OUT_SQLITE.unlink()
    conn = sqlite3.connect(OUT_SQLITE)
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE exams (
            id TEXT PRIMARY KEY,
            school TEXT,
            exam TEXT,
            year_roc INTEGER,
            year_ad INTEGER,
            subject TEXT
        );
        CREATE TABLE exam_questions (
            id TEXT PRIMARY KEY,
            exam_id TEXT NOT NULL REFERENCES exams(id),
            number INTEGER NOT NULL,
            section TEXT,
            instruction TEXT,
            stem TEXT,
            official_answer TEXT
        );
        CREATE TABLE exam_options (
            question_id TEXT NOT NULL REFERENCES exam_questions(id),
            label TEXT NOT NULL,
            text TEXT NOT NULL,
            lemmas_json TEXT,
            PRIMARY KEY (question_id, label)
        );
        CREATE TABLE words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word TEXT UNIQUE NOT NULL,
            ceec_level INTEGER,
            ipa TEXT,
            grammar_profile TEXT,
            morphology_type TEXT,
            compounds TEXT,
            pie_roots TEXT,
            lineage TEXT,
            synonyms TEXT,
            antonyms TEXT,
            derivatives TEXT,
            vframes TEXT,
            usages TEXT,
            exam_count INTEGER NOT NULL DEFAULT 0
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
            word_id INTEGER NOT NULL REFERENCES words(id),
            morpheme_id INTEGER NOT NULL REFERENCES morphemes(id),
            raw_form TEXT,
            source TEXT,
            PRIMARY KEY (word_id, morpheme_id)
        );
        CREATE TABLE senses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word_id INTEGER NOT NULL REFERENCES words(id),
            synset_id INTEGER,
            pos TEXT,
            grammar_tags TEXT,
            sensenum INTEGER,
            tagcount INTEGER,
            definition TEXT,
            vframes TEXT,
            source TEXT
        );
        CREATE TABLE examples (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word_id INTEGER NOT NULL REFERENCES words(id),
            sentence TEXT,
            source TEXT
        );
        CREATE TABLE word_exam_occurrences (
            word_id INTEGER NOT NULL REFERENCES words(id),
            question_id TEXT NOT NULL REFERENCES exam_questions(id),
            option_label TEXT NOT NULL,
            surface_text TEXT NOT NULL,
            is_phrase_token INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (word_id, question_id, option_label)
        );
        CREATE INDEX idx_senses_word_freq ON senses(word_id, tagcount DESC, sensenum ASC);
        CREATE INDEX idx_senses_synset ON senses(synset_id);
        CREATE INDEX idx_wm_morpheme ON word_morphemes(morpheme_id);
        CREATE INDEX idx_occ_word ON word_exam_occurrences(word_id);
        CREATE INDEX idx_occ_q ON word_exam_occurrences(question_id);
        """
    )

    for e in exams:
        cur.execute(
            "INSERT INTO exams VALUES (?,?,?,?,?,?)",
            (e["id"], e["school"], e["exam"], e["year_roc"], e["year_ad"], e["subject"]),
        )
    for q in questions:
        cur.execute(
            "INSERT INTO exam_questions VALUES (?,?,?,?,?,?,?)",
            (q["id"], q["exam_id"], q["number"], q["section"], q["instruction"], q["stem"], q["official_answer"]),
        )
        for o in q["options"]:
            cur.execute(
                "INSERT INTO exam_options VALUES (?,?,?,?)",
                (q["id"], o["label"], o["text"], json.dumps(o["lemmas"], ensure_ascii=False)),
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
            INSERT INTO words (word, ceec_level, ipa, grammar_profile, morphology_type, compounds, pie_roots, lineage, synonyms, antonyms, derivatives, vframes, usages, exam_count)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                r["word"],
                r["ceec_level"],
                r["ipa"],
                json.dumps(r["grammar_profile"], ensure_ascii=False),
                r["morphology"]["morphology_type"],
                json.dumps(r["morphology"]["compounds"], ensure_ascii=False),
                json.dumps(r["morphology"]["pie_roots"], ensure_ascii=False),
                json.dumps(r["morphology"]["lineage"], ensure_ascii=False),
                json.dumps(r["usage"]["synonyms"], ensure_ascii=False),
                json.dumps(r["usage"]["antonyms"], ensure_ascii=False),
                json.dumps(r["usage"]["derivatives"], ensure_ascii=False),
                json.dumps(r["usage"]["vframes"], ensure_ascii=False),
                json.dumps(r["usage"]["usages"], ensure_ascii=False),
                len(r["occurrences"]),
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

        for occ in r["occurrences"]:
            cur.execute(
                "INSERT OR IGNORE INTO word_exam_occurrences VALUES (?,?,?,?,?)",
                (wid, occ["question_id"], occ["option_label"], occ["surface_text"], 1 if occ["is_phrase_token"] else 0),
            )

    conn.commit()
    conn.close()


def export_site_json(exams: list[dict], questions: list[dict], records: list[dict[str, Any]]) -> None:
    """Export compact static JSON optimized for client-side instant filtering on GitHub Pages."""
    morphemes_by_kind: dict[str, dict[str, dict[str, Any]]] = {
        "prefix": {},
        "root": {},
        "suffix": {},
    }

    words_map: dict[str, dict[str, Any]] = {}
    for r in records:
        w = r["word"]
        # Keep top 5 frequency-ranked OEWN senses + 1 Simple English gloss for fast web UI payload
        oewn_senses = [s for s in r["senses"] if s["source"] == "Open English WordNet"][:5]
        simple_senses = [s for s in r["senses"] if s["source"] == "Simple English Wiktionary"][:1]
        kaikki_fallback = [s for s in r["senses"] if s["source"] == "Wiktionary (Kaikki)"][:2] if not (oewn_senses or simple_senses) else []

        compact_senses = [
            {
                "pos": s["pos"],
                "tags": s.get("grammar_tags", []),
                "sensenum": s.get("sensenum"),
                "tagcount": s.get("tagcount"),
                "synset_id": s.get("synset_id"),
                "def": s["definition"],
                "src": "OEWN" if s["source"] == "Open English WordNet" else ("SimpleWikt" if s["source"] == "Simple English Wiktionary" else "Wiktionary"),
            }
            for s in (oewn_senses + simple_senses + kaikki_fallback)
        ]

        m = r["morphology"]
        words_map[w] = {
            "word": w,
            "ceec_level": r["ceec_level"],
            "ipa": r["ipa"],
            "grammar_profile": r["grammar_profile"],
            "morph_type": m["morphology_type"],
            "prefixes": [p["key"] for p in m["prefixes"]],
            "roots": [rt["key"] for rt in m["roots"]],
            "suffixes": [s["key"] for s in m["suffixes"]],
            "compounds": m["compounds"],
            "pie_roots": m["pie_roots"],
            "lineage": m["lineage"][:4],
            "senses": compact_senses,
            "examples": r["examples"],
            "synonyms": r["usage"]["synonyms"][:6],
            "antonyms": r["usage"]["antonyms"][:4],
            "derivatives": r["usage"]["derivatives"][:6],
            "vframes": r["usage"]["vframes"][:3],
            "occurrences": [
                {
                    "qid": occ["question_id"],
                    "exam_id": occ["exam_id"],
                    "label": occ["option_label"],
                    "surface": occ["surface_text"],
                    "is_phrase": occ["is_phrase_token"],
                }
                for occ in r["occurrences"]
            ],
        }

        for p in m["prefixes"]:
            entry = morphemes_by_kind["prefix"].setdefault(
                p["key"],
                {"key": p["key"], "canonical": p["canonical"], "origin": p["lang"], "meaning": p["meaning"], "words": []},
            )
            if w not in entry["words"]:
                entry["words"].append(w)

        for rt in m["roots"]:
            entry = morphemes_by_kind["root"].setdefault(
                rt["key"],
                {"key": rt["key"], "canonical": rt["canonical"], "origin": rt["classical"], "meaning": rt["meaning"], "words": []},
            )
            if w not in entry["words"]:
                entry["words"].append(w)

        for s in m["suffixes"]:
            entry = morphemes_by_kind["suffix"].setdefault(
                s["key"],
                {"key": s["key"], "canonical": s["canonical"], "pos_effect": s["pos_effect"], "meaning": s["meaning"], "words": []},
            )
            if w not in entry["words"]:
                entry["words"].append(w)

    # Sort morphemes by word count DESC, then canonical alphabetically
    morpheme_lists = {}
    for kind in ("root", "prefix", "suffix"):
        items = list(morphemes_by_kind[kind].values())
        for it in items:
            it["words"].sort()
            it["count"] = len(it["words"])
        items.sort(key=lambda x: (-x["count"], 0 if x["meaning"] else 1, x["canonical"].lower()))
        morpheme_lists[kind] = items

    questions_map = {q["id"]: q for q in questions}

    payload = {
        "meta": {
            "title": "NTU Graduate English Vocabulary — Morphology & Past Exam Explorer",
            "scope": "NTU 111–115 碩士班英文(B) Part I Vocabulary",
            "exam_count": len(exams),
            "question_count": len(questions),
            "word_count": len(words_map),
            "root_count": len(morpheme_lists["root"]),
            "prefix_count": len(morpheme_lists["prefix"]),
            "suffix_count": len(morpheme_lists["suffix"]),
            "multi_word_root_count": sum(1 for x in morpheme_lists["root"] if x["count"] >= 2),
        },
        "exams": exams,
        "morphemes": morpheme_lists,
        "words": words_map,
        "questions": questions_map,
    }

    OUT_SITE_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_SITE_JSON.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Exported GitHub Pages JSON -> {OUT_SITE_JSON} ({OUT_SITE_JSON.stat().st_size / 1024:.1f} KB)")


def main() -> None:
    t0 = time.time()
    exam_conn = sqlite3.connect(EXAM_DB)
    oewn_conn = sqlite3.connect(pl.OEWN_DB)
    oewn_cur = oewn_conn.cursor()
    etym_conn = sqlite3.connect(pl.ETYM_DB)
    etym_cur = etym_conn.cursor()
    kaikki_conn = sqlite3.connect(pl.KAIKKI_EN_DB)
    kaikki_cur = kaikki_conn.cursor()

    ceec_levels = load_ceec_levels()
    exams, questions, word_occurrences = extract_ntu_part1_vocab(exam_conn, oewn_cur)
    target_words = sorted(word_occurrences.keys())

    morphynet = pl.load_morphynet()
    simple_wikt = pl.load_simple_wiktionary(set(target_words))

    records: list[dict[str, Any]] = []
    for w in target_words:
        oewn = pl.fetch_oewn_info(oewn_cur, w)
        kaikki = pl.fetch_kaikki_info(kaikki_cur, w)
        sw = simple_wikt.get(w, {"senses": [], "examples": [], "ipa": [], "etymology_text": None})

        pl.enrich_oewn_senses_with_kaikki(oewn["senses"], kaikki)
        word_pos_set = {s["pos"] for s in oewn["senses"]} | set(kaikki["senses_by_pos"].keys())
        morph = pl.analyze_word_morphology(w, etym_cur, morphynet, oewn["derivations"], word_pos_set)
        senses = pl.pick_best_senses(oewn["senses"], sw["senses"], kaikki)
        examples = pl.pick_best_examples(w, oewn["examples"], sw["examples"], kaikki["examples"], limit=2)
        raw_ipa = oewn["ipa"][0] if oewn["ipa"] else (kaikki["ipa"] or (sw["ipa"][0] if sw["ipa"] else ""))
        ipa = raw_ipa.strip().strip("/")

        ceec_info = ceec_levels.get(w)
        records.append(
            {
                "word": w,
                "ceec_level": ceec_info["level"] if ceec_info else None,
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
                "occurrences": word_occurrences[w],
            }
        )

    exam_conn.close()
    oewn_conn.close()
    etym_conn.close()
    kaikki_conn.close()

    save_unified_sqlite(exams, questions, records)
    export_site_json(exams, questions, records)

    elapsed = time.time() - t0
    print(f"\nBuilt NTU Part I database for {len(records)} words across {len(questions)} questions in {elapsed:.2f}s!")
    print(f"SQLite -> {OUT_SQLITE} ({OUT_SQLITE.stat().st_size / 1024:.1f} KB)")

    # Print concise quality stats
    has_p = sum(1 for r in records if r["morphology"]["prefixes"])
    has_r = sum(1 for r in records if r["morphology"]["roots"])
    has_s = sum(1 for r in records if r["morphology"]["suffixes"])
    has_c = sum(1 for r in records if r["morphology"]["compounds"])
    has_any = sum(1 for r in records if r["morphology"]["prefixes"] or r["morphology"]["roots"] or r["morphology"]["suffixes"] or r["morphology"]["compounds"])
    has_def = sum(1 for r in records if r["senses"])
    has_ex = sum(1 for r in records if r["examples"])
    beyond_6k = sum(1 for r in records if r["ceec_level"] is None)
    print(f"Stats: prefix={has_p}, root={has_r}, suffix={has_s}, compound={has_c}, any_morph={has_any}/{len(records)} ({has_any*100/len(records):.1f}%)")
    print(f"       definitions={has_def}/{len(records)} ({has_def*100/len(records):.1f}%), modern_examples={has_ex}/{len(records)} ({has_ex*100/len(records):.1f}%)")
    print(f"       CEEC Beyond-6K (Graduate-only words): {beyond_6k}/{len(records)} ({beyond_6k*100/len(records):.1f}%)")


if __name__ == "__main__":
    main()
