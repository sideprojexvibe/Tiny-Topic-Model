"""Step 1. Export the plans the prototype can build, with the facts removed.

    python3 tools/export_plans.py            -> model/plans.jsonl

For every subject in the practice set (tests/knowledge) this asks the prototype's own plan builder for
the sentences it would say, cuts them into groups of 1 to 4 sentences (the size
the model words at a time), and writes each distinct shape once, for every
tone. One filled-in example is kept beside each shape so the writer in step 2
sees real values. No model and no network are involved.
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
# The plans come from the practice set in tests/knowledge, not from your own
# topics. The model learns kinds of sentence, never facts, and the practice set
# was built to contain every kind. Your own topics need no export.
os.environ.setdefault("TOPIC_MODEL_KNOWLEDGE", os.path.join(HERE, "tests", "knowledge"))
os.environ.setdefault("TOPIC_MODEL_OFFLINE", "1")
import prototype as p  # noqa: E402

TONES = ("neutral", "friendly", "brief", "formal")
random.seed(1)
shapes = {}
for subj in p.FACTS["subjects"]:
    for audience in ("general", "child"):
        items = p.build_plan(subj, audience)
        groups = []
        for size in range(1, p.MODEL["max_items"] + 1):
            cut = p.model_groups(items, size)  # the start of an answer, then what 'more' continues with
            groups += [(g, n == 0) for n, g in enumerate(cut)]
            if len(items) > size:  # other mixes, so the model sees more than fixed orders
                for _ in range(6):
                    pick = sorted(random.sample(range(len(items)), size))
                    if all(i - 1 in pick for i in pick if items[i].get("attach")):
                        groups.append(([items[i] for i in pick], pick[0] == 0))
        for group, opening in groups:
            if not group:
                continue
            for tone in TONES:
                plan, slots = p.plan_line(group, subj, tone, opening)
                shapes.setdefault(plan, slots)

real = len(shapes)
path = os.path.join(HERE, "model", "plans.jsonl")
kept = {}  # plan -> row, from earlier exports
if os.path.exists(path):
    with open(path, encoding="utf-8") as f:
        kept = {row["plan"]: row for row in map(json.loads, f)}

# ---------------------------------------------------------------- balanced plans
# The plans above only hold the combinations today's subjects happen to have, so
# rare kinds of fact (lifespan, speed, published...) appear in a handful of them
# and the model never learns their wording. Below, every kind of fact is combined
# freely with the others, the same number of times each. The example values are
# then stitched from different subjects: they only show the grammar.
import copy  # noqa: E402

TARGET = 100  # every kind of fact should appear in at least this many plans
SIZE_LIKE = ("property/size", "property/height", "property/length", "property/depth",
             "property/width", "property/area")


def base_of(item, subj):
    """The kind of a plan item without its tense: 'property/height approx'."""
    label = p.plan_line([item], subj, "neutral", False)[0].split(" | ")[1]
    return label.split(":")[0][2:].replace(" past", "")


catalogue = {"thing": {}, "person": {}}  # group -> kind -> {"pres": [...], "past": [...]}
hosts = {}
for subj in p.FACTS["subjects"]:
    pron = subj.get("pronoun", "it" if subj["num"] == "sg" else "they")
    group = "person" if pron in ("he", "she") else "thing"
    hosts.setdefault(pron, []).append(subj)
    for audience in ("general", "child"):
        for it in p.build_plan(subj, audience):
            past = "text" not in it and "past" in (it["tags"].get("tense"), it["tags"].get("_tense"))
            catalogue[group].setdefault(base_of(it, subj), {"pres": [], "past": []})[
                "past" if past else "pres"].append((it, subj["name"]))


def borrow(kind, group, past, host):
    """An example item of this kind, re-pointed at the host subject."""
    forms = catalogue[group][kind]
    it, owner = random.choice(forms["past" if past and forms["past"] else "pres"] or forms["past"])
    it = copy.deepcopy(it)
    if "text" in it:
        it["text"] = it["text"].replace(owner, host["name"])
    elif it["slots"].get("SUBJECT") == owner:
        it["slots"]["SUBJECT"] = host["name"]
    return it


counts = {}  # how many plans each kind of fact is in already
for plan in list(kept) + list(shapes):
    for part in plan.split(" | ", 1)[1].split(" ; "):
        kind = part.split(":")[0][2:].replace(" past", "")
        counts[kind] = counts.get(kind, 0) + 1
random.seed(2)
for group, prons in (("thing", ("it", "they")), ("person", ("he", "she"))):
    kinds = sorted(catalogue[group])
    openers = [k for k in kinds if k.startswith(("define/", "who/person"))]
    others = [k for k in kinds if k not in openers and not k.startswith("derive/")]
    ratios = [k for k in kinds if k.startswith("derive/")]
    for pron in prons:
        if pron not in hosts:
            continue
        for kind in kinds:
            for attempt in range(TARGET * 3):
                if counts.get(kind, 0) >= TARGET:
                    break
                for tone in (TONES[attempt % 4],):
                    host = dict(random.choice(hosts[pron]), pronoun=pron)
                    past = random.random() < 0.2
                    opening = kind in openers or random.random() < 0.5
                    chosen = [] if kind in openers or kind in ratios else [kind]
                    while len(chosen) < random.randint(1, p.MODEL["max_items"]) - opening:
                        extra = random.choice(others)
                        limit = 3 if extra == "say" else 2 if extra.endswith("/verb") else 1
                        if chosen.count(extra) < limit:
                            chosen.append(extra)
                    random.shuffle(chosen)
                    if kind in ratios or (ratios and random.random() < 0.15):
                        sized = [k for k in chosen if k.startswith(SIZE_LIKE)] or [
                            random.choice([k for k in others if k.startswith(SIZE_LIKE)])]
                        chosen = [k for k in chosen if k != sized[0]]
                        at = random.randint(0, len(chosen))
                        chosen[at:at] = [sized[0], random.choice(ratios)]  # a ratio follows its measure
                    if opening:
                        chosen.insert(0, kind if kind in openers else random.choice(openers))
                    chosen = chosen[:p.MODEL["max_items"] + 1]
                    items = [borrow(k, group, past, host) for k in chosen]
                    plan, slots = p.plan_line(items, host, tone, opening)
                    if plan not in shapes and plan not in kept:
                        shapes[plan] = slots
                        for k in chosen:
                            counts[k] = counts.get(k, 0) + 1

os.makedirs(os.path.join(HERE, "model"), exist_ok=True)
next_id = max((r["id"] for r in kept.values()), default=0) + 1
first_new_id = next_id
rows = list(kept.values())  # every plan ever exported stays, so pairs written for it stay usable
for plan, slots in sorted(shapes.items()):
    if plan not in kept:
        rows.append({"id": next_id, "plan": plan, "example": slots})
        next_id += 1
with open(path, "w", encoding="utf-8") as f:
    for row in sorted(rows, key=lambda r: r["id"]):
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
fresh = sum(1 for r in rows if r["id"] >= first_new_id)
print(f"{len(rows)} plan shapes -> {path}")
print(f"  {len(kept)} from earlier exports, {fresh} new ones that still need paragraphs.")
low = sorted(counts.items(), key=lambda kv: kv[1])[:3]
if low:
    print(f"  every kind of fact is in at least {low[0][1]} plans (fewest: {', '.join(k for k, _ in low)})")
if not p.FACTS["subjects"]:
    print("  There are no topics in knowledge/ yet, so nothing new was exported.")
