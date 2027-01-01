"""Check a rebuilt vocab_master.sqlite and site JSON against the last commit and the exam database.

Usage: python3 verify_build.py [--db FILE] [--site-json FILE] [--exam-db FILE]

Adding an exam should only add data. CHECK lines list existing words whose senses or word parts
changed or vanished, which is fine only if you meant to change them. ERROR lines must be fixed.
Exit status is 1 if there is any ERROR.
"""
import argparse
import json
import sqlite3
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
DB = "data/processed/vocab_master.sqlite"
SENSES = "SELECT w.word, s.pos || ': ' || s.definition FROM senses s JOIN words w ON w.id = s.word_id"
PARTS = """SELECT w.word, m.kind || ' ' || m.mkey FROM word_morphemes wm
           JOIN words w ON w.id = wm.word_id JOIN morphemes m ON m.id = wm.morpheme_id"""
ANALYSES = "SELECT question_id, predicted_answer, answer_lemma, matched_synset_id, needs_human_review, {} FROM question_analyses"


def rows(path, query):
    con = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        return con.execute(query).fetchall()
    finally:
        con.close()


def by_word(path, query):
    grouped = defaultdict(set)
    for word, value in rows(path, query):
        grouped[word].add(value)
    return grouped


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", default=ROOT / DB)
    parser.add_argument("--site-json", default=ROOT / "assets/vocab_data.json")
    parser.add_argument("--exam-db", default=ROOT / "data/processed/past_exams/exam_questions.sqlite")
    args = parser.parse_args()
    errors, checks = [], []

    committed = subprocess.run(["git", "-C", str(ROOT), "show", f"HEAD:{DB}"], capture_output=True)
    if committed.returncode:
        checks.append(f"no committed {DB} to compare with")
    else:
        with tempfile.NamedTemporaryFile(suffix=".sqlite") as old:
            old.write(committed.stdout)
            old.flush()
            words = {w for w, in rows(args.db, "SELECT word FROM words")}
            old_words = {w for w, in rows(old.name, "SELECT word FROM words")}
            print(f"words: {len(old_words)} committed, {len(words)} now, {len(words - old_words)} new")
            if old_words - words:
                checks.append(f"words removed: {', '.join(sorted(old_words - words))}")
            for name, query in (("senses", SENSES), ("word parts", PARTS)):
                before, now = by_word(old.name, query), by_word(args.db, query)
                changed = sorted(w for w in old_words & words if before[w] != now[w])
                print(f"{name}: {len(changed)} existing words changed")
                for w in changed[:20]:
                    checks.append(f"{name} of {w}: -{sorted(before[w] - now[w])} +{sorted(now[w] - before[w])}"[:300])

    # Vocabulary analyses must arrive complete, each still linked to a sense of the same word.
    vocabulary = {q for q, in rows(args.exam_db, "SELECT id FROM exam_questions WHERE section_type = 'vocabulary'")}
    source = {r[0]: r[1:] for r in rows(args.exam_db, ANALYSES.format("matched_sense_id")) if r[0] in vocabulary}
    built = {r[0]: r[1:] for r in rows(args.db, ANALYSES.format("matched_sense_id"))}
    sense_word = dict(rows(args.db, "SELECT s.id, w.word FROM senses s JOIN words w ON w.id = s.word_id"))
    for qid, row in source.items():
        new = built.get(qid)
        if new is None or new[:4] != row[:4]:
            errors.append(f"{qid}: analysis missing or different in the vocabulary database")
        elif (row[4] is None) != (new[4] is None):
            errors.append(f"{qid}: link to the matched sense was lost")
        elif new[4] is not None and sense_word.get(new[4]) != row[1]:
            errors.append(f"{qid}: linked to a sense of {sense_word.get(new[4])!r}, expected {row[1]!r}")

    site = json.loads(Path(args.site_json).read_text(encoding="utf-8"))
    for qid, row in source.items():
        shown = (site["questions"].get(qid) or {}).get("analysis")
        if not shown or (shown["answer"], int(shown["needs_review"])) != (row[0], row[3]):
            errors.append(f"{qid}: analysis missing or different in the site JSON")
        elif not shown["matched_def"] and not shown["fallback_note"]:
            errors.append(f"{qid}: the site has neither a definition nor a usage note")
    if missing := vocabulary - site["questions"].keys():
        errors.append(f"vocabulary questions not in the site JSON: {', '.join(sorted(missing))}")
    reachable = {o["qid"] for w in site["words"].values() for o in w["occurrences"]}
    if hidden := sorted(site["questions"].keys() - reachable):
        checks.append(f"no word links to these questions, so the site cannot show them: {', '.join(hidden)}")
    if unsolved := sorted(vocabulary - source.keys()):
        checks.append(f"{len(unsolved)} vocabulary questions without an analysis: {', '.join(unsolved[:10])}{' …' if len(unsolved) > 10 else ''}")
    if "正解" in (ROOT / "app.js").read_text(encoding="utf-8"):
        errors.append("app.js says 正解; derived answers must be labelled 推導答案（非官方）")

    for line in errors:
        print("ERROR", line)
    for line in checks:
        print("CHECK", line)
    print(f"{len(source)} analyses, {len(errors)} errors, {len(checks)} checks")
    raise SystemExit(bool(errors))


if __name__ == "__main__":
    main()
