"""List an exam's new words with their word parts, and check data/processed/root_review.csv.

  python3 root_review.py list --exam-id NCCU_A_115 [NCCU_B_115 ...]
  python3 root_review.py list --level 5 6
  python3 root_review.py check

`list` prints words that appear only in the given exams, so each word is reviewed once.
`check` reports rows that no longer match the database (mistyped, or corrected without setting
`status`), and rows marked 已修正 whose correction is not in the database.
Neither command changes the word parts.
"""
import argparse
import csv
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
DB = ROOT / "data/processed/vocab_master.sqlite"
SITE = ROOT / "assets/vocab_data.json"
REVIEW = ROOT / "data/processed/root_review.csv"
FIELDS = ["word", "part", "current", "verdict", "suggestion", "reason", "link_source", "exams", "status"]


def links():
    """{(word, part, key): where the link came from}, compounds included."""
    con = sqlite3.connect(f"{DB.as_uri()}?mode=ro", uri=True)
    found = {
        (w, kind, key): source or ""
        for w, kind, key, source in con.execute(
            """SELECT w.word, m.kind, m.mkey, wm.source FROM word_morphemes wm
               JOIN words w ON w.id = wm.word_id JOIN morphemes m ON m.id = wm.morpheme_id"""
        )
    }
    for word, compounds in con.execute("SELECT word, compounds FROM words"):
        for c in json.loads(compounds or "[]"):
            found[word, "compound", c] = "compound split"
    con.close()
    return found


def read_review():
    if not REVIEW.exists():
        return []
    with REVIEW.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def cmd_list(args):
    words = json.loads(SITE.read_text(encoding="utf-8"))["words"]
    wanted, found = set(args.exam_id), links()
    flagged = {r["word"] for r in read_review()}
    shown = 0
    for word, w in sorted(words.items()):
        exams = {o["exam_id"] for o in w["occurrences"]}
        if not (exams <= wanted if exams else w["ceec_level"] in args.level):
            continue
        shown += 1
        print(f"{word}{'  [already in root_review.csv]' if word in flagged else ''}")
        print(f"  lineage: {' < '.join(w['lineage']) or '-'}")
        for (other, part, key), source in found.items():
            if other == word:
                print(f"  {part}: {key}  <- {source}")
    print(f"{shown} words appear only in {', '.join(sorted(wanted) + [f'L{n}' for n in args.level])}")


def cmd_check(_):
    rows, found = read_review(), links()
    bad = 0
    for i, r in enumerate(rows, 2):
        missing = r["verdict"] == "缺漏"  # no current link; done once the suggested part is linked
        key = r["suggestion"].split("（")[0] if missing else r["current"]
        linked = (r["word"], r["part"], key) in found
        if r["status"] == "已修正":
            if linked != missing:
                bad += 1
                print(f"line {i}: marked 已修正, but {r['word']} {'still has no' if missing else 'still has'} {r['part']} {key!r}")
        elif linked == missing:
            bad += 1
            print(f"line {i}: {r['word']} {'already has' if missing else 'has no'} {r['part']} {key!r}; mistyped or already corrected")
    todo = sum(not r["status"] for r in rows)
    print(f"{len(rows)} rows, {len({r['word'] for r in rows})} words, {todo} without a status, {bad} to fix")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser("list")
    p.add_argument("--exam-id", nargs="+", default=[])
    p.add_argument("--level", nargs="+", type=int, default=[], help="imported reference-list words that no exam uses")
    p.set_defaults(run=cmd_list)
    sub.add_parser("check").set_defaults(run=cmd_check)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
