---
name: exam-vocab-analyzer
description: >-
  Standardized Track-B workflow for solving university/graduate English vocabulary
  and cloze exam questions and aligning each correct option to an exact sense_id
  and synset_id in the local vocabulary SQLite database. Use when processing past
  exam questions (.md, .tex, or exam_questions.sqlite), selecting contextual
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

## Workflow Steps

### Step 1: Prepare Grounded Question + Candidate Sense Batch

Run [exam_bridge.py](./scripts/exam_bridge.py) to extract unanswered (or targeted) questions from `exam_questions.sqlite`, lemmatize all 4 options, and attach each option's frequency-ranked candidate `senses` from the vocabulary SQLite database:

```bash
python3 ".agents/skills/exam-vocab-analyzer/scripts/exam_bridge.py" prepare \
  --exam-db "data/processed/past_exams/exam_questions.sqlite" \
  --vocab-db "data/processed/vocab_poc_50.sqlite" \
  --section vocabulary \
  --limit 10 \
  --out "data/processed/batch_payload.json"
```

*(Ensure Track A already contains the option lemmas before running `prepare`; any missing lemmas are reported explicitly in `missing_lemmas`.)*

### Step 2: Solve and Align Contextual Sense (LLM Execution)

Follow the standardized prompt rules in [solve_and_align_prompt.md](./resources/solve_and_align_prompt.md) and return strict JSON conforming to [analysis_output_schema.json](./resources/analysis_output_schema.json).

Reference a complete worked example in [sample_question_analysis.json](./examples/sample_question_analysis.json).

### Step 3: Validate and Import into SQLite

Import the LLM JSON output with automated referential integrity checks (verifies `question_id`, `predicted_answer`, and that `matched_sense_id` belongs to `answer_lemma` in Track A `senses`):

```bash
python3 ".agents/skills/exam-vocab-analyzer/scripts/exam_bridge.py" import \
  --exam-db "data/processed/past_exams/exam_questions.sqlite" \
  --vocab-db "data/processed/vocab_poc_50.sqlite" \
  --in "data/processed/batch_results.json"
```

### Step 4: Verify & Query Two-Axis Links

Verify imported counts and inspect both output axes (**Axis 1: Prefix/Root/Suffix Morphology** + **Axis 2: Contextual Usage & Similar Questions via `matched_sense_id` / `matched_synset_id`**):

```bash
python3 ".agents/skills/exam-vocab-analyzer/scripts/exam_bridge.py" summary \
  --exam-db "data/processed/past_exams/exam_questions.sqlite" \
  --vocab-db "data/processed/vocab_poc_50.sqlite"
```

Any question with `needs_human_review = 1` (low/medium confidence, disagreement with official answer key, or missing database sense) must be flagged for manual review before finalizing study materials.
