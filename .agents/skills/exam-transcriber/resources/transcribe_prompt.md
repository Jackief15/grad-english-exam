# Prompt: transcribe one exam paper

Works on its own with any model that reads images. Attach the page images and `markdown_format.md`, and fill in the braces.

```text
Transcribe this scanned English exam paper into Markdown.

Paper: {{ID}}   Source: {{PDF_PATH}}
Pages attached, in order: PDF pages {{FIRST}}–{{LAST}} (printed pages 1–{{N}})

Follow markdown_format.md exactly. Output only the Markdown file, with no code fence and no comments.

ACCURACY
- Copy what is printed, word for word, including spelling, grammar, punctuation, capitals and quotation marks.
- Keep the paper's own mistakes ("simulate" for "stimulate", "brillant", two identical options). Do not correct them; list them after the file is done.
- Transcribe only what you can see. If a word cannot be read, write [illegible] and report it. Never fill it in from context or from memory of the source article.
- Do not answer the questions, mark answers, or copy handwritten answers. Handwritten corrections by the examiners to headings or scores do count as part of the paper.
- Do not summarize or shorten long passages.

LAYOUT
- Join lines that were broken only by the page width, and rejoin words hyphenated at a line end. Keep real paragraph breaks.
- Leave out running headers, the 考試科目 table, page footers, watermarks, 背面/接次頁 notes and empty answer brackets "(    )" before a question.
- Keep source notes such as "(Adapted from …)" as the last paragraph of the passage.
- When the instruction is printed on the same line as the section heading, put the heading after "## " and the rest after "> ".
- Keep bold, italics and underlining inside passages and stems: later questions refer to "the underlined word".
- Options printed on one line become one list item each. Check the order when they are set in two columns.
- Put "<!-- p.N -->" exactly where each printed page starts, even in the middle of a sentence or between a stem and its options.

BEFORE YOU FINISH
- Questions run from 1 to the last number without gaps, and each has all its options.
- Every cloze blank {{n}} has a question ### n, and the other way round.
- The last line of each page continues correctly onto the next page.
```

After saving the file, run `check_transcription.py` and settle each `CHECK` against the page image.
