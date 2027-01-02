# Exam Markdown format

`src/build_exam_import.py` parses this format and stops on anything malformed.

```markdown
---
id: NCCU_A_115
school: 國立政治大學
exam: 碩士班暨碩士在職專班招生考試
year_roc: 115
year_ad: 2026
subject: 英文A
session: 3
pages: 6
questions: 35
source: past exams/NCCU_115.pdf
---

# 國立政治大學 115 學年度碩士班暨碩士在職專班招生考試試題 — 英文A

<!-- p.1 -->

## I. Vocabulary (30%)

> Please choose the word that best completes each sentence below.

### 1

Despite repeated warnings, the company continued its _____ use of personal data.

- (A) judicious
- (B) meticulous
- (C) reckless
- (D) prudent

## III. Cloze (20%)

### Passage 1: Questions 16-20

The contamination observed in wild boars {{16}} from their consumption of truffles. {{17}} elevated levels …

### 16

- (A) stemming
- (B) stem
- (C) were stemmed
- (D) stems
```

## Front matter

- Required: `id` (same as the file name), `school`, `exam`, `year_roc`, `year_ad` (= `year_roc` + 1911), `subject` (as printed), `pages` (printed pages of this paper), `questions` (multiple-choice only), `source`.
- Optional: `subject_no`, `session`, `pdf_page_offset` (PDF page − printed page; default 0).
- One `key: value` per line, no quotes.

## Body

| Element | Form |
|---|---|
| Printed page start | `<!-- p.N -->`, for every page 1..`pages`. It may fall inside a paragraph or after an option, exactly where the page breaks. |
| Section | `## ` + printed heading. It must contain one of: Vocabulary/詞彙/字彙, Structure/Grammar/文法, Cloze/綜合測驗/克漏字, Reading/閱讀, Writing/Essay/Composition/作文/寫作. |
| Instruction | `> ` lines straight after the section heading |
| Passage | `### <label>: Questions 16-20`, then the text, then its questions. Required for cloze and reading. If the paper prints no label or range, add `Passage 1: Questions …`. |
| Question | `### N`, numbered 1..`questions` without gaps. A cloze question has no stem. If a cloze passage sits inside another section (NCCU_A_113 Grammar, Q23-25), keep it there: use a passage heading and `{{23}}` blanks as usual. |
| Option | `- (A) text`, one per line, three to five per question. Lower-case `(a)` becomes `(A)`. |
| Blank in a sentence | `_____` (exactly five underscores, whatever the printed length) |
| Numbered blank in a passage | `{{16}}` |
| Emphasis | `*italic*`, `**bold**`, `<u>underline</u>` |

Writing prompts go in their section as plain paragraphs without `### N`. They stay in the Markdown and are not imported.
