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

### Step 0: Settle the Verb Questions, Then Build Track A

Many questions test four verbs and inflect them only because the sentence needs it (*The crop was _____*: deluded / required / endangered / **contaminated**). The word list must then hold the plain verbs: *contaminate*, not *contaminated*. The import keeps the printed form, and the build keeps any form that the dictionary also lists as an adjective or noun, so this decision is yours.

1. List the questions whose options are all verb forms:

   ```bash
   python3 ".agents/skills/exam-vocab-analyzer/scripts/exam_bridge.py" verbs \
     --exam-db "data/processed/past_exams/exam_questions.sqlite" --exam-id NCCU_A_115
   ```

2. Read each stem and decide whether it is a verb question:
   - **Yes**: the blank is the verb of its clause or part of it, whatever the form: past tense, perfect, progressive, passive (*was _____ in a snowstorm*), gerund after a preposition or verb (*by _____ to these precautions*), *the* + -ing + *of* (*the _____ of vectors*: breeding), *become / get* + participle (*becoming _____*: commercialized), or participle phrase (*_____ by a UN representative, the talks…*).
   - **No**: the blank is a noun that is not an -ing form (*the _____ are high*: stakes), part of a fixed expression (*a stepping stone*), or an adjective with a meaning of its own (*a distinguished professor*). Questions that mix verb forms with real adjectives or nouns are not listed and stay as printed.
   - Passive or adjective? If *by* + agent, an adverb of manner or "someone did this to it" fits the sentence, it is a verb question.
3. Record the verb questions. **All four options** become base verbs, distractors included:

   ```bash
   python3 ".agents/skills/exam-vocab-analyzer/scripts/exam_bridge.py" verbs \
     --exam-db "data/processed/past_exams/exam_questions.sqlite" --set NCCU_A_115_Q13
   ```

   This writes `data/processed/verb_questions.json`. Check the base forms it prints in step 1, and correct a wrong one there by hand (*lambasting* → `lambast` or `lambaste`). Delete a line to undo it. The exam text itself is never changed.
4. Build. `vocab_master.sqlite` comes from the questions in `exam_questions.sqlite`, so do this after every import or change above, **before** `prepare`:

   ```bash
   python3 src/build_site_data.py
   ```

**Questions that already have an analysis**: recording one changes its words, so its old sense link no longer fits and the build warns. Run `prepare` with `--include-analyzed --question-id <ids>`, align them again (Step 2), update them in the exam's `_results.json`, and import. Then run `root_review.py check` (Step 5), because notes and corrections on the old form (*strengthened*) do not carry over to the verb (*strengthen*).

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

If you notice while solving that a question tests verbs but its `lemma`s are still inflected, go back to Step 0 and record it instead of picking an adjective sense.

Check the file and fix every `ERROR`. It also reports verb questions that were not recorded:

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

### Step 5: Flag Doubtful Word Parts

The prefixes, roots and suffixes are picked automatically and some are wrong. Review the prefixes, roots and suffixes of every new word of the exam, distractors included, and record the doubtful or missing ones. **Do not change the word parts.**

```bash
python3 ".agents/skills/exam-vocab-analyzer/scripts/root_review.py" list --exam-id NCCU_A_115
```

Reference-list words that no exam uses (L5–L6) are listed with `--level 5 6` instead; their `exams` value is `CEEC_L5` or `CEEC_L6`.

Add one row per doubtful link to `data/processed/root_review.csv`:

- `part` and `current`: exactly as `list` prints them (`root`, `latin:capio`). For a missing part, leave `current` blank.
- `verdict`: `錯誤` when the origin is clear and the link contradicts it; `存疑` when sources disagree or the link is only distant; `缺漏` when a clear part is not linked at all; `詞形` when the root is right but duplicated or not reduced to its base form, which splits a word family.
- `suggestion` and `reason`: in Traditional Chinese. For `缺漏`, start `suggestion` with the key to add, such as `latin:candeo（發光）`, so that `check` can tell when it is done. Look the word up in `etymology_index.sqlite` (table `etym`) before you write either, and say when the source itself gives the right origin.
- `status`: leave blank. It becomes `已修正` once a correction is applied; the user may write their own decision.

Where each part came from is in `vocab_master.sqlite`: `words.part_sources` (one line per word), `word_morphemes.source` (with the entry it was read from) and `morphemes.meaning_source`. Categories: etymology-db, MorphyNet, 程式推斷 (guessed from spelling, check these first), 人工更正, 人工補充.

Patterns behind most errors so far:

1. **Same spelling, different word**: accents are dropped, so *lātus* (carried) replaces *latus* (side), and *undermine* gets the *mina* weight unit.
2. **"Related" read as "derived"**: *habeō* lists *capiō* as related, so *habitat* and *doubt* got -cap-. English words that are only cognates of a Latin one (*come*, *veniō*) belong here too.
3. **Word ending read as a suffix**: -ise in *comprise*, -al in *conceal*, -ist in *consist*.

Then run `root_review.py check`. It reports rows that do not match the database.

**When the user asks to correct reviewed rows**, never edit `vocab_master.sqlite` or `vocab_data.json` (the next build overwrites them):

Before correcting word by word, look for the cause in `etymology_index.sqlite`; `src/pipeline.py` already handles the first three, so a new case of them is worth fixing there, and then every other word whose parts change needs a look too:
- **Mention taken as origin**: `etymologically_related_to` only means the entry mentions that word (often a cognate).
- **Another word with the same spelling**: etymology-db merges them into one entry, in page order; only the first etymology is used (`first_etymology`).
- **Word ending taken as a suffix**: *con-sent*, *com-pile* (`suffix_is_part_of_root`).
- **Source data**: merged Latin homographs (*ligō* / *legō*), loan translations listed as `derived_from`, wrong MorphyNet splits, and missing entries. Correct these by hand:

1. Add the word to [word_part_corrections.json](../../../src/word_part_corrections.json): under `root`, `prefix`, `suffix` or `compound`, map the wrong key to the right one, or to `null` to drop it. Use a key that already exists where there is one, so the word joins that family; define a new one under `parts`. `add_root`, `add_prefix` and `add_suffix` list parts that are missing altogether. `drop_pie` and `drop_lineage` remove the wrong branch from the lineage. Native words keep no root, like the rest of the database.
2. Record everything that `etymology_index.sqlite` or MorphyNet does not state, such as a root you supplied, a meaning you wrote or a part you split off, in `data/processed/root_review_manual.csv`, so the user can check it in a dictionary. The build reads this file (`words`, `part`, `key`) to label those parts 人工補充 instead of 人工更正, so fill it in first.
3. Run `python3 src/build_site_data.py`. A `WARNING` means a correction no longer matches what was picked automatically.
4. Set `status` to `已修正`, run `root_review.py check`, and confirm that only the intended words changed.

## Report

Give the derived answers, labelled as derived (推導答案，非官方). List the questions recorded as verb questions, and any you were unsure about. List every question that needs review with its reason: uncertain answer, or no matching sense. Give the number of word parts added to `root_review.csv`.
