"""Check transcribed exam Markdown: structure, then words against the page OCR.

Usage: python3 check_transcription.py data/processed/past_exams/NCCU_A_115.md [...]

ERROR lines must be fixed. CHECK lines need a look at the page image: most are OCR
misreadings, so never change the Markdown just to match the OCR.
Exit status is 1 if there is any ERROR.
"""
import difflib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "src"))
sys.dont_write_bytecode = True
import build_exam_import as importer  # noqa: E402

PASSAGE_LABEL = re.compile(r"(passage|article) \w+( questions \d+ \d+)?")
REQUIRED = ("id", "school", "exam", "year_roc", "year_ad", "subject", "pages", "source")


def words(text):
    text = text.replace("’", "'").replace("‘", "'")
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1 \2", text)
    text = re.sub(r"\{\{\d+\}\}|__+|\(\s*\d*\s*\)|</?u>|[*\\]", " ", text).replace("-", " ")
    return re.findall(r"[a-z]+(?:'[a-z]+)?|\d+", text.lower())


def structure(path, text):
    """Return (exam, errors, notes). The importer's own parser raises on malformed structure."""
    exam = importer.parse(path)
    errors, notes = [], []
    errors += [f"front matter lacks {key}" for key in REQUIRED if key not in exam]
    if errors:
        return exam, errors, notes
    if exam["id"] != path.stem:
        errors.append(f"id {exam['id']} differs from the file name")
    if exam["year_ad"] != exam["year_roc"] + 1911:
        errors.append("year_ad is not year_roc + 1911")
    if not (ROOT / exam["source"]).is_file():
        errors.append(f"source not found: {exam['source']}")
    printed = [int(n) for n in importer.PAGE.findall(text)]
    if printed != list(range(1, exam["pages"] + 1)):
        errors.append(f"page markers are {printed}, expected 1..{exam['pages']}")

    numbers = {q["number"]: q for q in exam["questions"]}
    for p in exam["passages"]:
        group = range(p["q_from"], p["q_to"] + 1)
        blanks = [int(n) for n in re.findall(r"\{\{(\d+)\}\}", p["text"] or "")]
        if not p["text"]:
            errors.append(f"{p['label']} (Q{p['q_from']}) has no text")
        if any(n not in numbers or numbers[n]["passage_id"] != p["id"] for n in group):
            errors.append(f"{p['label']}: questions {p['q_from']}-{p['q_to']} are not all under it")
        if (p["section_type"] == "cloze" or blanks) and blanks != list(group):
            errors.append(f"{p['label']}: blanks {blanks}, expected {p['q_from']}-{p['q_to']}")
    usual = max((len(q["options"]) for q in exam["questions"]), default=0)
    odd = {}  # option count -> question numbers
    for q in exam["questions"]:
        name, options = f"Q{q['number']}", list(q["options"].values())
        if q["section_type"] in ("cloze", "reading") and not q["passage_id"]:
            errors.append(f"{name}: no passage")
        if q["section_type"] == "vocabulary" and "_____" not in q["stem"]:
            notes.append(f"{name}: vocabulary stem has no blank")
        if re.search(r"(?<!_)_{1,4}(?!_)|_{6,}", q["stem"] or ""):
            errors.append(f"{name}: write a blank as exactly five underscores")
        if len(options) != usual:
            odd.setdefault(len(options), []).append(q["number"])
        if len(set(options)) < len(options):
            notes.append(f"{name}: two identical options")
        if any(re.search(r"\([A-E]\)", o) for o in options):
            errors.append(f"{name}: an option contains another option label")
    notes += [f"{n} options instead of {usual}: Q{', Q'.join(map(str, qs))}" for n, qs in odd.items()]
    for block in re.split(r"\n\s*\n", text):
        if block.count("**") % 2 or block.count("<u>") != block.count("</u>"):
            errors.append(f"unbalanced ** or <u>: {block.strip()[:60]!r}")
    return exam, errors, notes


def compare_ocr(exam, text):
    """Yield differences that neither whole-page nor strip OCR can confirm."""
    folder = ROOT / "data" / "work" / Path(exam["source"]).stem / "ocr"
    parts = importer.PAGE.split(text)
    for i in range(1, len(parts), 2):
        printed, name = int(parts[i]), f"p{int(parts[i]) + exam['pdf_page_offset']:02d}"
        if not (folder / f"{name}.txt").is_file():
            yield f"p.{printed}: no OCR for PDF page {name[1:]}; run render_pages.py"
            continue
        # Passage labels may be added by us, so they are not compared.
        body = re.sub(r"^### .*: Questions \d+-\d+$|^#+ ", "", parts[i + 1], flags=re.M)
        ours, whole = words(body), words((folder / f"{name}.txt").read_text(encoding="utf-8"))
        strips = words((folder / f"{name}.strips.txt").read_text(encoding="utf-8"))
        seen = set(zip(strips, strips[1:])) | set(zip(whole, whole[1:]))
        for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, ours, whole, autojunk=False).get_opcodes():
            if op == "equal":
                continue
            mine, theirs = ours[a1:a2], whole[b1:b2]
            if "".join(mine).replace("'", "") == "".join(theirs).replace("'", ""):
                continue
            if all(len(w) <= 1 or w.isdigit() for w in mine + theirs):
                continue
            if not mine and (not a1 or PASSAGE_LABEL.fullmatch(" ".join(theirs))):  # page header, passage label
                continue
            context = ours[max(0, a1 - 1):a2 + 1]
            unseen = [" ".join(pair) for pair in zip(context, context[1:]) if pair not in seen]
            if mine and len(theirs) <= len(mine) + 2 and not unseen:
                continue
            where = f"p.{printed}: after '{' '.join(ours[max(0, a1 - 4):a1])}': "
            if len(mine) > 12 and len(unseen) <= len(mine) // 2:
                yield where + f"{len(mine)} words, OCR cannot confirm: {' | '.join(unseen)}"
            else:
                yield where + f"Markdown [{' '.join(mine)[:160]}]  OCR [{' '.join(theirs)[:160]}]"


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    failed = False
    for path in map(Path, sys.argv[1:]):
        text = path.read_text(encoding="utf-8")
        try:
            exam, errors, notes = structure(path, text)
        except (ValueError, KeyError, TypeError) as error:
            print(f"== {path.name}\nERROR {error!r}")
            failed = True
            continue
        counts = {}
        for q in exam["questions"]:
            counts[q["section_type"]] = counts.get(q["section_type"], 0) + 1
        print(f"== {path.name}: {len(exam['questions'])} questions {counts}, {len(exam['passages'])} passages")
        for line in errors:
            print("ERROR", line)
        for line in notes:
            print("CHECK", line)
        if not errors:
            for line in compare_ocr(exam, text):
                print("CHECK", line)
        failed |= bool(errors)
    raise SystemExit(failed)


if __name__ == "__main__":
    main()
