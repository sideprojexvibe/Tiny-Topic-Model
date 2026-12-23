"""Step 3. Check the written pairs and turn the good ones into training data.

    python3 tools/check_pairs.py                  reads model/pairs.jsonl
    python3 tools/check_pairs.py other_file.jsonl

Each line of the pairs file is {"id": 12, "out": "paragraph with [PLACEHOLDERS]"}.
The plan is looked up by its id in model/plans.jsonl.

Writes:
  model/pairs_rejected.jsonl   pairs that broke a rule, with the reason
  model/val_plans.jsonl        the plans held back for scoring (about 1 in 10)
  model/train_data/dataNN.json shards in the layout llama2.c reads:
                               data00.json = held-back plans, the rest = training
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import prototype as p  # noqa: E402

MODEL_DIR = os.path.join(HERE, "model")
SHARD = 2000  # pairs per training file

plans = {}
with open(os.path.join(MODEL_DIR, "plans.jsonl"), encoding="utf-8") as f:
    for line in f:
        row = json.loads(line)
        plans[row["id"]] = row

source = sys.argv[1] if len(sys.argv) > 1 else os.path.join(MODEL_DIR, "pairs.jsonl")
good, rejected, seen = {}, [], set()
with open(source, encoding="utf-8") as f:
    for number, line in enumerate(f, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            plan, out = plans[row["id"]]["plan"], " ".join(row["out"].split())
        except (ValueError, KeyError, TypeError, AttributeError):
            rejected.append({"line": number, "why": ["not a valid line, or unknown plan id"]})
            continue
        problems = p.check_wording(plan, out)
        if (row["id"], out) in seen:
            problems.append("same paragraph twice for this plan")
        if problems:
            rejected.append({"line": number, "id": row["id"], "out": out, "why": problems})
            continue
        seen.add((row["id"], out))
        good.setdefault(row["id"], []).append(out)

with open(os.path.join(MODEL_DIR, "pairs_rejected.jsonl"), "w", encoding="utf-8") as f:
    for r in rejected:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

# Hold back whole plans, not single pairs, so the score is on plans never trained on.
# The same sentence pattern exists in four tones; all four are held back together,
# otherwise the model has seen three near-copies of every "unseen" plan.
import zlib  # noqa: E402


def pattern(i):
    head, body = plans[i]["plan"].split(" | ", 1)
    return " ".join(w for w in head.split() if not w.startswith("tone=")) + " | " + body


val_ids = {i for i in good if zlib.crc32(pattern(i).encode()) % 10 == 0}
story = lambda i, out: {"story": f"{plans[i]['plan']} => {out}"}  # noqa: E731
val = [story(i, out) for i in sorted(val_ids) for out in good[i]]
train = [story(i, out) for i in sorted(good) if i not in val_ids for out in good[i]]

data_dir = os.path.join(MODEL_DIR, "train_data")
os.makedirs(data_dir, exist_ok=True)
for name in os.listdir(data_dir):
    if name.startswith("data") and name.endswith(".json"):
        os.remove(os.path.join(data_dir, name))
shards = [val] + [train[i:i + SHARD] for i in range(0, len(train), SHARD)]
for n, shard in enumerate(shards):
    with open(os.path.join(data_dir, f"data{n:02d}.json"), "w", encoding="utf-8") as f:
        json.dump(shard, f, ensure_ascii=False)
with open(os.path.join(MODEL_DIR, "val_plans.jsonl"), "w", encoding="utf-8") as f:
    for i in sorted(val_ids):
        f.write(json.dumps(plans[i], ensure_ascii=False) + "\n")

# Every word the good paragraphs use. The prototype refuses model output that
# contains any other word, which catches made-up words such as 'tipically'.
import re  # noqa: E402
words = set()
for outs in good.values():
    for out in outs:
        words.update(re.findall(r"[a-z]+(?:'[a-z]+)?", re.sub(r"\[[^\[\]]*\]", " ", out).lower()))
with open(os.path.join(MODEL_DIR, "vocab.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(sorted(words)) + "\n")

total = sum(len(v) for v in good.values())
thin = [i for i in plans if len(good.get(i, [])) < 3]
longest = max((len(s["story"]) for s in val + train), default=0)
print(f"good pairs      : {total}")
print(f"rejected        : {len(rejected)}  (reasons in model/pairs_rejected.jsonl)")
print(f"plans covered   : {len(good)} of {len(plans)}")
print(f"plans with < 3  : {len(thin)}" + (f"  (first ids: {thin[:12]})" if thin else ""))
print(f"training pairs  : {len(train)} in {len(shards) - 1} file(s);  held back: {len(val)} pairs from {len(val_ids)} plans")
print(f"longest line    : {longest} characters")
print(f"word list       : {len(words)} words -> model/vocab.txt")
if not val or not train:
    print("Not enough pairs yet for both a training file and a held-back file.")
else:
    print(f"Next: copy model/train_data/*.json into llama2.c/data/TinyStories_all_data/ (see model/STEPS.md, step 4).")
