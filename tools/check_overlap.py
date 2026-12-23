"""Compare all topic files with each other and report where they overlap or disagree.

    python tools/check_overlap.py                              everything in knowledge/, set folders included
    python tools/check_overlap.py knowledge/denmark.knowledge  one set on its own

It reports:
  1. the same thing defined in two files (both give it a name)
  2. one alias claimed by two different entities
  3. the same fact with different values in different files
  4. sentences that say nearly the same thing in two places
  5. passages or triggers that answer to the same phrase
  6. links to things no file defines
"""
import os
import re
import sys

folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "knowledge")

entities = {}   # id -> {file: [(key, value)]}
asks = {}       # phrase -> [(file, what)]
links = []      # (file, id, key, target)
def topic_files(folder):
    found = [(n, os.path.join(folder, n)) for n in sorted(os.listdir(folder)) if n.endswith(".topic")]
    for sub in sorted(os.listdir(folder)):
        inner = os.path.join(folder, sub)
        if sub.endswith(".knowledge") and os.path.isdir(inner):
            found += [(sub + "/" + n, os.path.join(inner, n))
                      for n in sorted(os.listdir(inner)) if n.endswith(".topic")]
    return found


for name, path in topic_files(folder):
    section, cur, block = None, None, None
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]") and not line.startswith("[SUBJECT]"):
            head = line[1:-1].split()
            section, block = head[0], (head[1] if len(head) > 1 else "")
            cur = entities.setdefault(block, {}).setdefault(name, []) if section == "entity" else None
            continue
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        key, val = " ".join(key.lower().split()), val.strip()
        if section == "entity":
            cur.append((key, val))
            if key in ("in", "compare"):
                links += [(name, block, key, t.strip()) for t in val.split("|")]
        elif section == "passage" and key == "ask":
            for ph in val.lower().split("|"):
                asks.setdefault(ph.strip(), []).append((name, f"passage {block}"))
        elif section == "triggers":
            for ph in key.split(","):
                asks.setdefault(ph.strip(), []).append((name, f"trigger -> {val}"))


def words(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w != "subject"}


def alike(a, b):
    x, y = words(a), words(b)
    return bool(x and y) and 2 * len(x & y) / (len(x) + len(y)) >= 0.8


found = {n: [] for n in range(1, 7)}
named = {eid: [f for f, lines in files.items() if any(k == "name" for k, _ in lines)] for eid, files in entities.items()}
for eid, files in sorted(named.items()):
    if len(files) > 1:
        found[1].append(f"[{eid}] is given a name in {', '.join(files)}. One file should own it; the others only add lines.")

owner = {}
for eid, files in entities.items():
    for f, lines in files.items():
        for k, v in lines:
            if k == "alias":
                for a in v.lower().split("|"):
                    owner.setdefault(a.strip(), set()).add(eid)
for alias, ids in sorted(owner.items()):
    if len(ids) > 1:
        found[2].append(f"'{alias}' is an alias of {', '.join(sorted(ids))}")

for eid, files in sorted(entities.items()):
    seen = {}
    for f, lines in files.items():
        for k, v in lines:
            if k.split()[0] in ("fact", "date", "agent", "place", "kind", "num", "geo", "is", "known"):
                if k in seen and seen[k][1] != v and seen[k][0] != f:
                    found[3].append(f"[{eid}] {k}: '{seen[k][1]}' in {seen[k][0]}, but '{v}' in {f}")
                seen.setdefault(k, (f, v))
    said = [(f, v) for f, lines in files.items() for k, v in lines if k.split()[0] in ("say", "worded")
            for v in v.split(" | ")]
    for i, (f1, a) in enumerate(said):
        for f2, b in said[i + 1:]:
            if a != b and alike(a, b) or (a == b and f1 != f2):
                found[4].append(f"[{eid}] {f1}: {a[:90]}\n{' ' * (len(eid) + 5)}{f2}: {b[:90]}")

for phrase, where in sorted(asks.items()):
    if len({w for w in where}) > 1:
        found[5].append(f"'{phrase}' is used by " + "; ".join(f"{f} ({what})" for f, what in where))

for f, eid, key, target in links:
    if not named.get(target):
        found[6].append(f"{f}: [{eid}] {key}: {target}  (no file gives '{target}' a name)")

titles = {1: "Defined twice", 2: "Alias claimed twice", 3: "Facts that disagree",
          4: "Sentences that repeat", 5: "Phrases answered twice", 6: "Links to nothing"}
files = len(topic_files(folder))
print(f"{files} topic files, {len(entities)} entities in {folder}")
for n, title in titles.items():
    print(f"\n{n}. {title}: {len(found[n])}")
    for item in found[n][:40]:
        print("   " + item)
    if len(found[n]) > 40:
        print(f"   ... and {len(found[n]) - 40} more")
print("\nNo overlaps found." if not any(found.values()) else "")
sys.exit(1 if any(found.values()) else 0)
