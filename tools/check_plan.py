"""Check the plan of a set of topics, or try one file's questions on the device.

    python tools/check_plan.py knowledge/denmark.knowledge/denmark_plan.md
    python tools/check_plan.py knowledge/denmark.knowledge/denmark_plan.md --ask 3

The first form checks the plan against the rules in knowledge/WRITE_A_PLAN.md:
every block complete, every id owned once, every file only using ids that an
earlier file owns. The second form asks the device the questions of one block,
each as the start of a new conversation, and prints the answers, so the writer
of that file (and you) can read whether the file does its job.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIELDS = ("title", "scope", "leave", "main", "owns", "uses", "lists", "questions", "followups", "check", "serious")
LISTS = ("owns", "questions", "followups")
POINTS_BACK = re.compile(r"\b(it|its|they|their|them|there|that|this)\b")


def read(path):
    head, blocks, cur, field = {}, [], None, None
    for n, raw in enumerate(open(path, encoding="utf-8").read().splitlines(), 1):
        line = raw.rstrip()
        m = re.match(r"## (\d+)\. (\S+)$", line)
        if m:
            cur = {"n": int(m.group(1)), "file": m.group(2), "line": n, "owns": [], "questions": [], "followups": []}
            blocks.append(cur)
            field = None
        elif line.startswith("## ") or line.startswith("---"):
            cur, field = None, None
        elif cur is None:
            m = re.match(r"(set|about|reader|files): (.+)", line)
            if m:
                head[m.group(1)] = m.group(2).strip()
        elif line.startswith("- ") and field in LISTS:
            cur[field].append((n, line[2:].strip()))
        else:
            m = re.match(r"([a-z]+):\s*(.*)", line)
            if m and m.group(1) in FIELDS:
                field = m.group(1)
                if field not in LISTS:
                    cur[field] = m.group(2).strip()
    return head, blocks


def ids(text):
    return [] if text.strip().lower() in ("", "none") else [x.strip() for x in text.split(",") if x.strip()]


def check(path):
    head, blocks = read(path)
    bad = []
    for key in ("set", "about", "reader", "files"):
        if key not in head:
            bad.append(f"the top of the plan needs a '{key}:' line")
    setname = head.get("set", "")
    folder = os.path.basename(os.path.dirname(os.path.abspath(path)))
    if setname and folder != setname + ".knowledge":
        bad.append(f"set '{setname}' should live in a folder named {setname}.knowledge, not {folder}")
    if head.get("files", "").isdigit() and int(head["files"]) != len(blocks):
        bad.append(f"'files: {head['files']}' but the plan has {len(blocks)} blocks")
    owner, order = {}, {}
    big = len(blocks) >= 10  # the depth rules are for full sets, not for a five-file one
    for want, b in enumerate(blocks, 1):
        where = f"file {b['n']} ({b['file']})"
        if b["n"] != want:
            bad.append(f"{where}: blocks must be numbered 1, 2, 3 ... in order; expected {want}")
        if not re.fullmatch(rf"{re.escape(setname)}_[a-z0-9_]+\.topic", b["file"]):
            bad.append(f"{where}: the file name must be '{setname}_' + lower-case words + '.topic'")
        for f in FIELDS:
            if f not in b or not b[f]:
                bad.append(f"{where}: '{f}:' is missing or empty")
        mine = []
        for n, text in b["owns"]:
            parts = [p.strip() for p in text.split("|")]
            if len(parts) != 3 or not all(parts):
                bad.append(f"line {n}: an owned thing is written 'id | kind | what it covers'")
                continue
            if not re.fullmatch(r"[a-z0-9_]+", parts[0]):
                bad.append(f"line {n}: id '{parts[0]}' must be lower-case letters, digits and underscores")
            if parts[0] in owner:
                bad.append(f"line {n}: '{parts[0]}' is already owned by file {owner[parts[0]]}")
            owner.setdefault(parts[0], b["n"])
            mine.append(parts[0])
        if b.get("main") and b["main"] not in mine:
            bad.append(f"{where}: main '{b['main']}' is not among the things this file owns")
        for x in ids(b.get("serious", "")):
            if x not in mine:
                bad.append(f"{where}: serious '{x}' is not among the things this file owns")
        if len(b["questions"]) < 8:
            bad.append(f"{where}: give at least 8 questions; it has {len(b['questions'])}")
        for n, q in b["questions"] + b["followups"]:
            if q != q.lower() or q.endswith("?"):
                bad.append(f"line {n}: write questions the way people type them: lower case, no question mark")
        if 0 < len(b["followups"]) < 8:
            bad.append(f"{where}: give at least 8 follow-ups; it has {len(b['followups'])}")
        for n, q in b["followups"]:
            if not POINTS_BACK.search(q):
                bad.append(f"line {n}: a follow-up does not name the thing; it says it, its, they, there or that")
        if big and b["n"] == 1:  # the hub: the file people ask the most of
            if len(mine) < 12:
                bad.append(f"{where}: the first file is the hub of the set and owns at least 12 things; it owns {len(mine)}")
            if len(b["questions"]) < 20:
                bad.append(f"{where}: the hub needs at least 20 questions; it has {len(b['questions'])}")
            if len(b["followups"]) < 15:
                bad.append(f"{where}: the hub needs at least 15 follow-ups; it has {len(b['followups'])}")
        elif big and len(mine) < 8:
            bad.append(f"{where}: a file owns at least 8 things, or it is merged into a neighbor; it owns {len(mine)}")
        order[b["n"]] = b
    for b in blocks:  # a file may only lean on what was written before it
        for x in ids(b.get("uses", "")):
            if x not in owner:
                bad.append(f"file {b['n']} ({b['file']}): uses '{x}', which no file owns")
            elif owner[x] >= b["n"]:
                bad.append(f"file {b['n']} ({b['file']}): uses '{x}', which file {owner[x]} owns; "
                           f"a file may only use ids of earlier files")
        for num in re.findall(r"-> (\d+)", b.get("leave", "")):
            if int(num) not in order or int(num) == b["n"]:
                bad.append(f"file {b['n']} ({b['file']}): 'leave' points at file {num}, which is not another file of the plan")
    questions = sum(len(b["questions"]) for b in blocks)
    followups = sum(len(b["followups"]) for b in blocks)
    print(f"{os.path.basename(path)}: set '{setname}', {len(blocks)} files, {len(owner)} owned ids, "
          f"{questions} questions, {followups} follow-ups")
    for item in bad:
        print("  problem, " + item)
    print("No problems found." if not bad else f"{len(bad)} problem(s).")
    return 1 if bad else 0


def weak_test():
    """A test for replies that are no real answer: the device's own ways of
    saying it does not know, read from language/templates.jsonl."""
    import json
    shapes = []
    for line in open(os.path.join(HERE, "language", "templates.jsonl"), encoding="utf-8"):
        row = json.loads(line)
        if re.search(r"skill=(unknown|clarify)\b", row["in"]):
            shape = re.escape(row["out"])
            shapes.append(re.compile(re.sub(r"\\\[[A-Z_0-9]+\\\]", ".+?", shape) + r"( You can always .*)?$"))
    return lambda reply: any(s.match(reply) for s in shapes)


def ask(path, number):
    head, blocks = read(path)
    block = next((b for b in blocks if b["n"] == number), None)
    if not block:
        sys.exit(f"The plan has no file {number}.")
    os.environ.setdefault("TOPIC_MODEL_OFFLINE", "1")
    sys.path.insert(0, HERE)
    import prototype as p
    weak, missed = weak_test(), []
    print(f"File {number}, {block['file']}: {len(block['questions'])} questions, each asked fresh.\n")
    for _, q in block["questions"]:
        p.STATE.update(last=None, offer=None, plan=None, focus=None, measure=None)
        reply = p.answer(q)
        print("> " + q)
        print("  " + reply + "\n")
        if weak(reply):
            missed.append(("question", q, "the device said it does not know"))
    main = p.BY_ID.get(block.get("main"))
    if block["followups"] and not main:
        print(f"The follow-ups need '{block.get('main')}', which is not in the knowledge folder yet.")
    elif block["followups"]:
        opener = f"what is {main['aliases'][0]}"
        print(f"{len(block['followups'])} follow-ups. Before each one the device is asked '{opener}', "
              f"so it knows what 'it' is.\n")
        for _, q in block["followups"]:
            p.STATE.update(last=None, offer=None, plan=None, focus=None, measure=None)
            first = p.answer(opener)
            reply = p.answer(q)
            print("> " + q)
            print("  " + reply + "\n")
            if weak(reply):
                missed.append(("follow-up", q, "the device said it does not know"))
            elif reply.strip() == first.strip() or any(
                    reply.startswith(p.finish(w, {"SUBJECT": main["name"]}))
                    for w in main.get("worded", {}).get("is", [])):
                missed.append(("follow-up", q, "the device only repeated what the thing is"))
    total = len(block["questions"]) + len(block["followups"])
    if missed:
        print(f"{len(missed)} of {total} got no real answer:")
        for kind, q, why in missed:
            print(f"  no answer, {kind}: {q}  ({why})")
        print("Give each of these a judge line, an ask phrase on a fact, or a passage, and run this again.")
    else:
        print(f"All {total} got an answer. Read them: an answer can still be the wrong one.")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    if "--ask" in args:
        ask(args[0], int(args[args.index("--ask") + 1]))
    else:
        sys.exit(check(args[0]))
