"""Check an analysis JSON against the payload it was made from, before importing it.

Usage: python3 check_results.py --payload data/work/X_payload.json --in data/processed/analyses/X_results.json

ERROR lines must be fixed. CHECK lines need a second look. Exit status is 1 if there is any ERROR.
"""
import argparse
import json
import re
from pathlib import Path

SCHEMA = Path(__file__).resolve().parents[1] / "resources" / "analysis_output_schema.json"


def norm(text):
    text = re.sub(r"</?u>|\*|\{\{\d+\}\}", " ", text.replace("’", "'"))
    return " ".join(re.sub(r"[^a-z0-9' -]", " ", text.lower()).split())


def check(question, item):
    """Yield (level, message) for one analysed question."""
    options = {o["label"]: o for o in question["options"]}
    answer = options.get(item["predicted_answer"])
    if answer is None:
        yield "ERROR", f"answer {item['predicted_answer']} is not an option"
        return
    if item["answer_text"] != answer["text"]:
        yield "ERROR", f"answer_text {item['answer_text']!r} is not the text of option {answer['label']}"

    analysed = {o["label"]: o for o in item["option_analyses"]}
    if len(analysed) != len(item["option_analyses"]) or set(analysed) != set(options):
        yield "ERROR", f"option_analyses cover {sorted(analysed)}, expected {sorted(options)}"
    for label in analysed.keys() & options.keys():
        if analysed[label]["text"] != options[label]["text"]:
            yield "ERROR", f"option {label}: text differs from the exam"
        if analysed[label]["is_correct"] != (label == answer["label"]):
            yield "ERROR", f"option {label}: is_correct contradicts predicted_answer"
        if not analysed[label]["brief_note"].strip():
            yield "ERROR", f"option {label}: empty brief_note"

    inflected = [f"{o['lemma']} -> {o['verb_base']}" for o in options.values() if o.get("verb_base") and o["lemma"] != o["verb_base"]]
    if item["question_usage"]["pos_in_context"].startswith("v") and inflected:
        yield "ERROR", f"tests verbs, but the word list has {', '.join(inflected)}: run `exam_bridge.py verbs --set {item['question_id']}`, rebuild, prepare and align again"

    sense, review = item["matched_sense_id"], item["needs_human_review"]
    if sense is not None:
        candidate = next((c for c in answer["candidate_senses"] if c["sense_id"] == sense), None)
        if candidate is None:
            yield "ERROR", f"sense {sense} is not a candidate of option {answer['label']}"
        else:
            if candidate["synset_id"] != item["matched_synset_id"]:
                yield "ERROR", f"matched_synset_id should be {candidate['synset_id']}"
            if item["answer_lemma"] != answer["lemma"]:
                yield "ERROR", f"answer_lemma should be {answer['lemma']!r}"
    elif not review or not item.get("fallback_usage_note"):
        yield "ERROR", "no sense matched: needs_human_review must be true and fallback_usage_note filled"
    if item["confidence"] != "high" and not review:
        yield "ERROR", "confidence is not high: needs_human_review must be true"
    if question["official_answer"] and question["official_answer"] != answer["label"] and not review:
        yield "ERROR", f"differs from the official answer {question['official_answer']}: needs_human_review must be true"

    text, usage = question["stem"] or question.get("passage_excerpt") or "", item["question_usage"]
    filled = re.sub(r"_{3,}", answer["text"], text).replace("{{%d}}" % question["number"], answer["text"])
    collocation = usage["collocation_in_stem"]
    if norm(collocation) not in norm(filled):
        yield "ERROR", f"collocation {collocation!r} is not in the completed sentence"
    if not 2 <= len(collocation.split()) <= 5:
        yield "CHECK", f"collocation {collocation!r} is not 2-5 words"
    for quote in re.findall(r'"([^"]+)"', usage["context_cue"]):
        if any(norm(part) not in norm(text) for part in re.split(r"\.\.\.|…|_{3,}", quote)):
            yield "CHECK", f"context_cue quotes {quote!r}, which is not in the question"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--payload", required=True)
    parser.add_argument("--in", dest="results", required=True)
    args = parser.parse_args()
    questions = {q["question_id"]: q for q in json.loads(Path(args.payload).read_text(encoding="utf-8"))["questions"]}
    results = json.loads(Path(args.results).read_text(encoding="utf-8"))

    import jsonschema
    problems = list(jsonschema.Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8"))).iter_errors(results))
    for p in problems:
        print("ERROR schema:", "/".join(map(str, p.absolute_path)), p.message[:160])
    if problems:
        raise SystemExit(1)

    found = [("ERROR", "not analysed: " + qid) for qid in questions if qid not in {a["question_id"] for a in results["analyses"]}]
    done = set()
    for item in results["analyses"]:
        qid = item["question_id"]
        if qid not in questions or qid in done:
            found.append(("ERROR", f"{qid}: {'repeated' if qid in done else 'not in the payload'}"))
            continue
        done.add(qid)
        found += [(level, f"{qid}: {message}") for level, message in check(questions[qid], item)]
    for level, message in sorted(found, reverse=True, key=lambda f: f[0]):
        print(level, message)
    errors = sum(level == "ERROR" for level, _ in found)
    review = [a["question_id"] for a in results["analyses"] if a["needs_human_review"]]
    print(f"{len(done)}/{len(questions)} questions, {errors} errors, {len(review)} need human review: {', '.join(review)}")
    raise SystemExit(errors > 0)


if __name__ == "__main__":
    main()
