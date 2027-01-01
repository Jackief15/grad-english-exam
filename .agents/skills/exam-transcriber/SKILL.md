---
name: exam-transcriber
description: >-
  Transcribe scanned graduate-school English exam PDFs (考古題轉錄) into the
  project's structured Markdown, check the text against OCR, and import it into
  exam_questions.sqlite. Use when new PDFs appear in "past exams/", when asked
  to 轉錄 / OCR / convert an exam paper to text, or to fix an existing transcription.
---

# Exam Transcriber

PDF → page images → Markdown → checks → `exam_questions.sqlite`. Run every command from the project root.

The PDFs are scans without a text layer. **You read the page images and write the text; OCR is only the cross-check.** OCR misreads words and sometimes skips whole regions, so never paste OCR output into the Markdown.

## 1. Render

```bash
python3 .agents/skills/exam-transcriber/scripts/render_pages.py "past exams/NCCU_115.pdf"
```

Takes about 6 seconds per PDF and accepts several. Output goes to `data/work/<pdf name>/` (git-ignored).

## 2. Find the papers in the PDF

One PDF can hold several papers. NCCU files contain 英文 A, B and sometimes C, each with its own page numbers and sometimes a cover page. Look at every page header first, then write **one Markdown file per paper**.

- File name and `id`: `<SCHOOL>_<PAPER>_<ROC year>`, for example `NCCU_A_115`. Do not rename existing files: `NTU_111`–`NTU_115` are 英文(B), and their ids are used by stored answers and analyses.
- `pdf_page_offset` = PDF page − printed page. If 英文 B's printed page 1 is PDF page 7, the offset is 6.

## 3. Transcribe

Read [markdown_format.md](./resources/markdown_format.md), then follow [transcribe_prompt.md](./resources/transcribe_prompt.md) for each paper. Save to `data/processed/past_exams/<id>.md`.

Read each page image in full. Where a watermark or poor scan makes a word doubtful, zoom in on a crop instead of guessing:

```bash
sips -c <height> <width> --cropOffset <y> <x> data/work/<pdf>/pages/p03.png --out data/work/crop.png
```

## 4. Check

```bash
python3 .agents/skills/exam-transcriber/scripts/check_transcription.py data/processed/past_exams/NCCU_A_115.md
```

- `ERROR`: fix all of them.
- `CHECK`: open the page image at that spot and decide. Most are OCR misreadings (`readets` for *readers*). Change the Markdown only when the **image** disagrees with it. `OCR [long text]` against an empty `Markdown []` usually means you skipped something.
- OCR comparison ignores punctuation, italics, underlining, Chinese text and single letters. Check those by eye.

## 5. Import

```bash
python3 src/build_exam_import.py
```

Rebuilds the exam tables from all Markdown files and keeps `question_analyses`. New questions are appended blank to `answers.csv`. That file is for **official** answers only; never write derived answers into it.

## Report

State the number of papers and questions, the typos kept from the original, anything unreadable, and that the papers have no answer key if that is the case. Say which `CHECK` lines you settled from the image, and do not claim a full proofread.
