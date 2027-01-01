---
name: exam-vocab-analyzer
description: >-
  Standardized Track-B workflow for solving university/graduate English vocabulary
  and cloze exam questions and aligning each correct option to an exact sense_id
  and synset_id in the local vocabulary SQLite database. Use when processing past
  exam questions already in exam_questions.sqlite (解題、寫解析), selecting contextual
  definitions without hallucinating new ones, or linking similar exam questions
  by shared sense, synset, or prefix/root/suffix morphology.
---

# Exam Vocabulary Analyzer (Track B Skill)

Use this skill to run the standardized **solve → grounded sense selection → validation → SQLite storage** pipeline for multiple-choice English vocabulary and cloze questions.

## Core Design Principle (Two-Track Decoupling)

- **Track A (Static Vocabulary KB)**: `words`, `morphemes`, `word_morphemes`, `senses` (ranked by OEWN `tagcount DESC, sensenum ASC`, enriched with Kaikki `n[C]/n[U]/n[S]/n[P]`, `vt/vi`, `attributive`/`predicate`/`immediately postnominal`), and `examples`.
- **Track B (Exam Question Analysis)**: `question_analyses` and `question_option_analyses` linked back to Track A via `matched_sense_id -> senses(id)` and `matched_synset_id`.

**Hard Rule**: NEVER invent or paraphrase a dictionary definition when a valid `sense_id` exists in the candidate payload. Select the exact `sense_id` from the database.

---

**Answers are derived, not official.** They go to `question_analyses` only. `answers.csv` and `exam_questions.answer` are reserved for official answer keys.

**Scope**: vocabulary and cloze. Grammar and reading questions do not test a dictionary sense, so this schema does not fit them.

---

## Workflow Steps

Run every command from the project root. Replace `NCCU_A_115` with the exam id. Work on one exam at a time, up to about 70 questions per batch.

### Step 0: Make Sure Track A Contains the Exam's Words

`vocab_master.sqlite` is built from the questions in `exam_questions.sqlite`, so after importing a new exam rebuild it **before** `prepare`:

```bash
python3 src/build_site_data.py
```

### Step 1: Prepare Grounded Question + Candidate Sense Batch

Run [exam_bridge.py](./scripts/exam_bridge.py) to extract unanswered (or targeted) questions from `exam_questions.sqlite`, resolve every option to its headword, and attach each option's frequency-ranked candidate `senses` from the vocabulary SQLite database:

```bash
python3 ".agents/skills/exam-vocab-analyzer/scripts/exam_bridge.py" prepare \
  --exam-db "data/processed/past_exams/exam_questions.sqlite" \
  --vocab-db "data/processed/vocab_master.sqlite" \
  --exam-id NCCU_A_115 \
  --section vocabulary \
  --limit 200 \
  --out "data/work/NCCU_A_115_payload.json"
```

Analysed questions are skipped unless you add `--include-analyzed`. Missing headwords are listed in `missing_lemmas_in_vocab_db`; multi-word options are expected to have no candidate senses. `--section cloze` works the same way and adds `passage_excerpt`, but Track A is built from vocabulary questions only, so most cloze options will have no candidate senses.

### Step 2: Solve and Align Contextual Sense (LLM Execution)

Follow the standardized prompt rules in [solve_and_align_prompt.md](./resources/solve_and_align_prompt.md) and return strict JSON conforming to [analysis_output_schema.json](./resources/analysis_output_schema.json).

Reference a complete worked example in [sample_question_analysis.json](./examples/sample_question_analysis.json). Set `model_name` to the model that actually solved the questions, and save to `data/processed/analyses/NCCU_A_115_results.json`.

Check the file and fix every `ERROR`:

```bash
python3 ".agents/skills/exam-vocab-analyzer/scripts/check_results.py" \
  --payload "data/work/NCCU_A_115_payload.json" \
  --in "data/processed/analyses/NCCU_A_115_results.json"
```

Sense ids are only valid for the `vocab_master.sqlite` that `prepare` read. If that file was rebuilt since, run `prepare` and this check again before importing.

### Step 3: Validate and Import into SQLite

Import the LLM JSON output with automated referential integrity checks (verifies `question_id`, `predicted_answer`, and that `matched_sense_id` belongs to `answer_lemma` in Track A `senses`):

```bash
python3 ".agents/skills/exam-vocab-analyzer/scripts/exam_bridge.py" import \
  --exam-db "data/processed/past_exams/exam_questions.sqlite" \
  --vocab-db "data/processed/vocab_master.sqlite" \
  --in "data/processed/analyses/NCCU_A_115_results.json"
```

### Step 4: Verify & Query Two-Axis Links

Verify imported counts and inspect both output axes (**Axis 1: Prefix/Root/Suffix Morphology** + **Axis 2: Contextual Usage & Similar Questions via `matched_sense_id` / `matched_synset_id`**):

```bash
python3 ".agents/skills/exam-vocab-analyzer/scripts/exam_bridge.py" summary \
  --exam-db "data/processed/past_exams/exam_questions.sqlite" \
  --vocab-db "data/processed/vocab_master.sqlite"
```

Any question with `needs_human_review = 1` (low/medium confidence, disagreement with official answer key, or missing database sense) must be flagged for manual review before finalizing study materials.

Then rebuild with `python3 src/build_site_data.py`, which copies the analyses to the site and re-links their sense ids by `synset_id`. `matched_sense_id` in `exam_questions.sqlite` is a snapshot from import time; for joins with `senses`, use the `question_analyses` table in `vocab_master.sqlite`.

## Report

Give the derived answers, labelled as derived (推導答案，非官方). List every question that needs review with its reason: uncertain answer, or no matching sense.
