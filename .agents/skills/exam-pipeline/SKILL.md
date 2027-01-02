---
name: exam-pipeline
description: >-
  Add past exam papers to the vocabulary site from start to finish: transcribe
  the PDF, import it, derive answers with explanations, rebuild the site data,
  verify, and publish. Use when asked to 新增考卷 / 處理某校某年的考古題 / 更新網站資料, or to
  run any several of these stages together.
---

# Exam Pipeline

Order matters: the vocabulary database is built from the imported questions, and the solver picks senses from that database.

| # | Stage | How | Done when |
|---|---|---|---|
| 1 | Transcribe | skill `exam-transcriber`, steps 1–4 | `check_transcription.py` shows no `ERROR`, and every `CHECK` was settled from the image |
| 2 | Import | `python3 src/build_exam_import.py` | question count rises by exactly the new questions |
| 3 | Settle verb questions, add the new words | skill `exam-vocab-analyzer`, step 0 | every question that `verbs` lists was judged; new words appear in `vocab_master.sqlite`, verb questions as base verbs |
| 4 | Solve | skill `exam-vocab-analyzer`, steps 1–3 | `check_results.py` shows no `ERROR`; import reports N/N |
| 5 | Rebuild with analyses | `python3 src/build_site_data.py` | no `WARNING` lines |
| 6 | Verify | `python3 .agents/skills/exam-pipeline/scripts/verify_build.py` | no `ERROR`, and every `CHECK` is explained |
| 7 | Flag doubtful word parts | skill `exam-vocab-analyzer`, step 5 | every new word reviewed; `root_review.py check` reports 0 to fix |
| 8 | Look at the site | `python3 -m http.server 8000`, then open a new question and press 顯示解析 | answer, review flag and definition are shown |
| 9 | Publish | see below | the live files match the commit |

Do only the stages the user asked for. If they name one stage, check that the earlier ones are done and run just that one. Finish one paper before starting the next, so a mistake stays small.

## Rules

- **Derived is not official.** Your answers go through `exam-vocab-analyzer` only, and the site labels them 推導答案（非官方）. `answers.csv` takes official keys only.
- **Official answers**: when the user supplies a key, fill `answer` and `answer_source` in `answers.csv`, run stage 2, and report every question where the key differs from the derived answer. The site does not show official answers yet.
- **Word roots come from etymology-db through `src/pipeline.py`.** If a root looks wrong, look up the source rows in `etymology_index.sqlite` first, and record it in `data/processed/root_review.csv`. Do not change roots as part of adding an exam; corrections the user approved go in `src/word_part_corrections.json`, which the build applies.
- **Do not rename exam ids** once questions have answers or analyses.
- **Other sessions may edit this project.** Run `git status` before you start and again before you commit. If a file changed that you did not touch, leave it out and tell the user.

## Publish

Commit or push only when the user asks. The site is public, and GitHub Pages serves `main` from the repository root.

1. `git fetch`, then confirm that `main` is not behind `origin/main`.
2. Stage files by name, never `git add -A`. Usually: the new `data/processed/past_exams/<id>.md`, `answers.csv`, `exam_questions.json`, `exam_questions.sqlite`, `data/processed/analyses/<id>_results.json`, `data/processed/root_review.csv`, `data/processed/root_review_manual.csv`, `src/word_part_corrections.json`, `data/processed/verb_questions.json`, `data/processed/vocab_master.sqlite`, `assets/vocab_data.json`.
3. Read `git diff --cached --stat`, commit, push.
4. Deployment takes a minute or two. Compare `https://jackief15.github.io/grad-english-exam/assets/vocab_data.json` with the committed file before saying it is live.

`past exams/` and `data/work/` are git-ignored. Keep the PDFs and page images out of the repository.

## Prompts to start from

- 「用 exam-pipeline 處理 past exams/NCCU_115.pdf，做到第 8 步，先不要推送。」
- 「用 exam-transcriber 轉錄 NCCU_114.pdf 的英文 A，只轉錄和檢查。」
- 「用 exam-vocab-analyzer 解 NCCU_A_115 的字彙題。」
- 「這是臺大 115 的官方解答（附檔），填進 answers.csv，列出和推導答案不同的題目。」
