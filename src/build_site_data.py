"""Build unified Graduate English Vocabulary SQLite database and export static JSON for GitHub Pages.

Reads all Part I vocabulary questions (section_type = 'vocabulary') across all schools/years from:
  data/processed/past_exams/exam_questions.sqlite

Enriches every vocabulary lemma using our offline Track A databases:
  - droher/etymology-db (SQLite index)
  - MorphyNet (English derivational TSV)
  - Open English WordNet 2026 (SQLite, ranked by tagcount DESC, sensenum ASC)
  - Kaikki Standard English Wiktionary (SQLite: n[C]/n[U]/n[S]/n[P], vt/vi, adj pos, modern examples)
  - Kaikki Simple English Wiktionary (plain English glosses & examples)
  - CEEC 108 Edition 6K Reference Vocabulary List (Level 1-6 badges; all Level 5-6 words are added)

Outputs:
  - data/processed/vocab_master.sqlite
  - assets/vocab_data.json
"""
from __future__ import annotations

import csv
import json
import re
import sqlite3
import sys
import time
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR / "src"))
sys.path.insert(0, str(BASE_DIR / ".agents/skills/exam-vocab-analyzer/scripts"))

import pipeline as pl
from exam_bridge import VERB_QUESTIONS, lemmatize_option, load_verb_questions

EXAM_DB = BASE_DIR / "data/processed/past_exams/exam_questions.sqlite"
CEEC_JSON = BASE_DIR / "data/raw/ceec_108_6k.json"
CORRECTIONS_JSON = BASE_DIR / "src/word_part_corrections.json"
MANUAL_CSV = BASE_DIR / "data/processed/root_review_manual.csv"
OUT_SQLITE = BASE_DIR / "data/processed/vocab_master.sqlite"
OUT_SITE_JSON = BASE_DIR / "assets/vocab_data.json"

STOP_WORDS = {
    "a", "an", "the", "it", "to", "of", "in", "on", "at", "by", "for",
    "up", "out", "off", "down", "back", "through", "with", "between", "about",
    "into", "from", "over", "under", "that", "this", "these", "those",
}

LEMMA_OVERRIDES = {
    "tiro": "tyro",
    "hurdles": "hurdle",
    "rafts": "raft",
    "brillant": "brilliant",  # misprint in NCCU_A_115 Q10; the option keeps the printed spelling
}


# Every word of these reference-list levels joins the word list, whether or not an exam has used it.
IMPORTED_LEVELS = (5, 6)


def load_ceec_levels() -> dict[str, dict[str, Any]]:
    raw = json.loads(CEEC_JSON.read_text(encoding="utf-8"))
    out: dict[str, dict[str, Any]] = {}
    for entry in raw:
        w = entry["Word"].strip().lower().replace("’", "'")
        lvl = int(entry["Level"])
        if w not in out or lvl < out[w]["level"]:
            out[w] = {"level": lvl, "pos": entry.get("PartsOfSpeech", [])}
    return out


def extract_exam_vocab(exam_conn: sqlite3.Connection, oewn_cur: sqlite3.Cursor) -> tuple[list[dict], list[dict], dict[str, list[dict]]]:
    """Extract all exams, Part I vocabulary questions, and lemmatized option occurrences."""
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
            "SELECT id, school, exam, year_roc, year_ad, subject FROM exams ORDER BY school, year_roc"
        )
    ]

    # Load Track B question analyses & option analyses if present in exam_questions.sqlite
    has_qa = bool(
        exam_conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='question_analyses'"
        ).fetchone()
    )
    has_qoa = bool(
        exam_conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='question_option_analyses'"
        ).fetchone()
    )
    qoa_map: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    if has_qoa:
        for r in exam_conn.execute(
            "SELECT question_id, label, text, lemma, is_correct, brief_note FROM question_option_analyses"
        ):
            qoa_map[r[0]][r[1]] = {
                "label": r[1],
                "text": r[2],
                "lemma": r[3],
                "is_correct": bool(r[4]),
                "brief_note": r[5],
            }

    qa_map: dict[str, dict[str, Any]] = {}
    if has_qa:
        columns = {r[1] for r in exam_conn.execute("PRAGMA table_info(question_analyses)")}
        stored_definition = "matched_definition" if "matched_definition" in columns else "NULL"
        for r in exam_conn.execute(
            f"""
            SELECT question_id, model_name, predicted_answer, confidence, needs_human_review,
                   answer_text, answer_lemma, matched_sense_id, matched_synset_id,
                   fallback_usage_note, pos_in_context, collocation_in_stem, context_cue, trap_type,
                   {stored_definition}
            FROM question_analyses
            """
        ):
            qa_map[r[0]] = {
                "model_name": r[1],
                "predicted_answer": r[2],
                "confidence": r[3],
                "needs_human_review": bool(r[4]),
                "answer_text": r[5],
                "answer_lemma": r[6],
                "matched_sense_id": r[7],
                "matched_synset_id": r[8],
                "fallback_usage_note": r[9],
                "pos_in_context": r[10],
                "collocation_in_stem": r[11],
                "context_cue": r[12],
                "trap_type": r[13],
                "stored_definition": r[14],
                "option_notes": qoa_map.get(r[0], {}),
            }

    q_rows = exam_conn.execute(
        """
        SELECT q.id, q.exam_id, q.number, q.section, q.instruction, q.stem, q.answer
        FROM exam_questions q
        JOIN exams e ON e.id = q.exam_id
        WHERE q.section_type = 'vocabulary'
        ORDER BY e.school, e.year_roc, q.number
        """
    ).fetchall()

    questions: list[dict[str, Any]] = []
    word_occurrences: dict[str, list[dict[str, Any]]] = defaultdict(list)
    verb_questions = load_verb_questions()
    if unknown := verb_questions.keys() - {r[0] for r in q_rows}:
        print(f"WARNING: {VERB_QUESTIONS.name}: not vocabulary questions: {', '.join(sorted(unknown))}")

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
                lem = verb_questions.get(qid, {}).get(label) or LEMMA_OVERRIDES.get(lem, lem)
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
                # Multi-word options:
                # - Skip phrasal verbs, idioms, and long phrases (>= 3 words, e.g. 115 Q16-Q18, 114 Q02).
                # - ONLY extract the two key content words from exact 2-word Adv(-ly) + Verb/Adj collocation pairs
                #   (e.g. 115 Q19 'selectively integrates', 115 Q20 'explicitly prescriptive').
                toks = re.findall(r"[A-Za-z]+(?:-[A-Za-z]+)?", clean.lower())
                if (
                    len(toks) == 2
                    and toks[0].endswith("ly")
                    and len(toks[0]) >= 5
                    and toks[1] not in STOP_WORDS
                    and len(toks[1]) >= 4
                ):
                    for tok in toks:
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
            part_sources TEXT,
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
            meaning_source TEXT,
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
        CREATE TABLE question_analyses (
            question_id TEXT PRIMARY KEY REFERENCES exam_questions(id),
            model_name TEXT,
            predicted_answer TEXT,
            confidence TEXT,
            needs_human_review INTEGER NOT NULL DEFAULT 0,
            answer_text TEXT,
            answer_lemma TEXT,
            matched_sense_id INTEGER REFERENCES senses(id),
            matched_synset_id INTEGER,
            fallback_usage_note TEXT,
            pos_in_context TEXT,
            collocation_in_stem TEXT,
            context_cue TEXT,
            trap_type TEXT
        );
        CREATE TABLE question_option_analyses (
            question_id TEXT NOT NULL REFERENCES exam_questions(id),
            label TEXT NOT NULL,
            text TEXT,
            lemma TEXT,
            is_correct INTEGER NOT NULL DEFAULT 0,
            brief_note TEXT,
            PRIMARY KEY (question_id, label)
        );
        CREATE INDEX idx_senses_word_freq ON senses(word_id, tagcount DESC, sensenum ASC);
        CREATE INDEX idx_senses_synset ON senses(synset_id);
        CREATE INDEX idx_wm_morpheme ON word_morphemes(morpheme_id);
        CREATE INDEX idx_occ_word ON word_exam_occurrences(word_id);
        CREATE INDEX idx_occ_q ON word_exam_occurrences(question_id);
        CREATE INDEX idx_qa_synset ON question_analyses(matched_synset_id);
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

    # Neither etymology-db nor MorphyNet gives meanings; say which project file each one comes from.
    added = json.loads(CORRECTIONS_JSON.read_text(encoding="utf-8"))["parts"]
    meaning_sources = defaultdict(lambda: "morpheme_glossary.py（未註明出處）")
    meaning_sources.update({(kind, k): f"人工補充 ({CORRECTIONS_JSON.name})" for kind, keys in added.items() for k in keys})

    def get_or_insert_morpheme(kind: str, mkey: str, canonical: str, classical: str, meaning: str, pos_effect: str) -> int:
        k = (kind, mkey)
        if k in morpheme_ids:
            return morpheme_ids[k]
        cur.execute(
            "INSERT OR IGNORE INTO morphemes (kind, mkey, canonical, classical, meaning, pos_effect, meaning_source) VALUES (?,?,?,?,?,?,?)",
            (kind, mkey, canonical, classical, meaning, pos_effect, meaning_sources[kind, mkey] if meaning else None),
        )
        mid = cur.execute("SELECT id FROM morphemes WHERE kind=? AND mkey=?", (kind, mkey)).fetchone()[0]
        morpheme_ids[k] = mid
        return mid

    for r in records:
        cur.execute(
            """
            INSERT INTO words (word, ceec_level, ipa, grammar_profile, morphology_type, compounds, pie_roots, lineage, part_sources, synonyms, antonyms, derivatives, vframes, usages, exam_count)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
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
                r["morphology"]["part_sources"],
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

    # Populate Track B analyses re-linked to this DB's senses(id) via (answer_lemma, matched_synset_id).
    # Wiktionary senses have no synset_id, so those go by their text, then by matched_sense_id, accepted only when
    # the row still belongs to the same word and part of speech.
    for q in questions:
        qa = q.get("analysis")
        if not qa:
            continue
        resolved_sense_id = None
        hit = None
        if qa.get("matched_synset_id") is not None and qa.get("answer_lemma"):
            hit = cur.execute(
                """
                SELECT s.id, s.definition
                FROM senses s JOIN words w ON w.id = s.word_id
                WHERE w.word = ? AND s.synset_id = ?
                LIMIT 1
                """,
                (qa["answer_lemma"].lower(), qa["matched_synset_id"]),
            ).fetchone()
        elif qa.get("matched_sense_id") is not None and qa.get("answer_lemma"):
            pos_initial = (qa.get("pos_in_context") or "")[:1]
            hit = cur.execute(
                """
                SELECT s.id, s.definition
                FROM senses s JOIN words w ON w.id = s.word_id
                WHERE w.word = ? AND s.synset_id IS NULL AND s.definition = ?
                LIMIT 1
                """,
                (qa["answer_lemma"].lower(), qa.get("stored_definition")),
            ).fetchone()
            hit = hit or cur.execute(
                """
                SELECT s.id, s.definition
                FROM senses s JOIN words w ON w.id = s.word_id
                WHERE s.id = ? AND w.word = ? AND s.synset_id IS NULL AND substr(s.pos, 1, 1) = ?
                """,
                (qa["matched_sense_id"], qa["answer_lemma"].lower(), pos_initial),
            ).fetchone()
            # If autoincrement senses.id shifted after vocabulary list changes, fall back when there is a
            # unique Wiktionary (synset_id IS NULL) sense for that word and part of speech.
            if not hit and pos_initial:
                cands = cur.execute(
                    """
                    SELECT s.id, s.definition
                    FROM senses s JOIN words w ON w.id = s.word_id
                    WHERE w.word = ? AND s.synset_id IS NULL AND substr(s.pos, 1, 1) = ?
                    """,
                    (qa["answer_lemma"].lower(), pos_initial),
                ).fetchall()
                if len(cands) == 1:
                    hit = cands[0]
        if hit:
            resolved_sense_id, qa["matched_definition"] = hit
        elif qa.get("matched_sense_id") is not None:
            print(f"WARNING: {q['id']}: matched sense for '{qa.get('answer_lemma')}' not found; re-align this question")
        cur.execute(
            """
            INSERT OR REPLACE INTO question_analyses VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                q["id"],
                qa.get("model_name"),
                qa.get("predicted_answer"),
                qa.get("confidence"),
                1 if qa.get("needs_human_review") else 0,
                qa.get("answer_text"),
                qa.get("answer_lemma"),
                resolved_sense_id,
                qa.get("matched_synset_id"),
                qa.get("fallback_usage_note"),
                qa.get("pos_in_context"),
                qa.get("collocation_in_stem"),
                qa.get("context_cue"),
                qa.get("trap_type"),
            ),
        )
        for lbl, oa in (qa.get("option_notes") or {}).items():
            cur.execute(
                "INSERT OR REPLACE INTO question_option_analyses VALUES (?,?,?,?,?,?)",
                (
                    q["id"],
                    lbl,
                    oa.get("text"),
                    oa.get("lemma"),
                    1 if oa.get("is_correct") else 0,
                    oa.get("brief_note"),
                ),
            )

    conn.commit()
    conn.close()


def build_dynamic_scope(exams: list[dict]) -> str:
    schools = sorted({e["school"] for e in exams if e.get("school")})
    years = sorted({e["year_roc"] for e in exams if e.get("year_roc")})
    yr_str = f"{years[0]}–{years[-1]} 年" if len(years) >= 2 else (f"{years[0]} 年" if years else "")
    school_str = "、".join(schools) if len(schools) <= 3 else f"{len(schools)} 所大學研究所"
    return f"收錄 {school_str}（{yr_str}）共 {len(exams)} 份研究所英文試卷 · 字彙大題，以及高中英文參考詞彙表 L{IMPORTED_LEVELS[0]}–L{IMPORTED_LEVELS[-1]} 全部單字"


def export_site_json(exams: list[dict], questions: list[dict], records: list[dict[str, Any]]) -> None:
    """Export compact static JSON optimized for client-side instant filtering on GitHub Pages."""
    morphemes_by_kind: dict[str, dict[str, dict[str, Any]]] = {
        "prefix": {},
        "root": {},
        "suffix": {},
    }

    # Precompute which synset_ids were tested as correct answers per word, plus cross-question synset index
    tested_synsets_by_word: dict[str, set[int]] = defaultdict(set)
    answer_qids_by_word: dict[str, list[str]] = defaultdict(list)
    qids_by_synset: dict[int, list[str]] = defaultdict(list)
    for q in questions:
        qa = q.get("analysis")
        if not qa:
            continue
        lem = (qa.get("answer_lemma") or "").strip().lower()
        syn = qa.get("matched_synset_id")
        if lem:
            answer_qids_by_word[lem].append(q["id"])
        if syn is not None:
            qids_by_synset[syn].append(q["id"])
            if lem:
                tested_synsets_by_word[lem].add(syn)

    words_map: dict[str, dict[str, Any]] = {}
    for r in records:
        w = r["word"]
        tested_syns = tested_synsets_by_word.get(w, set())
        all_oewn = [s for s in r["senses"] if s["source"] == "Open English WordNet"]
        # Always include any OEWN sense tested in past exams, plus top 5 by frequency
        oewn_senses = list(all_oewn[:5])
        included_syns = {s.get("synset_id") for s in oewn_senses}
        for s in all_oewn[5:]:
            if s.get("synset_id") in tested_syns and s.get("synset_id") not in included_syns:
                oewn_senses.append(s)
                included_syns.add(s.get("synset_id"))
        # Sort tested senses first when present, preserving tagcount order otherwise
        oewn_senses.sort(key=lambda s: (0 if s.get("synset_id") in tested_syns else 1))

        simple_senses = [s for s in r["senses"] if s["source"] == "Simple English Wiktionary"][:1]
        kaikki_fallback = (
            [s for s in r["senses"] if s["source"] == "Wiktionary (Kaikki)"][:2]
            if not (oewn_senses or simple_senses)
            else []
        )

        compact_senses = [
            {
                "pos": s["pos"],
                "tags": s.get("grammar_tags", []),
                "sensenum": s.get("sensenum"),
                "tagcount": s.get("tagcount"),
                "synset_id": s.get("synset_id"),
                "tested": bool(s.get("synset_id") and s.get("synset_id") in tested_syns),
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
            "is_exam_answer": bool(answer_qids_by_word.get(w)),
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

    morpheme_lists = {}
    for kind in ("root", "prefix", "suffix"):
        items = list(morphemes_by_kind[kind].values())
        for it in items:
            it["words"].sort()
            it["count"] = len(it["words"])
        items.sort(key=lambda x: (-x["count"], 0 if x["meaning"] else 1, x["canonical"].lower()))
        morpheme_lists[kind] = items

    questions_map = {}
    for q in questions:
        q_copy = dict(q)
        qa = q.get("analysis")
        if qa:
            syn = qa.get("matched_synset_id")
            related_qids = [rq for rq in qids_by_synset.get(syn, []) if rq != q["id"]] if syn is not None else []
            q_copy["analysis"] = {
                "answer": qa["predicted_answer"],
                "confidence": qa["confidence"],
                "needs_review": qa["needs_human_review"],
                "answer_lemma": qa["answer_lemma"],
                "matched_synset_id": syn,
                "matched_def": qa.get("matched_definition"),  # set by save_unified_sqlite
                "fallback_note": qa.get("fallback_usage_note"),
                "pos": qa.get("pos_in_context"),
                "collocation": qa.get("collocation_in_stem"),
                "cue": qa.get("context_cue"),
                "trap_type": qa.get("trap_type"),
                "related_qids": related_qids,
                "option_notes": {
                    lbl: oa.get("brief_note", "")
                    for lbl, oa in (qa.get("option_notes") or {}).items()
                },
            }
        questions_map[q["id"]] = q_copy

    schools = sorted({e["school"] for e in exams if e.get("school")})
    analyzed_count = sum(1 for q in questions_map.values() if q.get("analysis"))

    payload = {
        "meta": {
            "title": "Graduate English Vocabulary — Morphology & Past Exam Explorer",
            "scope": build_dynamic_scope(exams),
            "schools": schools,
            "school_count": len(schools),
            "exam_count": len(exams),
            "question_count": len(questions),
            "analyzed_count": analyzed_count,
            "word_count": len(words_map),
            "exam_word_count": sum(1 for x in words_map.values() if x["occurrences"]),
            "imported_levels": list(IMPORTED_LEVELS),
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


def label_part_sources(records: list[dict[str, Any]]) -> None:
    """Rewrite each part's source as `category (detail)`, and sum them up per word in `part_sources`.

    Categories: etymology-db, MorphyNet, 程式推斷 (guessed from spelling), 人工更正 (reviewed fix that
    the sources support), 人工補充 (reviewed fix that they do not state; listed in root_review_manual.csv).
    """
    unsourced = set()
    if MANUAL_CSV.exists():
        with MANUAL_CSV.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                if row["type"] != "字義":
                    unsourced.update((w, row["part"], row["key"]) for w in row["words"].split("、"))

    def label(word: str, kind: str, key: str, raw: str) -> tuple[str, str]:
        name = raw.split(" (", 1)[0]
        if name == "manual correction":
            category = "人工補充" if (word, kind, key) in unsourced else "人工更正"
            return category, f"{category} ({CORRECTIONS_JSON.name})"
        if name in ("etymology-db", "MorphyNet"):
            return name, raw
        if name in ("stem_strip", "surface_suffix_alignment", "prefix_stem_alignment"):
            return "程式推斷", f"程式推斷 ({raw.replace(' (', ': ', 1).rstrip(')')})"
        raise ValueError(f"unknown source {raw!r} for {word}")

    for r in records:
        m, summary = r["morphology"], []
        for kind, field in (("prefix", "prefixes"), ("root", "roots"), ("suffix", "suffixes")):
            for part in m[field]:
                found: dict[str, str] = {}
                for raw in [part["source"], *part.pop("also", [])]:
                    category, text = label(r["word"], kind, part["key"], raw)
                    found.setdefault(category, text)
                if len(found) > 1:
                    found.pop("程式推斷", None)  # a database entry says more than a guess
                part["source"] = " + ".join(found.values())
                summary.append(f"{part['key']}: {' + '.join(found)}")
        if m["compounds"]:  # pipeline.py only takes compounds from the word's own etymology-db entry
            summary.append(f"{' + '.join(m['compounds'])}: etymology-db")
        m["part_sources"] = "; ".join(summary) or None


def apply_word_part_corrections(records: list[dict[str, Any]]) -> None:
    """Apply the reviewed fixes in word_part_corrections.json to the automatically picked word parts."""
    data = json.loads(CORRECTIONS_JSON.read_text(encoding="utf-8"))
    source = f"manual correction ({CORRECTIONS_JSON.name})"
    fields = {"root": "roots", "prefix": "prefixes", "suffix": "suffixes"}
    # Reuse an existing entry where there is one, so the corrected word joins that family unchanged.
    known = {(kind, p["key"]): p for r in records for kind, f in fields.items() for p in r["morphology"][f]}

    def make_part(kind: str, key: str) -> dict[str, str]:
        if (kind, key) in known:
            part = dict(known[kind, key])
        elif key in data["parts"].get(kind, {}):
            part = {"key": key, **data["parts"][kind][key]}
        elif kind == "suffix":
            part = {"key": key, **pl.SUFFIX_GLOSSARY[key]}
        elif kind == "root":
            part = {"key": key, **pl.ROOT_FAMILY_GLOSSARY[tuple(key.split(":", 1))]}
        else:
            raise KeyError(f"unknown {kind} {key!r} in {CORRECTIONS_JSON.name}")
        if kind == "suffix":
            part.update(raw=key, lang="English")
        part["source"] = source
        part.pop("also", None)
        return part

    by_word = {r["word"]: r["morphology"] for r in records}
    for word, fix in data["words"].items():
        m = by_word.get(word)
        if m is None:
            continue
        stale = []
        for kind, f in fields.items():
            for wrong, right in fix.get(kind, {}).items():
                i = next((i for i, p in enumerate(m[f]) if p["key"] == wrong), None)
                if i is None:
                    stale.append(f"{kind} {wrong}")
                else:
                    m[f][i : i + 1] = [make_part(kind, right)] if right else []
        for wrong in fix.get("compound", {}):
            if wrong in m["compounds"]:
                m["compounds"].remove(wrong)
            else:
                stale.append(f"compound {wrong}")
        for kind, f in fields.items():  # parts the sources miss altogether
            for key in fix.get(f"add_{kind}", []):
                if any(p["key"] == key for p in m[f]):
                    stale.append(f"a missing {kind} {key}: it is already there")
                else:
                    m[f].append(make_part(kind, key))
        if "add_suffix_first" in fix:
            m["suffixes"].insert(0, make_part("suffix", fix["add_suffix_first"]))
        for f, k in (("pie_roots", "drop_pie"), ("lineage", "drop_lineage")):
            stale += [f"{f} {x}" for x in fix.get(k, []) if x not in m[f]]
            m[f] = [x for x in m[f] if x not in fix.get(k, [])]
        if stale:
            print(f"WARNING: {CORRECTIONS_JSON.name}: {word} no longer has {', '.join(stale)}")

        if m["compounds"]:
            m["morphology_type"] = "compound"
        elif m["prefixes"] or m["suffixes"]:
            m["morphology_type"] = "affixed"
        elif len(m["roots"]) >= 2:
            m["morphology_type"] = "classical_compound"
        else:
            m["morphology_type"] = "simplex_root" if m["roots"] or m["pie_roots"] else "simplex"


# Sentences that do not belong on a study site, or that are not grammatical ("willing ratify")
UNSUITABLE_EXAMPLE = re.compile(
    r"fuck|shit|gloryhol|bitch|breast|penis|clitor|erotic|masturbat|porn|\brap(?:e|ist)\b|(?:had|hot) sex|sexual stimul"
    r"|whore|slut|hip-grinding|her grapefruits|brassiere back on|willing ratify",
    re.I,
)


def borrow_examples(records: list[dict[str, Any]], oewn_cur: sqlite3.Cursor, kaikki_cur: sqlite3.Cursor) -> None:
    """Give imported words without an example sentence one that the dictionaries print under another entry."""
    missing = {r["word"]: r for r in records if not r["examples"] and r["ceec_level"] in IMPORTED_LEVELS}
    if not missing:
        return
    forms = {w + end: w for w in missing for end in ("", "s")}
    found: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))

    def collect(sentence: str, source: str) -> None:
        if UNSUITABLE_EXAMPLE.search(sentence) or re.search(r"\[|…|\.\.\.", sentence):  # the latter: cut quotations
            return
        plain = set(re.findall(r"[a-zé]+", sentence[:1].lower() + sentence[1:]))
        for token in set(re.findall(r"[a-zé]+", sentence.lower())) & forms.keys():
            # A capital inside the sentence mostly marks a name; keep those only as a last resort.
            found[forms[token]][source if token in plain else "capitalized"].add(sentence)

    for (sample,) in oewn_cur.execute("SELECT sample FROM samples"):
        collect(sample, "oewn")
    for (texts,) in kaikki_cur.execute("SELECT examples_json FROM kaikki_entries WHERE examples_json != '[]'"):
        for text in json.loads(texts):
            collect(text, "kaikki")
    for w, r in missing.items():
        oewn, kaikki, capitalized = (sorted(found[w][s]) for s in ("oewn", "kaikki", "capitalized"))
        picked = pl.pick_best_examples(w, oewn, [], kaikki, limit=2) or pl.pick_best_examples(w, [], [], capitalized, limit=2)
        r["examples"] = [ex for ex in picked if len(ex["sentence"].split()) >= 5]


def unify_part_labels(records: list[dict[str, Any]]) -> None:
    """Show each word part under one name: the reviewed one, else the spelling with the most length marks."""
    reviewed = json.loads(CORRECTIONS_JSON.read_text(encoding="utf-8"))["parts"]
    roots = [rt for r in records for rt in r["morphology"]["roots"]]
    best: dict[str, dict[str, str]] = {}
    for rt in roots:
        marks = len(unicodedata.normalize("NFD", rt["canonical"])) - len(rt["canonical"])
        if rt["key"] not in best or marks > best[rt["key"]]["marks"]:
            best[rt["key"]] = {"marks": marks, **{f: rt[f] for f in ("canonical", "classical", "meaning")}}
    for rt in roots:
        label = reviewed.get("root", {}).get(rt["key"]) or best[rt["key"]]
        rt.update({f: label[f] for f in ("canonical", "classical", "meaning")})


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
    exams, questions, word_occurrences = extract_exam_vocab(exam_conn, oewn_cur)
    target_words = sorted(word_occurrences.keys() | {w for w, v in ceec_levels.items() if v["level"] in IMPORTED_LEVELS})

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
        if w not in word_occurrences:
            for entry in (oewn, sw, kaikki):
                entry["examples"] = [x for x in entry["examples"] if not UNSUITABLE_EXAMPLE.search(x)]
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
                "occurrences": word_occurrences.get(w, []),
            }
        )

    borrow_examples(records, oewn_cur, kaikki_cur)

    exam_conn.close()
    oewn_conn.close()
    etym_conn.close()
    kaikki_conn.close()

    apply_word_part_corrections(records)
    unify_part_labels(records)
    label_part_sources(records)
    save_unified_sqlite(exams, questions, records)
    export_site_json(exams, questions, records)

    elapsed = time.time() - t0
    print(f"\nBuilt Graduate English database for {len(records)} words across {len(questions)} questions ({len(exams)} exams) in {elapsed:.2f}s!")
    print(f"SQLite -> {OUT_SQLITE} ({OUT_SQLITE.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
