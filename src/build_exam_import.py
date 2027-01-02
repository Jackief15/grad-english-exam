"""Convert data/processed/past_exams/<SCHOOL>_*.md into importable JSON and SQLite.

File format: .agents/skills/exam-transcriber/resources/markdown_format.md

Outputs (same folder, exam tables rebuilt on every run):
  exam_questions.json    nested: exam -> sections / passages / questions
  exam_questions.sqlite  exams, exam_passages, exam_questions, exam_options

Answers are never inferred. They are read from answers.csv
(question_id,answer,answer_source). Questions missing from that file are
appended blank; existing rows are never changed. Blank answers become NULL.

Writing prompts stay in the Markdown only; they have no options to import.

Usage: python3 src/build_exam_import.py [folder]
"""
import csv
import json
import re
import sqlite3
import sys
from pathlib import Path

DEFAULT_DIR = Path(__file__).resolve().parent.parent / "data" / "processed" / "past_exams"
INT_FIELDS = {"year_roc", "year_ad", "subject_no", "session", "pages", "pdf_page_offset", "questions"}
EXAM_FILE = re.compile(r"[A-Z]+(_[A-Z0-9]+)*_\d{3}\.md")
# Checked in order against the lower-cased section title.
SECTION_TYPES = [
    ("vocabulary", "vocabulary"), ("詞彙", "vocabulary"), ("字彙", "vocabulary"),
    ("structure", "grammar"), ("grammar", "grammar"), ("文法", "grammar"),
    ("cloze", "cloze"), ("綜合測驗", "cloze"), ("克漏字", "cloze"),
    ("reading", "reading"), ("閱讀", "reading"),
    ("writing", "writing"), ("essay", "writing"), ("composition", "writing"), ("作文", "writing"), ("寫作", "writing"),
]

PAGE = re.compile(r"<!-- p\.(\d+) -->")
SECTION = re.compile(r"## (.+)")
PASSAGE = re.compile(r"### (.+): Questions (\d+)-(\d+)")
QUESTION = re.compile(r"### (\d+)")
OPTION = re.compile(r"- \(([A-E])\) (.+)")

SCHEMA = """
CREATE TABLE exams (
    id TEXT PRIMARY KEY,
    school TEXT, exam TEXT, year_roc INTEGER, year_ad INTEGER,
    subject TEXT, subject_no INTEGER, session INTEGER,
    pages INTEGER, pdf_page_offset INTEGER, source TEXT
);
CREATE TABLE exam_passages (
    id TEXT PRIMARY KEY,
    exam_id TEXT NOT NULL REFERENCES exams(id),
    section_type TEXT NOT NULL,
    label TEXT NOT NULL,
    q_from INTEGER NOT NULL, q_to INTEGER NOT NULL,
    text TEXT NOT NULL
);
CREATE TABLE exam_questions (
    id TEXT PRIMARY KEY,
    exam_id TEXT NOT NULL REFERENCES exams(id),
    number INTEGER NOT NULL,
    section TEXT NOT NULL,
    section_type TEXT NOT NULL,
    instruction TEXT,
    passage_id TEXT REFERENCES exam_passages(id),
    stem TEXT,
    page INTEGER NOT NULL,
    answer TEXT,
    answer_source TEXT,
    UNIQUE (exam_id, number)
);
CREATE TABLE exam_options (
    question_id TEXT NOT NULL REFERENCES exam_questions(id),
    label TEXT NOT NULL,
    text TEXT NOT NULL,
    PRIMARY KEY (question_id, label)
);
"""


TABLES = ("exam_options", "exam_questions", "exam_passages", "exams")


def clean(lines):
    """Join lines to text, dropping page markers and surplus blank lines."""
    text = re.sub(r" ?<!-- p\.\d+ --> ?", lambda m: " " if m[0] != m[0].strip() else "", "\n".join(lines))
    text = re.sub(r"[ \t]+$", "", text, flags=re.M)
    return re.sub(r"\n{3,}", "\n\n", text).strip() or None


def parse(path):
    _, front, body = path.read_text(encoding="utf-8").split("---\n", 2)
    exam = {}
    for line in front.strip().splitlines():
        key, value = line.split(": ", 1)
        exam[key] = int(value) if key in INT_FIELDS else value
    expected = exam.pop("questions")
    exam.setdefault("pdf_page_offset", 0)
    exam["passages"], exam["questions"] = [], []

    page, section, passage, question = None, None, None, None
    buffer = []  # receives plain lines of whatever block is open
    for line in body.splitlines():
        if m := SECTION.fullmatch(line):
            title = m[1]
            kind = next((t for word, t in SECTION_TYPES if word in title.lower()), None)
            if kind is None:
                raise ValueError(f"{path.name}: unknown section {title!r}")
            section, passage, question = {"title": title, "type": kind, "instruction": None}, None, None
            buffer = []
        elif m := PASSAGE.fullmatch(line):
            passage = {"id": f"{exam['id']}_P{int(m[2]):02d}", "section_type": section["type"], "label": m[1],
                       "q_from": int(m[2]), "q_to": int(m[3]), "text": buffer}
            buffer = passage["text"] = []
            question = None
            exam["passages"].append(passage)
        elif m := QUESTION.fullmatch(line):
            number = int(m[1])
            if section["type"] == "writing":
                raise ValueError(f"{path.name}: Q{number} is inside writing section {section['title']!r}")
            if passage and not passage["q_from"] <= number <= passage["q_to"]:
                raise ValueError(f"{path.name}: Q{number} is outside {passage['label']}")
            buffer = []
            question = {"id": f"{exam['id']}_Q{number:02d}", "number": number, "section": section["title"],
                        "section_type": section["type"], "instruction": section["instruction"],
                        "passage_id": passage["id"] if passage else None, "stem": buffer, "page": page,
                        "options": {}, "answer": None, "answer_source": None}
            exam["questions"].append(question)
        elif question and (m := OPTION.fullmatch(line)):
            question["options"][m[1]] = clean([m[2]])
        elif section and line.startswith("> "):
            section["instruction"] = "\n".join(filter(None, [section["instruction"], line[2:]]))
        else:
            buffer.append(line)
        for m in PAGE.finditer(line):
            page = int(m[1])

    for p in exam["passages"]:
        p["text"] = clean(p["text"])
    passage_texts = {p["id"]: p["text"] or "" for p in exam["passages"]}
    for q in exam["questions"]:
        q["stem"] = clean(q["stem"])
        labels = "".join(q["options"])
        if len(labels) < 3 or labels != "ABCDE"[:len(labels)]:
            raise ValueError(f"{q['id']}: bad options {labels!r}")
        # A cloze passage can also sit inside another section, e.g. Grammar.
        if q["stem"] is None and f"{{{{{q['number']}}}}}" not in passage_texts.get(q["passage_id"], ""):
            raise ValueError(f"{q['id']}: missing stem")
    if [q["number"] for q in exam["questions"]] != list(range(1, expected + 1)):
        raise ValueError(f"{path.name}: question numbers are not 1..{expected}")
    return exam


def apply_answers(exams, path):
    questions = {q["id"]: q for e in exams for q in e["questions"]}
    if not path.exists():
        path.write_bytes(b"question_id,answer,answer_source\r\n")
    with path.open(encoding="utf-8-sig", newline="") as f:
        listed = {row["question_id"] for row in csv.DictReader(f)}
    if missing := [qid for qid in questions if qid not in listed]:
        existing = path.read_text(encoding="utf-8-sig")
        with path.open("a", encoding="utf-8", newline="") as f:
            f.write("" if existing.endswith("\n") else "\r\n")
            csv.writer(f).writerows([qid, "", ""] for qid in missing)
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            answer = (row["answer"] or "").strip().upper()
            if not answer:
                continue
            q = questions.get(row["question_id"])
            if q is None:
                raise ValueError(f"{path.name}: unknown question_id {row['question_id']!r}")
            if answer not in q["options"]:
                raise ValueError(f"{path.name}: {q['id']} has no option {answer!r}")
            q["answer"], q["answer_source"] = answer, (row["answer_source"] or "").strip() or None


def insert(con, table, row):
    con.execute(f"INSERT INTO {table} ({','.join(row)}) VALUES ({','.join('?' * len(row))})", list(row.values()))


def write_sqlite(exams, path):
    """Rebuild the four exam tables in one transaction; other tables (e.g. question_analyses) are kept."""
    con = sqlite3.connect(path, isolation_level=None)
    con.execute("PRAGMA foreign_keys = OFF")
    drops = "".join(f"DROP TABLE IF EXISTS {t};\n" for t in TABLES)
    try:
        con.executescript("BEGIN;\n" + drops + SCHEMA)
        for e in exams:
            insert(con, "exams", {k: v for k, v in e.items() if k not in ("passages", "questions")})
            for p in e["passages"]:
                insert(con, "exam_passages", {"exam_id": e["id"], **p})
            for q in e["questions"]:
                insert(con, "exam_questions", {"exam_id": e["id"], **{k: v for k, v in q.items() if k != "options"}})
                for label, text in q["options"].items():
                    insert(con, "exam_options", {"question_id": q["id"], "label": label, "text": text})
        if broken := con.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError(f"{path.name}: broken references {broken[:5]}")
        con.execute("COMMIT")
    finally:
        con.close()  # rolls back if COMMIT was not reached


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DIR
    files = [p for p in sorted(folder.glob("*.md")) if EXAM_FILE.fullmatch(p.name)]
    if not files:
        raise SystemExit(f"No exam files such as NTU_B_115.md in {folder}")
    exams = [parse(p) for p in files]
    apply_answers(exams, folder / "answers.csv")
    (folder / "exam_questions.json").write_text(json.dumps(exams, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_sqlite(exams, folder / "exam_questions.sqlite")
    questions = [q for e in exams for q in e["questions"]]
    print(f"{len(exams)} exams, {sum(len(e['passages']) for e in exams)} passages, {len(questions)} questions, "
          f"{sum(len(q['options']) for q in questions)} options, {sum(q['answer'] is not None for q in questions)} answers")


if __name__ == "__main__":
    main()
