"""Check a .topic file: is every line valid, and does the prototype answer from it?

    python tools/check_topic.py knowledge/kilimanjaro.topic

Part 1 reads the file line by line and lists every line that breaks the format.
Part 2 loads the whole knowledge folder in the prototype and asks about every
entity in the file, to catch anything that makes an answer fail.
Part 3 prints how deep the file is, so thin entities are easy to spot.
"""
import os
import json
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

FACT_CLASSES = {"size", "height", "elevation", "length", "depth", "width", "weight", "distance", "age",
                "speed", "temperature", "duration_take", "duration_last", "lifespan", "population",
                "price", "area", "measured", "generic", "material"}
DATE_CLASSES = {"birth", "death", "created", "founded", "discovered", "invented", "built", "published",
                "released", "started", "ended"}
AGENT_CLASSES = {"inventor", "discoverer", "author", "builder", "creator", "designer", "founder",
                 "painter", "composer", "director"}
PLACE_CLASSES = {"location", "birthplace", "habitat", "origin"}
PLACE_STARTS = {"in", "on", "at", "near", "between", "off", "along", "around", "across", "by", "above",
                "below", "beside", "within", "throughout", "north", "south", "east", "west", "inside",
                "outside", "under", "over", "next", "close", "just", "about", "from"}
DATE_STARTS = {"in", "on", "around", "about", "between", "from", "during", "before", "after", "by",
               "since", "until", "roughly", "more", "over", "nearly", "almost", "some"}
LINKS = {"opening", "same", "addition", "time", "cause"}
STEPS = {"define", "say", "analogy", "prop", "why", "born", "where", "when", "agent"}


# Lines the device says out loud, checked for voice (see "Voice" and "Measurements"
# in knowledge/WRITE_A_TOPIC.md).
SPOKEN = {"say", "worded", "more", "judge", "is", "why", "react", "text"}
BARE = re.compile(r"(?<![\w{])-?\d[\d.,]*\s?(?:km2|km/h|km|cm|mm|m|kg|ha|\u00b0C|"
                  r"(?:square )?(?:kilo|centi|milli)?(?:met(?:er|re)s?)|kilograms?|hectares?|"
                  r"degrees(?: celsius)?|tonnes?)(?![\w/])", re.I)
MARK = re.compile(r"\{\s*(-?\d[\d.,]*)\s+([^{}|]+?)\s*\}")
_units = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                     "language", "units.json"), encoding="utf-8"))["units"]
KNOWN_UNITS = {s.lower() for u, d in _units.items() for s in [u] + d["same"]}
BRITISH = {
    "metre": "meter", "metres": "meters", "kilometre": "kilometer", "kilometres": "kilometers",
    "centimetre": "centimeter", "centimetres": "centimeters", "millimetre": "millimeter",
    "millimetres": "millimeters", "litre": "liter", "litres": "liters", "colour": "color",
    "colours": "colors", "coloured": "colored", "centre": "center", "centres": "centers",
    "grey": "gray", "harbour": "harbor", "harbours": "harbors", "neighbour": "neighbor",
    "neighbours": "neighbors", "neighbouring": "neighboring", "favourite": "favorite",
    "honour": "honor", "labour": "labor", "flavour": "flavor", "theatre": "theater",
    "travelled": "traveled", "travelling": "traveling", "traveller": "traveler",
    "travellers": "travelers", "recognised": "recognized", "recognises": "recognizes",
    "organised": "organized", "realised": "realized", "defence": "defense", "licence": "license",
    "programme": "program", "catalogue": "catalog", "towards": "toward", "whilst": "while",
    "amongst": "among", "learnt": "learned", "tonne": "metric ton", "tonnes": "metric tons",
    "storey": "story", "storeys": "stories", "plough": "plow", "ploughed": "plowed",
    "mould": "mold", "cosy": "cozy", "jewellery": "jewelry", "aluminium": "aluminum",
}

def number(text):
    return re.fullmatch(r"(up to )?-?[\d.]+( (thousand|million|billion|trillion))?", text.strip()) is not None


def main(path):
    name = os.path.basename(path)
    text = open(path, encoding="utf-8").read()
    problems, entities, lists, kinds, verbs, recipes, triggers = [], {}, [], set(), set(), set(), []
    voice = []
    folder = os.path.basename(os.path.dirname(os.path.abspath(path)))
    if folder.endswith(".knowledge"):  # denmark.knowledge/denmark_danish_landscape.topic
        setname = folder[:-len(".knowledge")]
        if not os.path.basename(path).startswith(setname + "_"):
            problems.append(f"file name: inside {folder} a topic file starts with the set's name: "
                            f"'{setname}_{os.path.basename(path)}'")
    passages = []
    section, cur, header = None, None, {}
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        bad = lambda why: problems.append(f"line {n}: {why}\n      {line}")  # noqa: E731
        key0 = line.split(":", 1)[0].split()[0] if ":" in line else ""
        if key0 in SPOKEN:  # lines the device says out loud
            spoken_text = line.split(":", 1)[1]
            if re.search(r"\[SUBJECT\]['\u2019]", spoken_text):
                bad("nothing may be attached to [SUBJECT]: the device sometimes says 'It' there")
            unmarked = re.sub(r"\{[^{}]*\}", " ", spoken_text)  # measurements that are marked are fine
            if BARE.search(unmarked):
                voice.append(f"line {n}: a measurement is not marked, so /unit imperial cannot convert it"
                             f" ('{BARE.search(unmarked).group(0).strip()}')")
            for bw in re.findall(r"[a-z]+", unmarked):  # lower-case words only: names keep their spelling
                if bw in BRITISH:
                    voice.append(f"line {n}: British spelling '{bw}', write '{BRITISH[bw]}'")
        if line.startswith("[") and line.endswith("]") and not line.startswith("[SUBJECT]"):
            head = line[1:-1].split()
            section = head[0]
            if section in ("entity", "list", "recipe", "passage") and len(head) != 2:
                bad(f"[{section} ...] needs exactly one id or name")
            elif section == "entity":
                if not re.fullmatch(r"[a-z0-9_]+", head[1]):
                    bad("an id is lower-case letters, digits and underscores")
                cur = entities.setdefault(head[1], {"lines": [], "first": n})
            elif section == "list":
                cur = {"id": head[1], "line": n}
                lists.append(cur)
            elif section == "recipe":
                recipes.add(head[1])
            elif section == "passage":
                cur = {"id": head[1], "line": n, "ask": 0, "text": 0}
                passages.append(cur)
            elif section not in ("kinds", "verbs", "triggers", "words", "scale"):
                bad(f"unknown section [{section}]")
            continue
        if ":" not in line:
            bad("not a 'key: value' line")
            continue
        key, _, val = line.partition(":")
        key, val = " ".join(key.lower().split()), val.strip()
        parts = [x.strip() for x in val.split("|")]
        words = key.split()
        if not val:
            bad("empty value")
        elif section is None:
            header[key] = val
        elif section == "kinds":
            kinds.add(key)
            if " " in key or not re.fullmatch(r"[a-z ]+", parts[0]) or (len(parts) > 1 and parts[1] not in ("on", "at")):
                bad("a kinds line is 'kind: plural' or 'kind: plural | on'")
        elif section == "verbs":
            if len(parts) != 2 or not re.fullmatch(r"[a-z_]+", parts[0]) or not re.fullmatch(r"[a-z ]+", parts[1]):
                bad("a verbs line is 'forms, comma separated: class | wording' in lower-case letters")
            else:
                verbs.add(parts[0])
        elif section == "triggers":
            triggers.append((n, val))
        elif section == "recipe":
            step = parts[0].split()
            if key != "step" or not step or step[0] not in STEPS:
                bad(f"a recipe line is 'step: KIND ... | link'; kinds are {', '.join(sorted(STEPS))}")
            elif len(parts) > 1 and parts[1] not in LINKS:
                bad(f"the link must be one of {', '.join(sorted(LINKS))}")
        elif section == "passage":
            if key not in ("ask", "text", "of"):
                bad("a passage has ask:, text: and of: lines")
            elif key in ("ask", "text"):
                cur[key] += 1
                if key == "text" and len(val) < 80:
                    bad("a passage text is a full paragraph, not one short line")
        elif section == "list":
            cur[key] = val
        elif section == "entity":
            cur["lines"].append((n, key, val))
            for amount, unit in MARK.findall(val):
                if unit.strip().lower() not in KNOWN_UNITS:
                    bad(f"'{unit.strip()}' is not a unit in language/units.json")
            if "[" in val.replace("[SUBJECT]", "") or "{" in MARK.sub("", val):
                bad("only [SUBJECT] and marked measurements such as {5895 m} may use brackets")
            elif words[0] == "worded":
                if len(words) < 2 or not all(x.startswith("[SUBJECT] ") and x[-1] in ".!?" for x in parts):
                    bad("worded KEY: full sentences, each starting with '[SUBJECT] ', separated by ' | '")
            elif words[0] == "more":
                if len(words) < 2 or not all(x and x[0].isupper() or x.startswith("[SUBJECT] ")
                                             for x in parts) or not all(x[-1] in ".!?" for x in parts if x):
                    bad("more KEY: full sentences that follow on from that fact, separated by ' | '")
            elif words[0] == "judge":
                said = key[len("judge"):].strip()
                sides = [[w.strip() for w in side.split(",")] for side in said.split("/")]
                if not said or said != said.lower() or len(sides) > 2 or not all(w for side in sides for w in side):
                    bad("judge WORDS / WORDS: lower-case words separated by commas; true ones, a slash, then the opposites")
                elif not all(x.startswith("[SUBJECT] ") and x[-1] in ".!?" for x in parts):
                    bad("judge: full sentences, each starting with '[SUBJECT] ', separated by ' | '")
                elif len(parts) < 2:
                    bad("judge: write at least two sentences, each with a different thing to picture")
            elif words[0] == "ask":
                if len(words) < 2 or val != val.lower():
                    bad("ask KEY: lower-case phrases separated by ' | '")
            elif words[0] == "react":
                if len(words) != 2:
                    bad("react CLASS: replies separated by ' | '")
            elif words[0] == "say":
                if words[1:] not in ([], ["analogy"], ["analogy", "child"]):
                    bad("use 'say:' or 'say analogy child:'")
                elif len(words) == 1 and not val.startswith("[SUBJECT] "):
                    bad("a say: sentence must start with '[SUBJECT] '")
                elif "|" in val or len(val) > 320:
                    bad("one sentence, no ' | ', at most 300 characters")
                elif val.rstrip()[-1] not in ".!?":
                    bad("a say: sentence ends with a full stop")
            elif key in ("num", "tense", "pronoun", "mood"):
                allowed = {"num": {"sg", "pl"}, "tense": {"past"}, "pronoun": {"he", "she", "it", "they"},
                           "mood": {"serious"}}[key]
                if val not in allowed:
                    bad(f"{key} must be one of: {', '.join(sorted(allowed))}")
            elif key == "kind" and not re.fullmatch(r"[a-z]+", val):
                bad("kind is one lower-case word")
            elif key == "is" and len(parts) > 2:
                bad("is: has at most two parts: the category | what it does")
            elif key == "geo":
                nums = re.findall(r"-?[\d.]+", val)
                if len(nums) != 2 or abs(float(nums[0])) > 90 or abs(float(nums[1])) > 180:
                    bad("geo is 'latitude longitude'")
            elif words[0] == "fact":
                if len(words) < 2 or len(parts) < 2 or parts[0] not in FACT_CLASSES:
                    bad(f"fact NAME: class | value | unit | approx. Classes: {', '.join(sorted(FACT_CLASSES))}")
                elif parts[0] not in ("generic", "material") and not number(parts[1].replace(",", "")):
                    bad("the value must be a plain number (use the class 'generic' for text)")
                elif "," in parts[1] and parts[0] not in ("generic", "material"):
                    bad("write the number without commas: 5895, not 5,895")
            elif words[0] == "date":
                if len(words) != 2 or parts[0].split()[0].lower() not in DATE_STARTS:
                    bad("date CLASS: starts with in, on, between, about, around...")
            elif words[0] == "place":
                if len(words) != 2 or words[1] not in PLACE_CLASSES or parts[0].split()[0].lower() not in PLACE_STARTS:
                    bad("place location|birthplace|habitat: starts with in, on, at, near...")
            elif words[0] == "agent":
                if len(words) != 2:
                    bad("agent CLASS: who did it")
            elif words[0] == "why":
                if len(words) < 2 or len(parts) != 2:
                    bad("why KEYWORDS: what is explained | the reason")
            elif key == "misspelled":
                if val != val.lower() or not parts or any(len(x) < 4 for x in parts):
                    bad("misspelled: wrong spellings of the name, lower-case, separated by ' | '")
            elif key not in ("name", "alias", "known", "present", "compare", "in", "kind", "is", "geo",
                             "num", "tense", "pronoun", "mood") and words[0] not in (
                                 "fact", "date", "place", "agent", "why", "say", "worded", "ask", "react"):
                bad(f"unknown entity line '{key}'")
        elif section in ("words", "scale"):
            pass

    # ---- things that need the whole folder: links, verbs, kinds, and real answers
    import prototype as p
    known_kinds = set(p.KINDS)
    for eid, e in entities.items():
        keys = [k for _, k, _ in e["lines"]]
        if eid not in p.BY_ID or not p.BY_ID[eid].get("name"):
            problems.append(f"line {e['first']}: [entity {eid}] has no name here or in another topic file")
            continue
        subj = p.BY_ID[eid]
        if not subj.get("category") and "is" not in keys:
            problems.append(f"line {e['first']}: [entity {eid}] has no 'is:' line")
        for n, key, val in e["lines"]:
            if key in ("in", "compare"):
                for target in [x.strip() for x in val.split("|")]:
                    if target not in p.BY_ID or not p.BY_ID[target].get("name"):
                        problems.append(f"line {n}: '{target}' is not an entity in any topic file\n      {key}: {val}")
            elif key == "kind" and val not in known_kinds:
                problems.append(f"line {n}: no [kinds] line for '{val}'")
            elif key.split()[0] in ("date", "agent"):
                cls = key.split()[1]
                ready = DATE_CLASSES if key.startswith("date") else AGENT_CLASSES
                if cls not in ready and cls not in p.TOPIC_VERBS:
                    problems.append(f"line {n}: the class '{cls}' needs a [verbs] line\n      {key}: {val}")
    for l in lists:
        if "name" not in l or len(l.get("items", "").split("|")) < 2:
            problems.append(f"line {l['line']}: [list {l['id']}] needs name and at least two items")
        elif l.get("of") and l["of"] not in p.BY_ID:
            problems.append(f"line {l['line']}: [list {l['id']}] of: '{l['of']}' is not an entity")
    for ps in passages:
        if not ps["ask"] or not ps["text"]:
            problems.append(f"line {ps['line']}: [passage {ps['id']}] needs at least one ask: and one text: line")
    for eid, e in entities.items():  # worded and ask lines must point at a line that exists
        have = {"is"} | {k.split(" ", 1)[1] if k.startswith("fact ") else k for _, k, _ in e["lines"]}
        subj = p.BY_ID.get(eid, {})
        have |= set(subj.get("props", {})) | {f"date {c}" for c in subj.get("dates", {})} \
            | {f"agent {c}" for c in subj.get("agents", {})} | {f"place {c}" for c in subj.get("places", {})} \
            | {f"why {w['keywords'][0]}" for w in subj.get("why", [])}
        for n, key, val in e["lines"]:
            if key.split()[0] in ("worded", "ask", "more") and " " in key and key.split(" ", 1)[1] not in have:
                problems.append(f"line {n}: '{key}' points at a fact this entity does not have\n      {key}: {val[:60]}")
    in_set = os.path.basename(os.path.dirname(os.path.abspath(path))).endswith(".knowledge")
    judged = {eid: sum(1 for _, k, _ in e["lines"] if k.split()[0] == "judge") for eid, e in entities.items()}
    chief = header.get("main") if header.get("main") in entities else next(iter(entities), None)
    measured = [eid for eid, e in entities.items() if not judged[eid] and any(
        k.startswith("fact ") and v.split("|")[0].strip() not in ("generic", "material", "population")
        for _, k, v in e["lines"])]
    if in_set:
        if chief and judged[chief] < 6:
            problems.append(f"[entity {chief}] is the file's main entity and needs 8 to 12 judge lines "
                            f"(is it big, old, safe, expensive ...); it has {judged[chief]}")
        for eid, e in entities.items():
            worded = {k.split(" ", 1)[1] for _, k, _ in e["lines"] if k.startswith("worded ")}
            for n, k, v in e["lines"]:
                cls = v.split("|")[0].strip()
                if k.startswith("fact ") and cls not in ("generic", "material") \
                        and k[5:] != cls and k[5:] not in worded:
                    problems.append(f"line {n}: '{k}' measures a part, so it needs a 'worded {k[5:]}:' line "
                                    f"that says what the number is\n      {k}: {v}")
    for eid, e in entities.items():  # a misspelling must not be a real word or another thing's name
        for n, key, val in e["lines"]:
            if key != "misspelled":
                continue
            for wrong in [x.strip() for x in val.split("|") if x.strip()]:
                heard = p.listen_form(wrong)
                other = next((s["id"] for a, s in p.ALIASES if a == heard and s["id"] != eid
                              and heard not in s.get("misspelled", [])), None)
                limit = max((much for size, much in p.SPELL["limits"] if len(heard) >= size), default=0)
                own = {w for a in p.BY_ID.get(eid, {}).get("aliases", []) for w in a.split()
                       if a not in p.BY_ID.get(eid, {}).get("misspelled", [])}
                slip = next((w for w in own if " " not in heard and len(heard) >= p.SPELL["short_words"]
                             and p.slip_cost(heard, w, limit) is not None), None)
                if heard in p.WORDS:
                    problems.append(f"line {n}: misspelled '{wrong}' is a real word; leave it out")
                elif slip:
                    problems.append(f"line {n}: misspelled '{wrong}' is only a typing slip of '{slip}', "
                                    f"which the device reads by itself; leave it out")
                elif other:
                    problems.append(f"line {n}: misspelled '{wrong}' is a name of [entity {other}]")
    for n, val in triggers:
        if val not in recipes:
            problems.append(f"line {n}: trigger points at recipe '{val}', which this file does not define")

    crashes = []
    p.ONLINE["on"] = False
    for eid in entities:
        subj = p.BY_ID.get(eid)
        if not subj or not subj.get("name"):
            continue
        for question in (f"what is {subj['aliases'][0]}", f"tell me about {subj['aliases'][0]}", "more"):
            try:
                reply = p.answer(question, "neutral")
                if "[" in reply or "no wording" in reply:
                    crashes.append(f"[entity {eid}] '{question}' -> {reply[:120]}")
            except Exception as error:  # the prototype must never fall over on a topic file
                crashes.append(f"[entity {eid}] '{question}' -> {type(error).__name__}: {error}")

    says = {eid: sum(1 for _, k, _ in e["lines"] if k.startswith("say")) for eid, e in entities.items()}
    facts = sum(1 for e in entities.values() for _, k, _ in e["lines"] if k.split()[0] in ("fact", "date", "agent", "place", "why"))
    print(f"{name}: {len(text) // 1024} KB, {len(entities)} entities, {sum(says.values())} say lines, "
          f"{facts} facts/dates/reasons, {len(lists)} lists, {len(recipes)} recipes, {len(passages)} passages")
    thin = [eid for eid, count in says.items() if count < 3]
    if thin:
        print(f"  thin entities (fewer than 3 say lines): {', '.join(thin[:15])}" + (" ..." if len(thin) > 15 else ""))
    print(f"  judge lines: {sum(judged.values())} in all" + (f", {judged[chief]} on [entity {chief}]" if chief else ""))
    if measured:
        print(f"  measured but never judged (add 'judge' lines so 'is it big' has an answer): "
              f"{', '.join(measured[:15])}" + (" ..." if len(measured) > 15 else ""))
    if voice:
        print(f"  voice notes ({len(voice)}), not errors:")
        for item in voice[:12]:
            print("    " + item)
        if len(voice) > 12:
            print(f"    ... and {len(voice) - 12} more")
    for item in problems:
        print("  problem, " + item)
    for item in crashes:
        print("  answer failed, " + item)
    print("No problems found." if not problems and not crashes
          else f"{len(problems)} format problem(s), {len(crashes)} failed answer(s).")
    return not problems and not crashes


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python tools/check_topic.py knowledge/NAME.topic")
    sys.exit(0 if main(sys.argv[1]) else 1)
