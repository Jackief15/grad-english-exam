"""Track B bridge between exam_questions.sqlite and Track A vocabulary SQLite.

Commands:
  verbs    - List questions whose options are all verb forms, or record that they test the base verbs (--set).
  prepare  - Export unanswered/targeted exam questions with grounded candidate senses from Track A DB.
  import   - Validate LLM analysis JSON against Track A senses & exam_questions, then store in SQLite.
  summary  - Print Track B analysis stats and cross-question links (same sense / same synset / same root).
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_OEWN = Path(__file__).resolve().parents[4] / "data" / "raw" / "oewn-base-2026-sqlite-3.1.0.sqlite"
# {question_id: {option label: base verb}}, read by `prepare` and by src/build_site_data.py
VERB_QUESTIONS = Path(__file__).resolve().parents[4] / "data" / "processed" / "verb_questions.json"


def load_verb_questions() -> dict[str, dict[str, str]]:
    return json.loads(VERB_QUESTIONS.read_text(encoding="utf-8")) if VERB_QUESTIONS.exists() else {}


def verb_base(text: str, oewn_cur: sqlite3.Cursor) -> str | None:
    """Base form of a one-word verb form ('enhanced' -> 'enhance', 'hit' -> 'hit'), or None if it cannot be a verb."""
    form = text.strip().lower()
    if not re.fullmatch(r"[a-z]+(-[a-z]+)?", form):
        return None

    def is_verb(word: str) -> bool:
        return bool(
            oewn_cur.execute(
                "SELECT 1 FROM words w JOIN lexes l ON l.wordid = w.wordid WHERE w.word = ? AND l.posid = 'v' LIMIT 1", (word,)
            ).fetchone()
        )

    row = oewn_cur.execute(
        """
        SELECT w.word FROM morphs m JOIN lexes_morphs lm ON lm.morphid = m.morphid JOIN words w ON w.wordid = lm.wordid
        WHERE m.morph = ? AND lm.posid = 'v' ORDER BY w.word = m.morph DESC, LENGTH(w.word) DESC LIMIT 1
        """,
        (form,),
    ).fetchone()
    if row:
        return row[0].lower()

    candidates: list[str] = []
    for ending in ("ed", "ing", "es", "s"):
        if form.endswith(ending) and len(form) - len(ending) >= 2 and not (ending == "s" and form.endswith("ss")):
            stem = form[: -len(ending)]
            if ending in ("ed", "es") and stem.endswith("i"):
                candidates.append(stem[:-1] + "y")
            if ending in ("ed", "ing"):
                candidates.append(stem + "e")  # before the bare stem: hoped -> hope, not hop (that is hopped)
            candidates.append(stem)
            if ending in ("ed", "ing") and len(stem) > 2 and stem[-1] == stem[-2]:
                candidates.append(stem[:-1])
    return next((c for c in [*candidates, form] if is_verb(c)), None)


def lemmatize_option(text: str, vocab_words: set[str], oewn_cur: sqlite3.Cursor | None) -> str:
    """Resolve an exam option string to its lowercase headword lemma (preserving standalone adj/n headwords like 'distinguished')."""
    clean = re.sub(r"[^A-Za-z'\-\s]", "", text).strip().lower()
    if not clean or " " in clean:
        return clean
    if clean in vocab_words:
        return clean

    # Check if the exact surface form is already a standalone headword in OEWN (e.g., 'distinguished', 'fascinating', 'stepping')
    if oewn_cur is not None:
        direct = oewn_cur.execute("SELECT word FROM words WHERE word = ? LIMIT 1", (clean,)).fetchone()
        if direct:
            return direct[0].lower()

    # Check OEWN morphs table (irregulars like went->go, disruptions->disruption, etc.)
    if oewn_cur is not None:
        row = oewn_cur.execute(
            """
            SELECT w.word
            FROM morphs m
            JOIN lexes_morphs lm ON lm.morphid = m.morphid
            JOIN words w ON w.wordid = lm.wordid
            WHERE m.morph = ?
            ORDER BY LENGTH(w.word) ASC
            LIMIT 1
            """,
            (clean,),
        ).fetchone()
        if row:
            return row[0].lower()

    # Lightweight regular English inflection fallbacks
    candidates: list[str] = []
    if clean.endswith("ies") and len(clean) > 4:
        candidates.append(clean[:-3] + "y")
    if clean.endswith("ied") and len(clean) > 4:
        candidates.append(clean[:-3] + "y")
    if clean.endswith("es") and len(clean) > 3:
        candidates.extend([clean[:-2], clean[:-1]])
    if clean.endswith("s") and not clean.endswith("ss") and len(clean) > 3:
        candidates.append(clean[:-1])
    if clean.endswith("ing") and len(clean) > 5:
        stem = clean[:-3]
        candidates.extend([stem, stem + "e"])
        if len(stem) >= 2 and stem[-1] == stem[-2]:
            candidates.append(stem[:-1])
    if clean.endswith("ed") and len(clean) > 4:
        stem = clean[:-2]
        candidates.extend([stem, stem + "e"])
        if len(stem) >= 2 and stem[-1] == stem[-2]:
            candidates.append(stem[:-1])

    for cand in candidates:
        if cand in vocab_words:
            return cand
    if oewn_cur is not None:
        for cand in candidates:
            hit = oewn_cur.execute("SELECT word FROM words WHERE word = ? LIMIT 1", (cand,)).fetchone()
            if hit:
                return hit[0].lower()
    return clean


def ensure_track_b_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS question_analyses (
            question_id TEXT PRIMARY KEY REFERENCES exam_questions(id),
            model_name TEXT NOT NULL,
            predicted_answer TEXT NOT NULL,
            confidence TEXT NOT NULL,
            needs_human_review INTEGER NOT NULL DEFAULT 0,
            answer_text TEXT NOT NULL,
            answer_lemma TEXT NOT NULL,
            matched_sense_id INTEGER,
            matched_synset_id INTEGER,
            fallback_usage_note TEXT,
            pos_in_context TEXT NOT NULL,
            collocation_in_stem TEXT NOT NULL,
            context_cue TEXT NOT NULL,
            trap_type TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            matched_definition TEXT
        );

        CREATE TABLE IF NOT EXISTS question_option_analyses (
            question_id TEXT NOT NULL REFERENCES exam_questions(id),
            label TEXT NOT NULL,
            text TEXT NOT NULL,
            lemma TEXT NOT NULL,
            is_correct INTEGER NOT NULL,
            brief_note TEXT NOT NULL,
            PRIMARY KEY (question_id, label)
        );

        CREATE INDEX IF NOT EXISTS idx_qa_lemma ON question_analyses(answer_lemma);
        CREATE INDEX IF NOT EXISTS idx_qa_sense ON question_analyses(matched_sense_id);
        CREATE INDEX IF NOT EXISTS idx_qa_synset ON question_analyses(matched_synset_id);
        """
    )
    # Senses without a synset_id are found again by their text, because sense ids shift when words are added or changed
    if "matched_definition" not in {r[1] for r in conn.execute("PRAGMA table_info(question_analyses)")}:
        conn.execute("ALTER TABLE question_analyses ADD COLUMN matched_definition TEXT")
    conn.commit()


def extract_cloze_excerpt(passage_text: str, q_num: int, window: int = 380) -> str:
    token = f"{{{{{q_num}}}}}"
    idx = passage_text.find(token)
    if idx == -1:
        return passage_text[: window * 2]
    start = max(0, idx - window)
    end = min(len(passage_text), idx + len(token) + window)
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(passage_text) else ""
    return prefix + passage_text[start:end].strip() + suffix


def cmd_verbs(args: argparse.Namespace) -> None:
    exam_conn = sqlite3.connect(f"{Path(args.exam_db).resolve().as_uri()}?mode=ro", uri=True)
    oewn_cur = sqlite3.connect(args.oewn_db).cursor()
    known = load_verb_questions()

    def options_of(qid: str) -> list[tuple[str, str]]:
        return exam_conn.execute("SELECT label, text FROM exam_options WHERE question_id = ? ORDER BY label", (qid,)).fetchall()

    if args.set:
        for qid in args.set:
            options = options_of(qid)
            bases = {label: verb_base(text, oewn_cur) for label, text in options}
            if not options or None in bases.values():
                raise SystemExit(f"{qid}: not every option is a verb form: {dict(options)} -> {bases}. Nothing was saved.")
            known[qid] = bases
        lines = [f"  {json.dumps(q)}: {json.dumps(v)}" for q, v in sorted(known.items())]
        VERB_QUESTIONS.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")
        print(f"Recorded {len(args.set)} question(s) in {VERB_QUESTIONS.name}. Rebuild with src/build_site_data.py, then run prepare.")
        return

    rows = exam_conn.execute(
        f"SELECT id, stem FROM exam_questions WHERE section_type = ? AND exam_id IN ({','.join('?' * len(args.exam_id))}) ORDER BY exam_id, number",
        (args.section, *args.exam_id),
    ).fetchall()
    shown = 0
    for qid, stem in rows:
        options = options_of(qid)
        bases = [verb_base(text, oewn_cur) for _, text in options]
        if None in bases or all(b == text.strip().lower() for b, (_, text) in zip(bases, options)):
            continue
        shown += 1
        print(f"{qid}{'  [recorded]' if qid in known else ''}: {stem or '(cloze)'}")
        print("   " + "  ".join(f"({label}) {text} -> {base}" for (label, text), base in zip(options, bases)))
    print(f"{shown} of {len(rows)} questions have only verb forms as options. Record the ones that test the verbs with --set.")


def cmd_prepare(args: argparse.Namespace) -> None:
    exam_conn = sqlite3.connect(args.exam_db)
    vocab_conn = sqlite3.connect(args.vocab_db)
    oewn_conn = sqlite3.connect(args.oewn_db) if Path(args.oewn_db).exists() else None
    oewn_cur = oewn_conn.cursor() if oewn_conn else None

    ensure_track_b_tables(exam_conn)

    vocab_words = {r[0].lower() for r in vocab_conn.execute("SELECT word FROM words")}
    # build_site_data.py already linked each one-word option to its headword (hurdles -> hurdle, tyros -> tyro)
    linked: dict[tuple[str, str], str] = {}
    if vocab_conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'word_exam_occurrences'").fetchone():
        linked = {
            (qid, label): word
            for qid, label, word in vocab_conn.execute(
                """
                SELECT o.question_id, o.option_label, w.word
                FROM word_exam_occurrences o JOIN words w ON w.id = o.word_id
                WHERE o.is_phrase_token = 0
                """
            )
        }

    where_clauses = ["1=1"]
    params: list[Any] = []
    if args.section:
        where_clauses.append("q.section_type = ?")
        params.append(args.section)
    if args.question_id:
        where_clauses.append(f"q.id IN ({','.join('?' * len(args.question_id))})")
        params += args.question_id
    if args.exam_id:
        where_clauses.append("q.exam_id = ?")
        params.append(args.exam_id)
    if not args.include_analyzed:
        where_clauses.append("q.id NOT IN (SELECT question_id FROM question_analyses)")

    query = f"""
        SELECT q.id, q.exam_id, q.number, q.section_type, q.stem, q.passage_id, q.answer, p.text
        FROM exam_questions q
        LEFT JOIN exam_passages p ON p.id = q.passage_id
        WHERE {' AND '.join(where_clauses)}
        ORDER BY q.exam_id, q.number
        LIMIT ?
    """
    params.append(args.limit)
    q_rows = exam_conn.execute(query, params).fetchall()

    questions_out = []
    missing_lemmas: set[str] = set()
    verb_questions = load_verb_questions()

    for qid, exam_id, qnum, sec_type, stem, passage_id, official_ans, passage_text in q_rows:
        opt_rows = exam_conn.execute(
            "SELECT label, text FROM exam_options WHERE question_id = ? ORDER BY label",
            (qid,),
        ).fetchall()

        # Base verbs, only when every option is a verb form; lets check_results.py catch an unrecorded verb question
        bases = [verb_base(text, oewn_cur) if oewn_cur else None for _, text in opt_rows]
        if None in bases:
            bases = [None] * len(opt_rows)

        options_out = []
        for (label, otext), base in zip(opt_rows, bases):
            lemma = verb_questions.get(qid, {}).get(label) or linked.get((qid, label)) or lemmatize_option(otext, vocab_words, oewn_cur)
            if base and verb_base(lemma, oewn_cur) == lemma:
                base = lemma  # already a plain verb, perhaps another spelling (lambast / lambaste)
            senses_rows = vocab_conn.execute(
                """
                SELECT s.id, s.synset_id, s.pos, s.grammar_tags, s.sensenum, s.tagcount, s.definition, s.source
                FROM senses s
                JOIN words w ON w.id = s.word_id
                WHERE w.word = ?
                ORDER BY CASE WHEN s.source = 'Open English WordNet' THEN 0 ELSE 1 END,
                         COALESCE(s.tagcount, -1) DESC, COALESCE(s.sensenum, 999) ASC
                LIMIT 12
                """,
                (lemma,),
            ).fetchall()

            if not senses_rows and lemma and " " not in lemma:
                missing_lemmas.add(lemma)

            candidate_senses = [
                {
                    "sense_id": sr[0],
                    "synset_id": sr[1],
                    "pos": sr[2],
                    "grammar_tags": json.loads(sr[3]) if sr[3] else [],
                    "sensenum": sr[4],
                    "tagcount": sr[5],
                    "definition": sr[6],
                    "source": sr[7],
                }
                for sr in senses_rows
            ]
            options_out.append(
                {
                    "label": label,
                    "text": otext,
                    "lemma": lemma,
                    "verb_base": base,
                    "candidate_senses": candidate_senses,
                }
            )

        q_obj: dict[str, Any] = {
            "question_id": qid,
            "exam_id": exam_id,
            "number": qnum,
            "section_type": sec_type,
            "stem": stem,
            "official_answer": official_ans,
            "options": options_out,
        }
        if passage_text:
            q_obj["passage_excerpt"] = extract_cloze_excerpt(passage_text, qnum)
        questions_out.append(q_obj)

    payload = {
        "schema_version": "1.0",
        "question_count": len(questions_out),
        "missing_lemmas_in_vocab_db": sorted(missing_lemmas),
        "questions": questions_out,
    }
    Path(args.out).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Prepared {len(questions_out)} questions -> {args.out}")
    print(f"Option lemmas missing from Track A vocab DB: {len(missing_lemmas)}")
    if missing_lemmas:
        print("  Sample missing lemmas:", sorted(missing_lemmas)[:15])

    exam_conn.close()
    vocab_conn.close()
    if oewn_conn:
        oewn_conn.close()


def cmd_import(args: argparse.Namespace) -> None:
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    model_name = data.get("model_name", "unknown")
    analyses = data.get("analyses") or []

    exam_conn = sqlite3.connect(args.exam_db)
    vocab_conn = sqlite3.connect(args.vocab_db)
    ensure_track_b_tables(exam_conn)

    errors: list[str] = []
    imported = 0

    for idx, item in enumerate(analyses):
        qid = item.get("question_id")
        pred = item.get("predicted_answer")
        conf = item.get("confidence", "medium")
        needs_review = bool(item.get("needs_human_review", False))
        ans_text = item.get("answer_text", "")
        ans_lemma = (item.get("answer_lemma") or "").strip().lower()
        sense_id = item.get("matched_sense_id")
        synset_id = item.get("matched_synset_id")
        fallback_note = item.get("fallback_usage_note")
        usage = item.get("question_usage") or {}
        opt_analyses = item.get("option_analyses") or []

        q_row = exam_conn.execute(
            "SELECT answer FROM exam_questions WHERE id = ?", (qid,)
        ).fetchone()
        if not q_row:
            errors.append(f"[{idx}] Unknown question_id: {qid}")
            continue
        official_ans = q_row[0]

        valid_labels = {
            r[0] for r in exam_conn.execute("SELECT label FROM exam_options WHERE question_id = ?", (qid,))
        }
        if pred not in valid_labels:
            errors.append(f"[{qid}] predicted_answer '{pred}' not in options {sorted(valid_labels)}")
            continue

        definition = None
        # Strictly verify matched_sense_id against Track A vocabulary SQLite
        if sense_id is not None:
            s_row = vocab_conn.execute(
                """
                SELECT s.synset_id, w.word, s.definition
                FROM senses s
                JOIN words w ON w.id = s.word_id
                WHERE s.id = ?
                """,
                (sense_id,),
            ).fetchone()
            if not s_row:
                errors.append(f"[{qid}] matched_sense_id={sense_id} does not exist in Track A senses")
                continue
            db_synset_id, db_word, definition = s_row
            if db_word.lower() != ans_lemma:
                errors.append(
                    f"[{qid}] matched_sense_id={sense_id} belongs to '{db_word}', not answer_lemma='{ans_lemma}'"
                )
                continue
            synset_id = db_synset_id
        else:
            needs_review = True

        if conf != "high":
            needs_review = True
        if official_ans and official_ans.strip().upper() != pred:
            needs_review = True

        exam_conn.execute(
            """
            INSERT OR REPLACE INTO question_analyses (
                question_id, model_name, predicted_answer, confidence, needs_human_review,
                answer_text, answer_lemma, matched_sense_id, matched_synset_id,
                fallback_usage_note, pos_in_context, collocation_in_stem, context_cue, trap_type,
                matched_definition
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                qid,
                model_name,
                pred,
                conf,
                1 if needs_review else 0,
                ans_text,
                ans_lemma,
                sense_id,
                synset_id,
                fallback_note,
                usage.get("pos_in_context", ""),
                usage.get("collocation_in_stem", ""),
                usage.get("context_cue", ""),
                usage.get("trap_type", "context_logic"),
                definition,
            ),
        )

        for oa in opt_analyses:
            exam_conn.execute(
                """
                INSERT OR REPLACE INTO question_option_analyses (
                    question_id, label, text, lemma, is_correct, brief_note
                ) VALUES (?,?,?,?,?,?)
                """,
                (
                    qid,
                    oa["label"],
                    oa["text"],
                    (oa.get("lemma") or "").strip().lower(),
                    1 if oa.get("is_correct") else 0,
                    oa.get("brief_note", ""),
                ),
            )
        imported += 1

    exam_conn.commit()
    exam_conn.close()
    vocab_conn.close()

    print(f"Imported {imported}/{len(analyses)} question analyses.")
    if errors:
        print("Validation errors:")
        for e in errors:
            print("  -", e)
        raise SystemExit(1)


def cmd_summary(args: argparse.Namespace) -> None:
    exam_conn = sqlite3.connect(args.exam_db)
    ensure_track_b_tables(exam_conn)
    exam_conn.execute("ATTACH DATABASE ? AS vocab", (str(args.vocab_db),))

    total_q = exam_conn.execute("SELECT COUNT(*) FROM exam_questions").fetchone()[0]
    analyzed = exam_conn.execute("SELECT COUNT(*) FROM question_analyses").fetchone()[0]
    flagged = exam_conn.execute("SELECT COUNT(*) FROM question_analyses WHERE needs_human_review = 1").fetchone()[0]
    linked_sense = exam_conn.execute("SELECT COUNT(*) FROM question_analyses WHERE matched_sense_id IS NOT NULL").fetchone()[0]
    linked_synset = exam_conn.execute("SELECT COUNT(*) FROM question_analyses WHERE matched_synset_id IS NOT NULL").fetchone()[0]

    print(f"Questions total: {total_q} | Analyzed: {analyzed} | Linked sense_id: {linked_sense} | Linked synset_id: {linked_synset} | Needs review: {flagged}")

    print("\nCross-question links sharing the same synset_id (similar tested meaning):")
    for syn_id, qids, words in exam_conn.execute(
        """
        SELECT matched_synset_id, GROUP_CONCAT(question_id, ', '), GROUP_CONCAT(DISTINCT answer_lemma)
        FROM question_analyses
        WHERE matched_synset_id IS NOT NULL
        GROUP BY matched_synset_id
        HAVING COUNT(*) >= 2
        """
    ):
        print(f"  synset={syn_id} | words=[{words}] | questions=[{qids}]")

    print("\nCross-question links sharing the same etymological root:")
    for root_can, qids, words in exam_conn.execute(
        """
        SELECT m.canonical, GROUP_CONCAT(DISTINCT qa.question_id), GROUP_CONCAT(DISTINCT qa.answer_lemma)
        FROM question_analyses qa
        JOIN vocab.words w ON w.word = qa.answer_lemma
        JOIN vocab.word_morphemes wm ON wm.word_id = w.id
        JOIN vocab.morphemes m ON m.id = wm.morpheme_id
        WHERE m.kind = 'root'
        GROUP BY m.id
        HAVING COUNT(DISTINCT qa.question_id) >= 2
        """
    ):
        print(f"  root={root_can} | words=[{words}] | questions=[{qids}]")

    exam_conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Track B Exam Vocabulary Analyzer Bridge")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_verbs = sub.add_parser("verbs", help="List or record questions that test the base verbs")
    p_verbs.add_argument("--exam-db", required=True)
    p_verbs.add_argument("--oewn-db", default=str(DEFAULT_OEWN))
    p_verbs.add_argument("--section", default="vocabulary")
    group = p_verbs.add_mutually_exclusive_group(required=True)
    group.add_argument("--exam-id", nargs="+", help="list the candidates in these exams")
    group.add_argument("--set", nargs="+", metavar="QUESTION_ID", help="record these questions as testing verbs")

    p_prep = sub.add_parser("prepare", help="Prepare grounded batch payload for LLM")
    p_prep.add_argument("--exam-db", required=True)
    p_prep.add_argument("--vocab-db", required=True)
    p_prep.add_argument("--oewn-db", default=str(DEFAULT_OEWN))
    p_prep.add_argument("--section", default="vocabulary", help="vocabulary, cloze, etc. (empty for all)")
    p_prep.add_argument("--exam-id", default=None)
    p_prep.add_argument("--question-id", nargs="+", default=None, help="only these questions")
    p_prep.add_argument("--limit", type=int, default=10)
    p_prep.add_argument("--include-analyzed", action="store_true")
    p_prep.add_argument("--out", required=True)

    p_imp = sub.add_parser("import", help="Validate and import LLM analysis JSON")
    p_imp.add_argument("--exam-db", required=True)
    p_imp.add_argument("--vocab-db", required=True)
    p_imp.add_argument("--in", dest="input", required=True)

    p_sum = sub.add_parser("summary", help="Show Track B stats and two-axis links")
    p_sum.add_argument("--exam-db", required=True)
    p_sum.add_argument("--vocab-db", required=True)

    args = parser.parse_args()
    if args.cmd == "verbs":
        cmd_verbs(args)
    elif args.cmd == "prepare":
        cmd_prepare(args)
    elif args.cmd == "import":
        cmd_import(args)
    elif args.cmd == "summary":
        cmd_summary(args)


if __name__ == "__main__":
    main()
