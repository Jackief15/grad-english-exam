"""Select 50 representative CEEC Level 5-6 words (30 family-clustered + 20 stratified random)."""
import json
import random
from pathlib import Path

BASE_DIR = Path("/Users/Jackie/Desktop/English Vocabulary")
CEEC_PATH = BASE_DIR / "data/raw/ceec_108_6k.json"
OUT_PATH = BASE_DIR / "data/processed/poc_50_selection.json"

FAMILY_CANDIDATES = [
    # -spect-/-spec- (look)
    "perspective", "prospect", "respective", "spectacular",
    # -cap-/-cep-/-cip-/-ceiv- (take/seize)
    "conceive", "perceive", "anticipate", "recipient",
    # -ced-/-ceed-/-cess- (go/yield)
    "accessible", "concede", "precede", "recession",
    # -vert-/-vers- (turn)
    "adverse", "controversial", "divert", "versatile",
    # -mit-/-miss- (send)
    "submit", "transmit", "emission", "permissible",
    # -scrib-/-script- (write)
    "prescribe", "subscribe", "manuscript",
    # -rupt- (break)
    "abrupt", "corrupt", "disrupt",
    # -duc-/-dict-/-tract-/-ject-
    "induce", "contradict", "distract", "subjective",
]


def main() -> None:
    ceec = json.loads(CEEC_PATH.read_text(encoding="utf-8"))
    by_word = {}
    for entry in ceec:
        lvl = str(entry["Level"])
        if lvl in ("5", "6"):
            w = entry["Word"].strip().lower()
            if w not in by_word:
                by_word[w] = {
                    "word": w,
                    "ceec_level": int(lvl),
                    "ceec_pos": entry.get("PartsOfSpeech", []),
                }

    selected = []
    chosen_set = set()
    for w in FAMILY_CANDIDATES:
        assert w in by_word, f"Word {w} not found in CEEC L5-6!"
        item = dict(by_word[w])
        item["sample_group"] = "family_benchmark"
        selected.append(item)
        chosen_set.add(w)

    rng = random.Random(42)
    l5_pool = sorted(w for w, v in by_word.items() if v["ceec_level"] == 5 and w not in chosen_set)
    l6_pool = sorted(w for w, v in by_word.items() if v["ceec_level"] == 6 and w not in chosen_set)

    rand_l5 = rng.sample(l5_pool, 10)
    rand_l6 = rng.sample(l6_pool, 10)

    for w in sorted(rand_l5) + sorted(rand_l6):
        item = dict(by_word[w])
        item["sample_group"] = "random_benchmark"
        selected.append(item)
        chosen_set.add(w)

    assert len(selected) == 50
    OUT_PATH.write_text(json.dumps(selected, indent=2, ensure_ascii=False), encoding="utf-8")

    l5_cnt = sum(1 for x in selected if x["ceec_level"] == 5)
    l6_cnt = sum(1 for x in selected if x["ceec_level"] == 6)
    print(f"Selected {len(selected)} words (Level 5: {l5_cnt}, Level 6: {l6_cnt})")
    print("Family benchmark (30):", [x["word"] for x in selected if x["sample_group"] == "family_benchmark"])
    print("Random L5 (10):", [x["word"] for x in selected if x["sample_group"] == "random_benchmark" and x["ceec_level"] == 5])
    print("Random L6 (10):", [x["word"] for x in selected if x["sample_group"] == "random_benchmark" and x["ceec_level"] == 6])


if __name__ == "__main__":
    main()
