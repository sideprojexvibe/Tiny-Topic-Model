#!/usr/bin/env python3
"""Desktop prototype of the answer pipeline, version 8. No model. Looks facts up online when one is missing (/online off to stop).

The folder has two parts that stay apart:
    language/    how to read a prompt and word an answer (no topic knowledge)
    knowledge/   one .topic file per subject area (no language rules)

  python3 prototype.py                    chat mode
  python3 prototype.py "tell me about the moon"
  python3 prototype.py --test             run the built-in question list

Chat commands:  /tone auto|neutral|friendly|brief|formal   /unit metric|imperial   /online on|off   /model on|off   /debug   /quit

The stages match the planned device:
  0. tokens()      language part: abbreviations, slips, same-meaning words (grammar.json)
  1. clean()       language part: drop fillers, expand short forms    (rules.json)
  2. understand()  language part: turn the cleaned text into a request (rules.json)
  3. lookup()      knowledge part: find facts, check claims, derive    (knowledge/*.topic)
     build_plan()  knowledge part: collect several steps for one topic (plans.json)
  4. choose()      language part: pick a template, re-tense if needed  (templates.jsonl)
  5. finish()      language part: fill slots and tidy the sentence
"""
import datetime
import difflib
import json
import math
import os
import random
import re
import unicodedata
import subprocess
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    with open(os.path.join(HERE, "language", name), encoding="utf-8") as f:
        return f.read()


def as_number(text):
    try:
        return int(text)
    except ValueError:
        try:
            return float(text)
        except ValueError:
            return text


def recipe_step(parts):
    """One 'step:' line of a [recipe] section, e.g. 'say ropes, days | addition | max=2'.
    The first part is what to say, the second how it links to the sentence before."""
    words = parts[0].split(None, 1)
    kind, rest = words[0], (words[1] if len(words) > 1 else "")
    step = {"step": kind, "link": parts[1] if len(parts) > 1 and parts[1] else "addition"}
    picks = [w.strip() for w in rest.replace(",", " ").split()]
    if kind == "say":
        step.update(step="unit", kind="extra", words=picks)
    elif kind == "analogy":
        step.update(step="unit", kind="analogy")
    elif kind == "prop":
        step["classes"] = picks
    elif kind == "why" and picks:
        step["words"] = picks
    for option in parts[2:]:
        if option == "ratio":
            step["ratio"] = True
        elif option.startswith("max="):
            step["max"] = int(option[4:])
    return step


FOLD = {"æ": "ae", "ø": "o", "å": "aa", "Æ": "Ae", "Ø": "O", "Å": "Aa", "ß": "ss", "ð": "d", "þ": "th"}


def fold(text):
    """Letters outside a to z written the way people type them without the key:
    ø -> o, æ -> ae, å -> aa, é -> e. Used on what the user types and on the
    names and phrases a topic listens for, never on the sentences it says."""
    text = "".join(FOLD.get(c, c) for c in text)
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def listen_form(phrase):
    """A name or phrase from a topic file, in the form typed words are compared in:
    lower case, folded letters, no possessive 's, no hyphens or other marks."""
    phrase = fold(phrase.lower()).replace("\u2019", "'")
    phrase = re.sub(r"'s\b", "", phrase)
    return " ".join(re.sub(r"[^a-z0-9' ]", " ", phrase).replace("'", "").split())


def topic_files(folder):
    """Every .topic file in the knowledge folder: the ones directly in the folder, then the
    ones inside each set folder whose name ends in .knowledge (denmark.knowledge)."""
    found = [os.path.join(folder, n) for n in sorted(os.listdir(folder)) if n.endswith(".topic")]
    for name in sorted(os.listdir(folder)):
        inner = os.path.join(folder, name)
        if name.endswith(".knowledge") and os.path.isdir(inner):
            found += [os.path.join(inner, n) for n in sorted(os.listdir(inner)) if n.endswith(".topic")]
    return found + [f for f in SESSION_FILES if os.path.exists(f)]


# Things looked up in this conversation. Each is its own file in lookups/, next
# to the knowledge folder. They are used until the program ends, and become
# knowledge only when the user asks for them to be memorized.
SESSION_FILES = []


def parse_topics(folder):
    """Read every .topic file. The format is line-based so a very small program can
    read it without a parser library: [section] headers and 'key: value' lines,
    with ' | ' between the parts of a value. An entity named in several topics
    is merged into one, which is how topics add to each other."""
    entities, lists, kinds = {}, [], {}
    geo = {"words": {}, "scale": {}, "verbs": [], "prep": {}, "recipes": {}, "triggers": [],
           "main": {}, "passages": []}
    for path in topic_files(folder):
        filename = os.path.basename(path)
        section, cur = None, None
        with open(path, encoding="utf-8") as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("["):
                    head = line.strip("[]").split()
                    section = head[0]
                    if section == "entity":
                        cur = entities.setdefault(head[1], {"id": head[1], "topics": []})
                        cur["topics"].append(filename[:-6])
                    elif section == "list":
                        cur = {"id": head[1]}
                        lists.append(cur)
                    elif section == "recipe":  # this topic's own order of sentences
                        cur = geo["recipes"].setdefault((filename[:-6], head[1]), [])
                    elif section == "passage":  # a paragraph written ahead of time, found by its questions
                        cur = {"id": head[1], "topic": filename[:-6], "ask": [], "texts": []}
                        geo["passages"].append(cur)
                    continue
                key, _, val = line.partition(":")
                key, val = key.strip(), val.strip()
                parts = [x.strip() for x in val.split("|")]
                words = key.split()
                if section is None:  # file header: topic, version, about, uses, main
                    if key == "main":
                        geo["main"][filename[:-6]] = val
                    continue
                if section == "triggers":  # phrases that call one of this topic's recipes
                    geo["triggers"].append(([listen_form(w) for w in key.split(",")], filename[:-6], val))
                    continue
                if section == "recipe":
                    if key == "step":
                        cur.append(recipe_step(parts))
                    continue
                if section == "passage":
                    if key == "ask":
                        cur["ask"] += [listen_form(x) for x in parts if listen_form(x)]
                    elif key == "text":
                        cur["texts"].append(val)
                    elif key == "of":
                        cur["of"] = val
                    continue
                if section == "kinds":
                    kinds[key] = parts[0]
                    if len(parts) > 1:  # 'on' for things you are on, not in: a mountain
                        geo["prep"][key] = parts[1]
                elif section == "verbs":
                    geo["verbs"].append(([w.strip() for w in key.split(",")], parts[0], parts[1]))
                elif section == "words":
                    geo["words"][key] = parts
                elif section == "scale":
                    geo["scale"][key] = tuple(float(x) for x in val.split())
                elif section == "list":
                    if key == "name":
                        cur["topic"] = val
                    elif key == "alias":
                        cur["aliases"] = [listen_form(x) for x in parts if listen_form(x)]
                    elif key == "items":
                        cur["items"] = parts
                    elif key == "of":
                        cur["of"] = val
                    elif key == "some":  # the items are examples, not the whole set
                        cur["some"] = val.lower() in ("yes", "true")
                elif cur is None:
                    continue
                elif key == "name":
                    cur["name"] = val
                elif key == "alias":
                    cur.setdefault("aliases", []).extend(
                        a for a in dict.fromkeys(listen_form(x) for x in parts) if a)
                elif key == "misspelled":  # how people get the name wrong; heard, never shown
                    cur.setdefault("misspelled", []).extend(
                        a for a in dict.fromkeys(listen_form(x) for x in parts) if a)
                elif key in ("kind", "num", "tense", "pronoun", "mood"):
                    cur[key] = val
                elif key == "compare":
                    cur["compare_id"] = val
                elif key == "present":
                    cur["present"] = parts
                elif key == "geo":
                    cur["geo"] = tuple(float(x) for x in val.split())
                elif key == "in":
                    cur.setdefault("in", []).extend(parts)
                elif key == "is":
                    cur["category"] = parts[0]
                    if len(parts) > 1:
                        cur["detail"] = parts[1]
                elif key == "known":
                    cur["known_for"] = val
                elif words[0] == "fact":
                    cls, value, unit, approx = (parts + ["", "", ""])[:4]
                    fact = {"class": cls,
                            "value": value if cls in ("generic", "material") else as_number(value)}
                    if unit:
                        fact["unit"] = unit
                    if approx:
                        fact["approx"] = approx == "approx"
                    for extra in parts[4:]:
                        if extra.startswith("to="):
                            fact["to"] = extra[3:]
                    cur.setdefault("props", {})[" ".join(words[1:])] = fact
                elif words[0] in ("date", "place", "agent"):
                    cur.setdefault(words[0] + "s", {})[words[1]] = val
                elif words[0] == "why":
                    cur.setdefault("why", []).append({
                        "keywords": [w.strip() for w in " ".join(words[1:]).split(",")],
                        "detail": parts[0], "reason": parts[1]})
                elif words[0] == "worded":  # this exact fact, already put into sentences
                    cur.setdefault("worded", {})[" ".join(words[1:])] = [x for x in parts if x]
                elif words[0] == "ask":  # other ways a user may ask for this exact fact
                    cur.setdefault("ask", []).append(
                        (" ".join(words[1:]), [listen_form(x) for x in parts if listen_form(x)]))
                elif words[0] == "judge" and len(words) >= 2:
                    # ready answers to 'is it big', 'is it expensive': the words before
                    # the slash are true of this thing, the words after it are not
                    yes, _, no = " ".join(words[1:]).partition("/")
                    cur.setdefault("judge", []).append({
                        "yes": [listen_form(w) for w in yes.split(",") if listen_form(w)],
                        "no": [listen_form(w) for w in no.split(",") if listen_form(w)],
                        "texts": [x for x in parts if x]})
                elif words[0] == "more" and len(words) >= 2:  # sentences that follow on from one fact
                    cur.setdefault("more", {}).setdefault(" ".join(words[1:]), []).extend(x for x in parts if x)
                elif words[0] == "react" and len(words) == 2:  # this thing's own replies to 'wow', 'really?'
                    cur.setdefault("react", {})[words[1]] = [x for x in parts if x]
                elif words[0] == "say":
                    unit = {"kind": words[1] if len(words) > 1 else "extra", "text": val}
                    if len(words) > 2:
                        unit["audience"] = words[2]
                    cur.setdefault("units", []).append(unit)
    subjects = [e for e in entities.values() if "name" in e]
    for e in subjects:
        e.setdefault("num", "sg")
        e.setdefault("aliases", [listen_form(e["name"])])
        e["aliases"] += [m for m in e.get("misspelled", []) if m not in e["aliases"]]  # after the real names
        if e.get("compare_id") in entities:
            e["compare_to"] = entities[e["compare_id"]].get("name")
    return {"subjects": subjects, "topics": lists}, kinds, geo, entities


# The project was called AI runner before; tools written then still set the old names.
for _old, _new in (("AI_RUNNER_KNOWLEDGE", "TOPIC_MODEL_KNOWLEDGE"), ("AI_RUNNER_OFFLINE", "TOPIC_MODEL_OFFLINE")):
    if os.environ.get(_old) and not os.environ.get(_new):
        os.environ[_new] = os.environ[_old]

# The knowledge folder. The built-in tests use their own fixed set of topics,
# so they keep working whatever you put in knowledge/.
KNOWLEDGE = os.environ.get("TOPIC_MODEL_KNOWLEDGE") or os.path.join(
    HERE, "tests", "knowledge") if os.environ.get("TOPIC_MODEL_KNOWLEDGE") or "--test" in sys.argv \
    else os.path.join(HERE, "knowledge")
FACTS, KINDS, GEO, BY_ID = parse_topics(KNOWLEDGE)
MODS = json.loads(load("modifiers.json"))
RULES = {}
for rules_file in ("fillers.json", "questions.json", "tense.json"):
    RULES.update(json.loads(load(rules_file)))
TOPIC_VERBS = {}  # class -> wording, brought by [verbs] sections of topic files


HEARD = set()  # every word a topic listens for: in ask lines, passages, lists and triggers
NEEDS_LIKE = set()  # cleaned phrases that lost the word 'like' ('what is denmark like')
SMALL = {"a", "an", "the", "any", "some", "real", "really", "actually", "exactly", "true", "truly", "ever"}
SLIMMED = {}


def slim(phrase):
    """Without the small words that change nothing: 'does denmark have any lakes'."""
    if phrase not in SLIMMED:
        SLIMMED[phrase] = " ".join(w for w in phrase.split() if w not in SMALL)
    return SLIMMED[phrase]


def said_in(ph, text, liked=True):
    """Is this phrase of a topic in the cleaned question? Small words are ignored
    on both sides."""
    if ph in NEEDS_LIKE and not liked:
        return False
    if re.search(rf"\b{re.escape(ph)}\b", text):
        return True
    less = slim(ph)  # only when something telling is left: not 'which is the real' -> 'which is'
    return bool(any(w not in STOP and w not in GRAMMAR["question_words"] for w in less.split())
                and re.search(rf"\b{re.escape(less)}\b", slim(text)))


def short_asks():
    """A passage's phrase that ends by naming its own subject is also heard
    without it: 'can i pay in euros in denmark' also answers 'can i pay in euros'."""
    HEARD.clear()
    HEARD.update(w for ps in GEO["passages"] for ph in ps["ask"] for w in ph.split())
    HEARD.update(w for x in FACTS["subjects"] for _, phs in x.get("ask", []) for ph in phs for w in ph.split())
    HEARD.update(w for t in FACTS["topics"] for a in t["aliases"] for w in a.split())
    HEARD.update(w for phs, _, _ in GEO["triggers"] for ph in phs for w in ph.split())
    # a phrase is also heard the way a typed question looks after cleaning:
    # 'why is denmark so mild' is written naturally and heard as 'why is denmark mild'
    NEEDS_LIKE.clear()
    lists = [ps["ask"] for ps in GEO["passages"]]
    lists += [phs for x in FACTS["subjects"] for _, phs in x.get("ask", [])]
    for phs in lists:
        for ph in list(phs):
            toks, starts = tokens(ph)
            plain = " ".join(t.lower() for t in clean(toks, starts))
            if " " in plain and plain != ph and plain not in phs:
                phs.append(plain)
                if "like" in ph.split() and "like" not in plain.split():
                    NEEDS_LIKE.add(plain)  # only when the question says 'like' too
    for ps in GEO["passages"]:
        owners = [BY_ID.get(ps.get("of")), BY_ID.get(GEO["main"].get(ps["topic"]))]
        owners += [BY_ID.get(i) for o in owners if o for i in o.get("in", ())]  # the weather 'in denmark'
        names = sorted({a for o in owners if o for a in o["aliases"]}, key=len, reverse=True)
        for ph in list(ps["ask"]):
            for a in names:
                m = re.fullmatch(rf"(.+?)(?: (?:in|of|to|for|about|from))? {re.escape(a)}", ph)
                short = m.group(1) if m else ""
                telling = [w for w in short.split()
                           if w not in STOP and w not in GRAMMAR["question_words"] and w not in SMALL]
                plain = [w for w in telling if w not in RULES["gradable"]]  # 'how old is' fits anything
                size = len(slim(short).split())
                if (len(telling) >= 2 or plain and size >= 3 or telling and size >= 4) \
                        and short not in ps["ask"]:
                    ps.setdefault("short", set()).add(short)
                    ps["ask"].append(short)
                    break


def apply_topic_verbs():
    """A topic may bring its own verbs, e.g. 'climbed' for a mountain. They are
    added to the question rules so 'who first climbed X' and 'when was X first
    climbed' work without touching the language files."""
    TOPIC_VERBS.clear()
    for forms, cls, phrase in GEO["verbs"]:
        if cls in RULES["date_phrases"] and cls not in TOPIC_VERBS:
            continue  # the language files already know this one
        if phrase.startswith("was "):  # agrees with the subject later: was / were
            phrase = "{was|were} " + phrase[4:]
        TOPIC_VERBS[cls] = phrase
        RULES["date_phrases"][cls] = phrase
        for form in forms:
            RULES["date_verbs"].setdefault(form, cls)
        if phrase.startswith("{was|were} "):  # something done by someone
            RULES["agent_participles"][cls] = phrase[len("{was|were} "):]
            for form in forms:
                RULES["agent_verbs"].setdefault(form, cls)


apply_topic_verbs()
PLANS = json.loads(load("plans.json"))
GRAMMAR = json.loads(load("grammar.json"))
TONE = json.loads(load("tone.json"))
REACT = json.loads(load("reactions.json"))
PERSONA_MENU = json.loads(load("persona.json"))
PERSONA = {"name": "the prototype", "gender": "none", "age": "none", "jokes": True, "openers": True,
           "warm": "friendly"}  # 'warm' is the tone used for small talk


def apply_persona():
    """Read language/i.am and let it shape tone, chattiness and self-description.
    It changes how things are said, never the facts."""
    chosen = {}
    for line in load("i.am").splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            key, _, value = line.partition(":")
            chosen[key.strip().lower()] = value.strip()
    PERSONA["name"] = chosen.get("name") or PERSONA["name"]
    PERSONA["units"] = "imperial" if chosen.get("units", "").lower() == "imperial" else "metric"
    for key in ("gender", "age"):
        if chosen.get(key, "none").lower() in PERSONA_MENU[key]:
            PERSONA[key] = chosen[key].lower()
    for trait in [t.strip().lower() for t in chosen.get("personality", "").split("|")]:
        rule = PERSONA_MENU["personality"].get(trait)
        if not rule:
            continue
        PERSONA["warm"] = rule.get("tone", {}).get(PERSONA["warm"], PERSONA["warm"])
        for reg in TONE["registers"].values():
            reg["tone"] = rule.get("tone", {}).get(reg["tone"], reg["tone"])
            reg["extra"] = min(1.0, reg["extra"] * rule.get("extra", 1))
            if rule.get("openers") is False:
                reg["opener"] = "none"
        TONE["offer_rate"] = min(1.0, TONE["offer_rate"] * rule.get("offers", 1))
        PERSONA["jokes"] = PERSONA["jokes"] and rule.get("jokes", True)
        PERSONA["openers"] = PERSONA["openers"] and rule.get("openers", True)
    PLANS["lengths"].update(PERSONA_MENU["verbosity"].get(chosen.get("verbosity", "medium").lower(), {}))


apply_persona()


MODEL = json.loads(load("model.json"))
CUES = json.loads(load("model_cues.json"))
VOCAB_FILE = os.path.join(HERE, "model", "vocab.txt")  # written by tools/check_pairs.py
MODEL_WORDS = set(open(VOCAB_FILE, encoding="utf-8").read().split()) if os.path.exists(VOCAB_FILE) else set()  # the tiny wording model: off until one is trained
with open(os.path.join(HERE, "knowledge", "lookup.json"), encoding="utf-8") as _f:
    LOOKUP = json.load(_f)
# lookups are on unless the program is started with --offline or TOPIC_MODEL_OFFLINE=1
ONLINE = {"on": "--offline" not in sys.argv and not os.environ.get("TOPIC_MODEL_OFFLINE")}

TEMPLATES = {}  # frozenset of tags -> list of sentences
for line in load("templates.jsonl").splitlines():
    if line.strip():
        e = json.loads(line)
        TEMPLATES.setdefault(frozenset(e["in"].partition("|")[0].split()), []).append(e["out"])

BY_NAME = {s["name"]: s for s in FACTS["subjects"]}
ALIASES = sorted(((a, s) for s in FACTS["subjects"] for a in s["aliases"]),
                 key=lambda p: -len(p[0]))
TOPIC_ALIASES = sorted(((a, t) for t in FACTS["topics"] for a in t["aliases"]),
                       key=lambda p: -len(p[0]))


def phrase_list(items):
    return sorted((p.split() for p in items), key=len, reverse=True)


FILLERS = phrase_list(RULES["fillers"] + PLANS["hint_phrases"])
TRAILERS = phrase_list(RULES["trailers"])
START = phrase_list(RULES["greetings"] + RULES["fillers"] + PLANS["hint_phrases"]
                    + RULES["lead_ins"])
SINGLE_FILLERS = {p[0] for p in FILLERS if len(p) == 1}
ALIAS_TOKENS = [a.split() for a, _ in ALIASES]
# fact name -> (word when larger, word when smaller), e.g. height -> taller / shorter
PROP_WORDS = {r[0]: (r[1], r[2]) for r in RULES["compare_words"].values()}
PROP_WORDS.update({name: (w[0], w[1]) for name, w in RULES["prop_words"].items()})
STATE = {"last": None, "plan": None, "expect": None, "last_ask": None, "compared": [],
         "measure": None, "focus": None,
         "last_answer": None, "keep_last": False, "user": None, "offer": None,
         "greeted": False, "told": {}, "offered": None, "last_class": None, "said": [],
         "wording": [], "log_misses": False}
GUESS = {"subject": None}  # set when a name was matched loosely, so the answer can say so

# ------------------------------------------------------------ grammar (grammar.json)
SHORT_FORMS = dict(RULES["contractions"], **GRAMMAR["abbreviations"])
SHORT_FORMS.update({k: v for k, v in GRAMMAR["misspellings"].items() if " " not in k})
# same-meaning phrases -> the wording the rules know; longest first
PHRASE_SWAPS = sorted(
    [(v.split(), canon.split()) for canon, variants in GRAMMAR["synonyms"].items() for v in variants]
    + [(k.split(), v.split()) for k, v in GRAMMAR["misspellings"].items() if " " in k],
    key=lambda p: -len(p[0]))
STOP = set(GRAMMAR["question_words"] + GRAMMAR["auxiliaries"] + GRAMMAR["articles"]
           + GRAMMAR["prepositions"] + GRAMMAR["pronouns"] + GRAMMAR["conjunctions"])
NEGATIONS = set(GRAMMAR["negations"])
BASE_VERBS, KEEP_S = set(GRAMMAR["base_verbs"]), set(GRAMMAR["keep_s"])


def lem(word):
    """Base form of a word, so 'orbits', 'orbited' and 'orbiting' count as one."""
    w = word.lower()
    if w in GRAMMAR["irregular"]:
        return GRAMMAR["irregular"][w]
    if w in KEEP_S:
        return w
    for end, repl, shortest in GRAMMAR["endings"]:
        if w.endswith(end) and len(w) >= shortest:
            if end == "s" and (w.endswith("ss") or w.endswith("us")):
                continue
            stem = w[:-len(end)] + repl
            if end in ("ing", "ed"):
                if stem + "e" in BASE_VERBS:
                    return stem + "e"
                if len(stem) > 2 and stem[-1] == stem[-2] and stem[-1] not in "ls":
                    stem = stem[:-1]  # stopped -> stop
            return stem
    return w


def lemset(text):
    return {lem(w) for w in re.findall(r"[a-z0-9]+", text.lower())}


def verb_class(words, table):
    """Find a rule verb in any of its forms: invent, invents, invented, inventing."""
    by_lemma = {lem(k): v for k, v in RULES[table].items()}
    return next((by_lemma[lem(w)] for w in words if lem(w) in by_lemma), None)


def outline(word):
    """Consonant outline used for loose name matching: kilimanjaro -> klmnjr."""
    w = re.sub(r"[^a-z]", "", word.lower())
    return re.sub(r"(.)\1+", r"\1", w[:1] + re.sub(r"[aeiouy]", "", w[1:]))


def swap_phrases(toks, starts):
    """Replace same-meaning phrases with the wording the rules know.
    Known subject names are left untouched."""
    low, guard, i = [t.lower() for t in toks], set(), 0
    while i < len(low):
        n = next((len(a) for a in ALIAS_TOKENS if low[i:i + len(a)] == a), 0)
        guard.update(range(i, i + n))
        i += n or 1
    out, new_starts, i = [], set(), 0
    while i < len(toks):
        if i in starts:
            new_starts.add(len(out))
        hit = None
        if i not in guard:
            hit = next(((v, c) for v, c in PHRASE_SWAPS if low[i:i + len(v)] == v
                        and not guard & set(range(i, i + len(v)))), None)
        if hit:
            out.extend(hit[1])
            i += len(hit[0])
        else:
            out.append(toks[i])
            i += 1
    return out, new_starts


def build_vocab():
    """Words the rules react to. Used to repair spelling slips such as 'hieght'."""
    v = set()
    for s in FACTS["subjects"]:
        v.update(s.get("props", {}))
    for r in RULES["how_rules"]:
        v.update(re.findall(r"[a-z]{5,}", r["match"].replace("\\b", " ")))
    for table in ("agent_verbs", "date_verbs", "compare_words", "gradable"):
        v.update(RULES[table])
    v.update(w for canon in GRAMMAR["synonyms"] for w in canon.split())
    v.update(GRAMMAR["question_words"] + GRAMMAR["prepositions"] + GRAMMAR["conjunctions"])
    v.update(["compare", "describe", "explain", "difference", "tell", "more"])
    return sorted(w for w in v if len(w) >= 5)


VOCAB = build_vocab()
ALIAS_WORDS = {w for a, _ in ALIASES for w in a.split()}


KIND_WORDS = {**{k: k for k in KINDS}, **{v: k for k, v in KINDS.items()}}
KNOWN = (ALIAS_WORDS | STOP | set(VOCAB) | set(RULES["gradable"]) | set(RULES["compare_words"])
         | set(KIND_WORDS) | {w for k in RULES["superlatives"] for w in k.split()}
         | {w for group in GEO["words"].values() for phrase in group for w in phrase.split()})


# ------------------------------------------------------------ spelling (spelling.json)
SPELL = json.loads(load("spelling.json"))
_words = os.path.join(HERE, "language", "words.txt")  # optional: one real English word per line
WORDS = {w.strip().lower() for w in open(_words, encoding="utf-8")} if os.path.exists(_words) else set()
SPELLING = {"for": None, "listen": set(), "seen": set(), "by_length": {}, "memo": {}, "units": {}}
SLIPS = {}  # repaired name word -> what was typed, when a consonant changed
NEAR_KEYS = {c: row[max(0, n - 1):n] + row[n + 1:n + 2] for row in SPELL["keyboard"] for n, c in enumerate(row)}
SAME_SOUND = {frozenset(pair) for pair in SPELL["sounds"]}


def listening():
    """Every word the device reacts to: its own rule words, the unit names, and
    all that the loaded topics listen for. A typed word is repaired towards
    these and nothing else. Built once per knowledge folder."""
    if SPELLING["for"] is FACTS and SPELLING["listen"]:
        return SPELLING["listen"]
    words = set(KNOWN) | set(HEARD) | set(REACTION_WORDS) | set(TOPIC_VERBS)
    phrases = list(RULES["greetings"]) + list(RULES["fillers"]) + list(RULES["lead_ins"]) \
        + list(RULES["trailers"]) + list(PLANS["hint_phrases"]) + list(RULES["degree_words"]) \
        + list(RULES["agent_verbs"]) + list(RULES["date_verbs"]) + list(GRAMMAR["auxiliaries"])
    phrases += [n for key, spec in UNITS.items()
                for n in [key, spec["show"], spec["to"], spec["one"], *spec.get("same", []), *spec.get("heard", [])]]
    phrases += [canon for canon in GRAMMAR["synonyms"]] + [v for vs in GRAMMAR["synonyms"].values() for v in vs]
    for x in FACTS["subjects"]:
        phrases += list(x.get("props", {})) + [w for e in x.get("judge", []) for w in e["yes"] + e["no"]]
        phrases += [k for why in x.get("why", []) for k in why["keywords"]]
    phrases += [a for t in FACTS["topics"] for a in t["aliases"]]
    for ph in phrases:
        words.update(re.findall(r"[a-z]+", str(ph).lower()))
    seen = set()  # correctly spelled words the topics and templates use in their own sentences
    for path in topic_files(KNOWLEDGE):
        with open(path, encoding="utf-8") as f:
            for line in f:
                key, _, val = line.partition(":")
                if key.split(" ")[0] in ("say", "worded", "more", "judge", "react", "text", "is", "why", "items"):
                    seen.update(re.findall(r"[a-z]+", fold(val).lower()))
    by_length = {}
    for w in words:
        if len(w) >= 4 and w.isalpha():
            by_length.setdefault(len(w), []).append(w)
    units = {}  # a word used in a unit's names -> that unit, so two spellings of one unit are not rivals
    for key, spec in UNITS.items():
        for n in [spec["show"], *spec.get("same", [])]:
            for part in re.findall(r"[a-z]+", n.lower()):
                units.setdefault(part, key if len(part) > 6 else None)
    SPELLING.update({"for": FACTS, "listen": words, "seen": seen, "by_length": by_length, "memo": {},
                     "units": {k: v for k, v in units.items() if v}})
    return words


def slip_cost(typed, word, limit):
    """What it costs to get from what was typed to a word: letters dropped,
    added, changed or swapped, with the usual slips made cheaper (a doubled
    letter, a wrong vowel, the next key over, a letter that sounds the same).
    Stops early and returns None once the limit is passed."""
    costs, vowels = SPELL["costs"], SPELL["vowels"]
    n, m = len(typed), len(word)
    if abs(n - m) > limit + 0.5:
        return None
    before, row = None, [0.0]
    for j in range(1, m + 1):  # letters the typed word lacks
        row.append(row[-1] + (costs["double"] if j > 1 and word[j - 1] == word[j - 2] else costs["dropped"]))
    for i in range(1, n + 1):
        a = typed[i - 1]
        extra = costs["double"] if i > 1 and a == typed[i - 2] else costs["plain"]  # a letter too many
        cur = [row[0] + extra]
        for j in range(1, m + 1):
            b = word[j - 1]
            if a == b:
                change = 0.0
            elif a in vowels and b in vowels:
                change = costs["vowel"]
            elif frozenset((a, b)) in SAME_SOUND:
                change = costs["sound"]
            elif b in NEAR_KEYS.get(a, ""):
                change = costs["near_key"]
            else:
                change = costs["plain"]
            best = min(row[j - 1] + change,
                       row[j] + extra,
                       cur[j - 1] + (costs["double"] if j > 1 and b == word[j - 2] else costs["dropped"]))
            if before is not None and i > 1 and j > 1 and a == word[j - 2] and typed[i - 2] == b and a != b:
                best = min(best, before[j - 2] + costs["swap"])
            cur.append(best)
        if min(cur) > limit and min(row) > limit:  # a swap is settled one letter later
            return None
        before, row = row, cur
    total = row[m]
    if typed[0] != word[0] and not (n == m and n > 1 and typed[0] == word[1] and typed[1] == word[0]):
        total += costs["first_letter"]
    return total if total <= limit else None


def correct(word):
    """Read a typing slip: 'kilomateres' -> 'kilometers', 'captial' -> 'capital'.
    A word is repaired only towards a word the device listens for, only when it
    is close enough for its length, and only when no other word is as close.
    Anything the device knows, any real word, and any short word is left alone."""
    w = word.lower()
    if not all(name in globals() for name in ("KNOWN", "UNITS", "REACTION_WORDS")):
        return word  # the program is still loading
    listen = listening()
    if w in SPELLING["memo"]:
        return SPELLING["memo"][w] or word
    limits = SPELL["limits_with_word_list"] if WORDS and SPELL.get("word_list_complete") else SPELL["limits"]
    limit = max((much for size, much in limits if len(w) >= size), default=0)
    fixed = None
    if w.isalpha() and limit and not (
            w in listen or lem(w) in listen or w in SHORT_FORMS or w in SPELLING["seen"]
            or w in WORDS or lem(w) in WORDS):
        found = []
        reach = int(limit + 0.5)
        short = len(w) < SPELL["short_words"]  # only the order of the letters, or a doubled one
        squeezed = re.sub(r"(.)\1+", r"\1", w)
        for size in range(len(w) - reach, len(w) + reach + 1):
            for cand in SPELLING["by_length"].get(size, ()):
                if short and sorted(cand) != sorted(w) and re.sub(r"(.)\1+", r"\1", cand) != squeezed:
                    continue
                cost = slip_cost(w, cand, limit)
                if cost is not None:
                    found.append((cost, cand))
        found.sort()
        if found:
            cost, best = found[0]
            unit = SPELLING["units"].get(best)
            rival = next((c for c, other in found[1:] if lem(other) != lem(best)
                          and not other.startswith(best) and not best.startswith(other)
                          and not (unit and SPELLING["units"].get(other) == unit)), None)  # kilometers / kilometres
            if rival is None or rival - cost >= SPELL["margin"]:
                fixed = best
                if best in ALIAS_WORDS and outline(best) != outline(w):
                    SLIPS[best] = w  # a consonant changed inside a name: the answer will say so
    SPELLING["memo"][w] = fixed
    return fixed or word


def spelled(word):
    """A slip in a word the device listens for: 'heighest' -> 'highest'."""
    return correct(word)


def split_joined(word):
    """Two known words typed as one: 'chinawall' -> china wall, 'howbig' -> how big."""
    limits, w = GRAMMAR["joined_words"], word.lower()
    if len(w) < limits["min_length"] or not w.isalpha() or w in KNOWN or w in SHORT_FORMS or w in HEARD \
            or w in WORDS or lem(w) in WORDS or w in SPELLING["seen"]:
        return [word]  # known, or a real word: 'norway' is not 'nor way'
    best = None
    for i in range(2, len(w) - 1):
        a, b = w[:i], w[i:]
        if a in KNOWN and b in KNOWN and all(len(x) >= limits["min_part"] for x in (a, b)):  # 'anthem' is not 'an them'
            if not best or min(len(a), len(b)) > min(len(best[0]), len(best[1])):
                best = (a, b)
    return list(best) if best else [word]


def reindex():
    """Read the knowledge folder again, after something new was learned."""
    global FACTS, KINDS, GEO, BY_ID, BY_NAME, ALIASES, TOPIC_ALIASES, ALIAS_TOKENS
    global ALIAS_WORDS, VOCAB, KIND_WORDS, KNOWN
    old = {k: (STATE[k] or {}).get("id") for k in ("last", "offer")}
    FACTS, KINDS, GEO, BY_ID = parse_topics(KNOWLEDGE)
    apply_topic_verbs()
    short_asks()
    BY_NAME = {x["name"]: x for x in FACTS["subjects"]}
    ALIASES = sorted(((a, x) for x in FACTS["subjects"] for a in x["aliases"]),
                     key=lambda pair: -len(pair[0]))
    TOPIC_ALIASES = sorted(((a, t) for t in FACTS["topics"] for a in t["aliases"]),
                           key=lambda pair: -len(pair[0]))
    ALIAS_TOKENS = [a.split() for a, _ in ALIASES]
    ALIAS_WORDS = {w for a, _ in ALIASES for w in a.split()}
    VOCAB = build_vocab()
    KIND_WORDS = {**{k: k for k in KINDS}, **{v: k for k, v in KINDS.items()}}
    KNOWN = (ALIAS_WORDS | STOP | set(VOCAB) | set(RULES["gradable"]) | set(RULES["compare_words"])
             | set(KIND_WORDS) | {w for k in RULES["superlatives"] for w in k.split()}
             | {w for group in GEO["words"].values() for phrase in group for w in phrase.split()})
    for k, ident in old.items():
        STATE[k] = BY_ID.get(ident) if ident else None
    STATE.update(plan=None, expect=None, compared=[])


def fix_spelling(tok):
    """Repair a word that slipped through as typed (see correct())."""
    return correct(tok)


# -------------------------------------------------------------------- 1. clean
def tokens(raw):
    """Split into words, expand short forms, drop possessive 's. Keeps capitals.
    Returns (words, starts); starts holds the positions that begin a sentence."""
    out, starts, prev_end = [], set(), 0
    raw = fold(raw.replace("\u2019", "'"))  # 'øre' is read as 'ore', 'Ærø' as 'Aero'
    raw = re.sub(r"\b([A-Za-z])\.([A-Za-z])\b\.?", r"\1\2", raw)  # e.g. -> eg
    for m in re.finditer(r"[A-Za-z0-9][A-Za-z0-9']*", raw):
        if not out or re.search(r"[.!?\n]", raw[prev_end:m.start()]):
            starts.add(len(out))
        prev_end = m.end()
        w = m.group().strip("'")
        if re.search(r"(.)\1\1", w):  # stretched for effect: 'wowww', 'coooool', 'sooo'
            two, one = re.sub(r"(.)\1{2,}", r"\1\1", w), re.sub(r"(.)\1{2,}", r"\1", w)
            w = two if two.lower() in KNOWN | REACTION_WORDS else one
        key = w.lower()
        if key in SHORT_FORMS:
            out.extend(SHORT_FORMS[key].split())
        elif key.endswith("'s"):
            out.append(w[:-2])
        else:
            out.extend(split_joined(spelled(w)))
    return swap_phrases(out, starts)


def protect(toks, starts):
    """Hide names from the filler rules so they are never cut apart:
    every known subject name, and any filler word written with a capital
    letter inside a sentence (a likely title, e.g. 'Just Dance')."""
    low, out, held, i = [t.lower() for t in toks], [], [], 0
    while i < len(toks):
        span = next((len(a) for a in ALIAS_TOKENS if low[i:i + len(a)] == a), 0)
        if (not span and low[i] in SINGLE_FILLERS and toks[i][0].isupper()
                and not toks[i].isupper() and i not in starts):
            span = 1
        if span:
            out.append(f"\u00a7{len(held)}")
            held.append(toks[i:i + span])
            i += span
        else:
            out.append(toks[i])
            i += 1
    return out, held


def restore(toks, held):
    out = []
    for t in toks:
        out.extend(held[int(t[1:])] if t.startswith("\u00a7") else [t])
    return out


def strip_edge(toks, plist, at_start):
    changed = True
    while changed:
        changed = False
        low = [t.lower() for t in toks]
        for p in plist:
            n = len(p)
            if len(toks) > n and (low[:n] if at_start else low[-n:]) == p:
                toks = toks[n:] if at_start else toks[:-n]
                changed = True
                break
    return toks


def strip_anywhere(toks, plist):
    out, i = [], 0
    low = [t.lower() for t in toks]
    while i < len(toks):
        hit = next((p for p in plist if low[i:i + len(p)] == p), None)
        if hit:
            i += len(hit)
        else:
            out.append(toks[i])
            i += 1
    return out or toks


def clean(toks, starts=frozenset({0})):
    toks, held = protect(toks, starts)
    toks = strip_edge(toks, START, True)
    toks = strip_anywhere(toks, FILLERS)
    toks = strip_edge(toks, START, True)
    toks = restore(strip_edge(toks, TRAILERS, False), held)
    return [fix_spelling(t) for t in toks]


# --------------------------------------------------------------- 2. understand
ALIAS_WORDS_FULL = {}  # a one-word name -> the thing it names


def partial_name(words, padded):
    """A known name given in part: 'china wall' -> the Great Wall of China.
    At least two of its main words must be present, and most of them."""
    best = None
    owners = {}  # word -> the subjects whose names use it
    if not ALIAS_WORDS_FULL or ALIAS_WORDS_FULL.get("") is not FACTS:
        ALIAS_WORDS_FULL.clear()
        ALIAS_WORDS_FULL[""] = FACTS
        for subj in FACTS["subjects"]:
            for a in subj["aliases"]:
                if " " not in a:
                    ALIAS_WORDS_FULL.setdefault(a, subj)
    for subj in FACTS["subjects"]:
        for w in {w for a in subj["aliases"] for w in a.split()}:
            owners[w] = owners.get(w, 0) + 1
    for subj in FACTS["subjects"]:
        if any(f" {a} " in padded for a in subj["aliases"]):
            continue  # named in full; the normal match handles it
        for alias in subj["aliases"]:
            core = [w for w in alias.split() if w not in STOP]
            hit = [w for w in core if w in words]
            # one of the words must belong to this name alone: 'national' and
            # 'denmark' are in many names and point at none of them
            # 'is denmark part of germany' names Denmark, not 'the Denmark Germany
            # border': a word that is another thing's whole name does not help when
            # a word only this name has ('border') is missing
            elsewhere = any(w in ALIAS_WORDS_FULL and ALIAS_WORDS_FULL[w] is not subj for w in hit)
            lacking = any(owners[w] == 1 for w in core if w not in hit)
            if len(core) >= 2 and len(hit) >= 2 and len(hit) / len(core) >= 0.6 \
                    and any(owners[w] == 1 for w in hit) and not (elsewhere and lacking):
                if not best or len(hit) > len(best[1]):
                    best = (subj, hit)
    return best


def geo_word(text, kinds=None):
    """Which geography word group the sentence uses, if any (from geography.topic)."""
    for kind, phrases in GEO["words"].items():
        if (kinds is None or kind in kinds) and any(
                re.search(rf"\b{re.escape(p)}\b", text) for p in phrases):
            return kind
    return None


def find_subjects(text, words, loose=False):
    found, rest = [], f" {text} "
    # words inside a list's full name ('danish islands') are not a misspelt subject
    listed = {w for a, _ in TOPIC_ALIASES if " " in a and f" {a} " in rest for w in a.split()}
    guess_words = [w for w in words if w not in listed]
    part = partial_name(guess_words, rest)
    if part:
        subj, hit = part
        hit = sorted(hit, key=lambda w: rest.index(f" {w} "))
        found.append((rest.index(f" {hit[0]} "), subj))
        rest = rest.replace(f" {hit[0]} ", " _ ", 1)
        for w in hit[1:]:
            rest = rest.replace(f" {w} ", " ", 1)
    for alias, subj in ALIASES:
        if f" {alias} " in rest:
            if subj not in [s for _, s in found]:
                found.append((rest.index(f" {alias} "), subj))
            rest = rest.replace(f" {alias} ", " _ ")
    subjects = [s for _, s in sorted(found, key=lambda p: p[0])]
    last = STATE["last"]
    strong = next((w for w in words if w in RULES["pronouns_strong"]), None)
    weak = next((w for w in words if w in RULES["pronouns_weak"]), None)
    # "that"/"this" point back when no subject is named, or when the sentence
    # compares something ("is that bigger than earth")
    comparing = "than" in words or any(w in RULES["compare_words"] for w in words)
    relating = comparing or bool(geo_word(text)) or (
        len(words) > 1 and words[0] in RULES["yesno_starters"] and words[1] == weak)
    pronoun = strong if (strong and last and last not in subjects) else \
        weak if (weak and last and last not in subjects and (not subjects or relating)) else None
    if pronoun:
        subjects.insert(0, last)
        rest = re.sub(rf" {pronoun} ", " _ ", rest, count=1)
    if not subjects:  # spelling slip: take the closest known name
        hit = closest_subject(guess_words, loose)
        if hit:
            subj, chunk, guessed = hit
            GUESS["subject"] = subj if guessed else None
            return [subj], f" {text} ".replace(f" {chunk} ", " _ ").strip()
    return subjects, re.sub(r"\s+", " ", rest).strip()


def closest_subject(words, loose):
    """Closest known name to something in the sentence, or None.
    Strict matching compares letters. Loose matching compares consonant
    outlines and is only used where the sentence calls for a name."""
    limits = GRAMMAR["closest"]
    names = [a for a, _ in ALIASES if len(a) >= 4]
    for n in (3, 2, 1):
        for i in range(len(words) - n + 1):
            chunk = " ".join(words[i:i + n])
            if len(chunk) < 4 or all(w in STOP for w in words[i:i + n]) \
                    or all(w in STOP or w in HEARD for w in words[i:i + n]):
                continue  # 'forest' is a word the topics know, not a misspelt Furesø
            close = difflib.get_close_matches(chunk, names, n=1, cutoff=limits["strict"])
            if close:
                return next(s for a, s in ALIASES if a == close[0]), chunk, False
    best = None
    for w in words if loose else []:
        if w in STOP or w in HEARD or len(w) < 5 or len(outline(w)) < limits["min_outline"]:
            continue
        for name in names:
            if " " in name or name[0] != w[0] or len(outline(name)) < limits["min_outline"] \
                    or len(name) < len(w):  # people drop letters, they seldom add two: sweden is not swan
                continue
            score = difflib.SequenceMatcher(None, outline(w), outline(name)).ratio()
            if score >= limits["loose"] and (not best or score > best[0]):
                best = (score, name, w)
    if best:
        return next(s for a, s in ALIASES if a == best[1]), best[2], True
    return None


def unknown_topic(toks):
    cased = " ".join(toks)
    m = re.match(r"^why (is|are) ((?:the |a |an )?\w+) (.+)$", cased, re.I)
    if m:
        cased = f"why {m.group(2)} {m.group(1).lower()} {m.group(3)}"
    else:
        for frame in RULES["topic_frames"]:
            cased, n = re.subn(frame, "", cased, count=1, flags=re.I)
            if n:
                break
    cased = cased.strip()
    first = cased.split(" ")[0] if cased else ""
    if first.lower() in ("why", "how", "what", "the", "a", "an", "whether"):
        cased = first.lower() + cased[len(first):]
    return cased


def read_hints(spoken):
    """Length and audience wishes found in the prompt, e.g. 'briefly', 'for a kid'."""
    h = PLANS["hints"]
    length = "short" if re.search(h["short"], spoken) else \
        "long" if re.search(h["long"], spoken) else "medium"
    return {"length": length,
            "audience": "child" if re.search(h["child"], spoken) else "general"}


def calc_expr(raw):
    """A plain sum typed as a question: 'what is 12 x 3' -> ('12 × 3', '36')."""
    t = raw.lower().replace("\u00d7", "*").replace("\u00f7", "/").replace(",", "")
    t = re.sub(r"\b(what is|whats|what's|calculate|compute|how much is|work out|equals|is)\b", " ", t)
    for word, op in (("plus", "+"), ("minus", "-"), ("times", "*"), ("multiplied by", "*"),
                     ("divided by", "/"), ("over", "/")):
        t = re.sub(rf"\b{word}\b", op, t)
    t = re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", t).strip(" ?=.!")
    if "**" in t or not re.fullmatch(r"[\d\s.+\-*/()]+", t) \
            or not re.search(r"\d\s*[+\-*/]\s*\(?\s*\d", t):
        return None
    try:
        value = eval(t, {"__builtins__": {}}, {})  # only digits and + - * / ( ) reach here
    except Exception:
        return None
    if isinstance(value, float):
        value = int(value) if value.is_integer() else round(value, 4)
    shown = re.sub(r"\s*([+\-*/])\s*", r" \1 ", t).strip()
    return shown.replace("*", "\u00d7").replace("/", "\u00f7"), number(value)


def rank_request(words, text, rest, subjects):
    """A question about where something stands among its kind:
    'is France big compared to other EU countries', 'what is the tallest mountain'."""
    kind = next((KIND_WORDS[w] for w in rest.split() if w in KIND_WORDS), None)  # not a name
    top = next((k for k in RULES["superlatives"] if re.search(rf"\b{k}\b", text)), None)
    adj = next((w for w in words if w in RULES["gradable"]), None)
    if not kind or not (top or adj):
        return None
    focal = next((x for x in subjects if x.get("kind") == kind), None)
    if not focal and not top:
        return None
    if top:
        classes, want = RULES["superlatives"][top]
    else:
        classes = RULES["gradable"][adj]["classes"]
        want = "min" if adj in RULES["gradable_small"] else "max"
    return {"skill": "rank", "kind": kind, "focal": focal, "classes": classes, "want": want,
            "region": next((x for x in subjects if x is not focal), None),
            "asked_top": bool(top), "yesno": words[0] in RULES["yesno_starters"]}


def fit_rule(rule, a, b):
    """Pick the fact two things can really be compared on. 'Bigger' normally
    means diameter, but two countries share an area, not a diameter."""
    name, _, _, want = rule

    def numeric(x, n):
        fact = x.get("props", {}).get(n)
        return fact if fact and not isinstance(fact["value"], str) else None
    if numeric(a, name) and numeric(b, name):
        return rule
    for cls in RULES["compare_classes"].get(name, []):
        for n, fact in a.get("props", {}).items():
            other = numeric(b, n)
            if fact["class"] == cls and numeric(a, n) and other and unit_key(other.get("unit")) == unit_key(fact.get("unit")):
                return [n, *PROP_WORDS.get(n, ("greater", "smaller")), want]
    return rule


REACTIONS = {cls: [w.split() for w in words] for cls, words in RULES["reactions"].items()}
REACTION_WORDS = {w[0] for group in REACTIONS.values() for w in group if len(w) == 1}
PARTICLES = set(RULES["reaction_particles"])


def read_reaction(low):
    """Is this short message a reaction to the last answer, and which kind?
    'damn', 'oh wow', 'thats crazy', 'so far', 'really?' are; 'is that far' is not."""
    core = [w for w in low if w not in ("oh", "ah", "well", "lol")]
    for cls, phrases in REACTIONS.items():  # whole phrases first: 'no way', 'are you sure'
        if low in phrases or core in phrases:
            return cls
    for cls, phrases in REACTIONS.items():  # two in a row: 'no way really', 'wow nice'
        for cut in range(1, len(core)):
            if core[:cut] in phrases and any(core[cut:] in group for group in REACTIONS.values()):
                return cls
    if not low or len(low) > 6 or low[0] in RULES["yesno_starters"] \
            or set(low) & set(GRAMMAR["question_words"]):
        return None
    left = [w for w in low if w not in PARTICLES]
    kinds = [cls for w in (left or low) for cls, phrases in REACTIONS.items() if [w] in phrases]
    sizes = [w for w in left if w in RULES["gradable"] or w in ("lot", "much", "many", "far")]
    if "not" in left and sizes and all(w == "not" or w in sizes for w in left):
        return "agree"  # 'thats not very high': a remark, not a question
    if any(w not in REACTION_WORDS and w not in sizes for w in left):
        return None  # something else is being said
    if kinds:
        return kinds[0]
    return "surprise" if sizes and len(low) > len(left) else None  # 'thats far', 'so big'


def geo_request(words, text, subjects):
    """Two places and a geography word: distance, near/far, or direction."""
    kind = geo_word(text, ("direction",)) or geo_word(text, ("near",)) \
        or geo_word(text, ("far",)) or geo_word(text, ("distance",))
    if not kind or len(subjects) < 2:
        return None
    a, b = subjects[:2]
    if "geo" not in a or "geo" not in b:
        if kind == "distance":
            return None  # a stored distance may still answer it
        return {"skill": "geo_missing", "subject": a if "geo" not in a else b}
    return {"skill": "geo", "kind": kind, "subjects": [a, b],
            "yesno": words[0] in RULES["yesno_starters"],
            "asked": next((w for w in ("north", "south", "east", "west") if w in words), None)}


def classify_yesno(words, rest, subjects):
    subj = subjects[0]
    claim = [w for w in rest.split() if w != "_"]
    digits = [w for w in words if w.isdigit()]
    if len(subjects) >= 2:
        for word, rule in RULES["compare_words"].items():
            if word in words:
                return {"skill": "yesno", "kind": "compare", "subjects": subjects[:2],
                        "rule": fit_rule(rule, *subjects[:2])}
    if len(subjects) >= 2 and re.match(
            r"^(?:is|are|was|were) _ (?:located |situated |found )?(?:in|inside|within|part of) _$", rest):
        return {"skill": "yesno", "kind": "inside", "subjects": subjects[:2]}
    if "born" in words:
        return {"skill": "yesno", "kind": "born", "subject": subj,
                "claim": words[words.index("born") + 1:]}
    cls = verb_class(words, "date_verbs") if digits else None
    if cls:
        return {"skill": "yesno", "kind": "date", "class": cls, "subject": subj, "claim": digits}
    cls = verb_class(words, "agent_verbs")
    if cls and any(cls in s.get("agents", {}) for s in subjects):
        # the thing that was made is the subject, even when the maker is known too
        owner = next(s for s in subjects if cls in s.get("agents", {}))
        for other in subjects:
            if other is not owner:
                claim += sorted(wordset(other["name"]))
        return {"skill": "yesno", "kind": "agent", "class": cls, "subject": owner,
                "claim": claim}
    m = re.match(r"^(?:is|are|was|were) _ (.+)$", rest)
    said = [w for w in m.group(1).split() if w not in RULES["degree_words"]] if m else []
    if len(said) == 1 and said[0] in RULES["gradable"]:  # "is the moon big": no fixed answer
        return dict(RULES["gradable"][said[0]], skill="relative", subject=subj)
    if said:
        kind = "place" if said[0] in ("in", "on", "at", "near") else "category"
        return {"skill": "yesno", "kind": kind, "subject": subj,
                "article": said[0] in ("a", "an", "the"),
                "claim": [w for w in said if w not in ("a", "an", "the", "in", "on", "at", "near")]}
    # anything else: a claim to check against the sentences stored for the subject
    said = [w for w in rest.split()[1:] if w != "_"]
    content = [lem(w) for w in said if w not in STOP]
    for other in subjects[1:]:
        content += sorted(lemset(other["name"]) - STOP)
    return {"skill": "yesno", "kind": "other", "subject": subj, "claim": content,
            "starter": words[0], "verbs": [lem(w) for w in said],
            "negated": bool(NEGATIONS & set(words))}


def own_fact(subj, classes, strict=False):
    """The fact that answers 'how big is it' for this thing. A fact named after
    what it measures ('area', 'height', 'length') is the thing's own measurement;
    of those, the one the topic lists first wins, so the topic decides whether a
    lake is 'big' by area or by depth. A fact with another name ('coastline',
    'wingspan') measures a part: it is used only when nothing else fits, and
    never with 'strict'."""
    props = subj.get("props", {})
    fits = [n for n, p in props.items() if p["class"] in classes]
    own = [n for n in fits if n == props[n]["class"] or n in classes]
    if "size" in own:
        return "size"
    if own:
        return own[0]
    if strict or not fits:
        return None
    return next(n for c in classes for n in fits if props[n]["class"] == c)


def judged(subj, text):
    """The topic's own answer to a judging question about this thing ('is it big',
    'is denmark expensive'). Returns the judge line and whether the word asked
    is true of the thing. The longest matching word or phrase wins."""
    best = None
    padded = f" {text} "
    for entry in subj.get("judge", []):
        for ok, key in ((True, "yes"), (False, "no")):
            for phrase in entry[key]:
                if f" {phrase} " in padded and (not best or len(phrase) > len(best[2])):
                    best = (entry, ok, phrase)
    return best[:2] if best else None


def bare_question(words, text):
    """A question that names nothing: 'how big', 'where', 'who built', 'when'.
    Every word is a question word, a rule word or a small word, so it can only
    be about what was just discussed. Returns the word asked for, or None."""
    rule = set(RULES["gradable"]) | set(RULES["compare_words"]) | {"first", "last", "exactly", "located", "born"}
    rule |= {lem(k) for table in ("agent_verbs", "date_verbs") for k in RULES[table]}
    for r in RULES["how_rules"]:
        rule |= set(re.findall(r"[a-z]+", r["match"].replace("\\b", " ")))
    if [w for w in words if w not in STOP and w not in rule and lem(w) not in rule]:
        return None  # something else is named, even if it is unknown
    how = next((r["asked"] for r in RULES["how_rules"] if re.search(r["match"], text)), None)
    return how or next((w for w in words if w in GRAMMAR["question_words"]), None)


def head_name(words):
    """One typed word that is the last word of a single subject's name and of
    no other: 'landscape' for the Danish landscape. Returns (subject, word)."""
    ends = {}
    for subj in FACTS["subjects"]:
        for w in {a.split()[-1] for a in subj["aliases"] if " " in a}:
            ends.setdefault(w, set()).add(subj["id"])
    used = {}
    for subj in FACTS["subjects"]:
        for w in {w for a in subj["aliases"] for w in a.split()}:
            used[w] = used.get(w, 0) + 1
    for w in words:
        if len(w) >= 4 and w not in STOP and len(ends.get(w, ())) == 1 and used.get(w) == 1:
            others = [x for x in words if x != w and x not in ("like", "about")]
            telling = [x for x in others if x not in STOP]
            # nothing else may be named: 'how many people live in sweden' is about Sweden
            if not telling or bare_question(others, " ".join(others)):
                return BY_ID[next(iter(ends[w]))], w
    return None


def ask_anywhere(text, before, liked=True):
    """No subject is named, but the whole question is one that some entity has
    its own phrasing for: 'how long is the coastline' while talking about a
    strait. Every telling word of the question must be among the words of that
    fact's phrases, so 'how many people live in sweden' is not answered with
    Denmark's people, and the phrase needs a word of its own: 'how old' fits
    anything. Returns (subject, key, phrase length, nearness) or None."""
    telling = lambda ws: [w for w in ws if w not in STOP and w not in SHORT_FORMS  # noqa: E731
                          and w not in RULES["gradable"] and w not in ("many", "much")]
    best = None
    for subj in FACTS["subjects"]:
        for key, phrases in subj.get("ask", []):
            known = {w for ph in phrases for w in ph.split()}
            for ph in phrases:
                if " " not in ph or not telling(ph.split()) or not said_in(ph, text, liked):
                    continue
                if [w for w in telling(text.split()) if w not in known and w not in SMALL]:
                    continue
                near = 2 if subj is before else 1 if before and (
                    subj["id"] in before.get("in", ()) or subj["id"] in GEO["main"].values()) else 0
                if not best or (len(ph), near) > best[0]:
                    best = ((len(ph), near), subj, key)
    return (best[1], best[2]) + best[0] if best else None


def best_of_list(text):
    """'which is the biggest' right after a list was given: asked as
    'biggest island' of the thing the list belongs to."""
    lst = STATE.get("last_list")
    m = re.fullmatch(r"(?:and )?(?:which|what|whats)(?: one)?(?: is| are| was)?(?: the)? (\w+)(?: one)?", text)
    owner = BY_ID.get((lst or {}).get("of"))
    if not (m and owner and m.group(1) in RULES["superlatives"]):
        return None
    nouns = {lem(a) for a in lst["aliases"] if " " not in a} | {lem(a.split()[0]) for a in lst["aliases"]}
    same = [k for k, v in RULES["superlatives"].items()
            if v[1] == RULES["superlatives"][m.group(1)][1]
            and set(v[0]) & set(RULES["superlatives"][m.group(1)][0])]
    for key, phrases in owner.get("ask", []):
        for ph in phrases:
            ws = ph.split()
            if len(ws) == 2 and ws[0] in same and lem(ws[1]) in nouns:
                return owner, key
    for ps in GEO["passages"]:  # 'which is the largest island in denmark' as a passage
        if ps["topic"] in owner["topics"] and any(
                re.search(rf"\b({'|'.join(same)}) ({'|'.join(sorted(nouns))})\b", ph) for ph in ps["ask"]):
            return ps
    return None


def list_named(text, owners, owned=False):
    """The list whose longest name is in the sentence. A one-word name such as
    'routes' counts only for the thing it belongs to; with owned=True every
    name must belong to one of the owners."""
    count = {}
    for alias, _ in TOPIC_ALIASES:
        count[alias] = count.get(alias, 0) + 1
    for alias, topic in TOPIC_ALIASES:  # longest names first
        mine = topic.get("of") in owners
        # a one-word name counts for its owner, or anywhere when only one list has it
        if (mine or (not owned and (" " in alias or not topic.get("of") or count[alias] == 1))) \
                and re.search(rf"\b{re.escape(alias)}\b", text):
            return topic
    return None


def mentioned(subj, words):
    """A short follow-up that picks a word out of the conversation: 'what islands',
    'which bridge', 'is there a bridge', 'who is the king'. Returns the topic's own
    sentences about the subject that use that word, a passage when the word is what
    the passage is about, or the word itself when it was in the last answer but the
    topic says nothing more. None when the words do not point back at the subject."""
    asked = [w for w in words if w not in STOP and w not in GRAMMAR["question_words"]
             and w not in ("there", "any", "some", "like") and len(w) > 2]
    content = {lem(w) for w in asked}
    if not content or len(content) > 3 or len(words) > 7:
        return None
    done, last = told(subj), STATE["last_answer"] or ""
    sentences = [u["text"] for u in subj.get("units", []) if u.get("audience", "general") == "general"]
    sentences += [v for vs in subj.get("worded", {}).values() for v in vs[:1]]
    # 'what islands' wants the islands themselves, so a name such as 'the Faroe
    # Islands' or the singular 'island' does not count; 'who is the king' and
    # 'is there a bridge' are happy with 'King Frederik' or 'the Great Belt Bridge'
    several = any(w != lem(w) and w.endswith("s") for w in asked)

    def uses(s):
        body = s.replace("[SUBJECT]", "")
        if several:
            return all(re.search(rf"\b{re.escape(w)}\b", body) for w in asked)
        return content <= lemset(body)  # 'bridge' is happy with 'bridges'


    def named(s):  # the word is part of a name: 'King Frederik', 'the Great Belt Bridge'
        return any(re.search(rf"\b{w.capitalize()}\b", s) for w in asked)
    hits = sorted((s for s in dict.fromkeys(sentences) if uses(s)), key=lambda s: not named(s))
    heard = lambda s: s in done or s.replace("[SUBJECT] ", "").rstrip(".") in last  # noqa: E731
    fresh = [s for s in hits if not heard(s)]
    if fresh:
        return fresh[:2]
    for ps in GEO["passages"]:  # a paragraph of this subject whose question is about just this
        if BY_ID.get(ps.get("of") or GEO["main"].get(ps["topic"])) is subj and any(
                content == {lem(w) for w in ph.split() if w not in STOP} - {lem(a) for a in subj["aliases"]}
                for ph in ps["ask"]):
            return ps
    if len(asked) == 1 and (hits or content <= lemset(last)):
        return asked[0]  # nothing beyond what was already said
    return None


def understand(raw):
    """Turn one typed question into a request dict. Rules only."""
    before = STATE["last"]  # what the conversation was about until now
    sums = calc_expr(raw)
    if sums:
        return {"skill": "calc", "expr": sums[0], "value": sums[1]}
    toks, starts = tokens(raw)
    spoken = " ".join(t.lower() for t in toks)
    intro = re.fullmatch(r"(?:my name is|call me|i am called|you can call me|they call me) (.+)", spoken)
    if intro:
        return {"skill": "smalltalk", "class": "callme",
                "username": " ".join(toks[-len(intro.group(1).split()):])}
    felt = read_reaction(spoken.split())
    if felt and not any(f" {a} " in f" {spoken} " for a, _ in ALIASES) and not any(
            f" {ph} " in f" {spoken} " for phrases, _, _ in GEO["triggers"] for ph in phrases):  # names no subject
        return {"skill": "smalltalk", "class": felt}
    for st in RULES["smalltalk"]:
        if re.fullmatch(st["match"], spoken):
            return {"skill": "smalltalk", "class": st["class"]}
    hints = read_hints(spoken)
    wants_overview = bool(re.search(PLANS["triggers"]["about"], spoken))
    wants_detail = bool(re.search(PLANS["triggers"]["compare_detail"], spoken))
    cue = bool(re.search(RULES["followup_cue"], spoken))
    toks = clean(toks, starts)
    words = [t.lower() for t in toks]
    text = " ".join(words)
    if not words:
        return {"skill": "clarify", "class": "rephrase"}
    for st in RULES["smalltalk"]:
        if re.fullmatch(st["match"], text):
            return {"skill": "smalltalk", "class": st["class"]}
    if re.fullmatch(PLANS["triggers"]["more"], text):
        return dict(hints, skill="more")
    subjects, rest = find_subjects(text, words)
    if not subjects and (wants_overview or cue or STATE["expect"]
                         or any(re.search(f, text) for f in RULES["topic_frames"])):
        subjects, rest = find_subjects(text, words, loose=True)  # a name belongs here

    about = subjects[0] if len(subjects) == 1 else (before if not subjects else None)
    liked = bool(re.search(r"\blike\b", raw.lower()))
    hit = lambda ph: said_in(ph, text, liked)  # noqa: E731
    if about:  # the topic's own phrasings of a question about one of its facts
        found = [(len(ph), key, ph) for key, phrases in about.get("ask", []) for ph in phrases if hit(ph)]
        if found and not subjects:
            # the subject was not named, so the phrase must account for the whole
            # question: 'how long' does not answer 'how long is the coastline'
            own = {w for a in about["aliases"] for w in a.split()} | {
                about.get("kind"), lem(KINDS.get(about.get("kind"), "") or "")}
            left = [w for w in re.sub(rf"\b{re.escape(slim(max(found)[2]))}\b", " ", slim(text), count=1).split()
                    if w not in STOP and w not in SHORT_FORMS and w not in own and lem(w) not in own]
            if left:
                found = []
        if found:
            STATE["last"] = about
            return {"skill": "asked", "subject": about, "key": max(found)[1]}
    if not subjects:
        other = ask_anywhere(text, before, liked)
        # a passage that hears a longer phrase of the question knows it better
        longest = max((len(ph) for ps in GEO["passages"] for ph in ps["ask"] if " " in ph and hit(ph)),
                      default=0)
        if other and (other[3] >= 1 or other[2] > longest):
            STATE["last"] = other[0]
            return {"skill": "asked", "subject": other[0], "key": other[1]}
        other = best_of_list(text)
        if isinstance(other, dict):
            owner = BY_ID.get(other.get("of") or GEO["main"].get(other["topic"]))
            if owner:
                STATE["last"] = owner
                return {"skill": "passage", "subject": owner, "passage": other}
        elif other:
            STATE["last"] = other[0]
            return {"skill": "asked", "subject": other[0], "key": other[1]}
    said = [x for x in subjects if any(f" {a} " in f" {text} " for a in x["aliases"])]
    if not about and len(subjects) > 1:  # 'how much does it rain in denmark': 'it' named nothing
        about = said[0] if len(said) == 1 else None
    # a named subject keeps to its own topics; a subject carried over from the
    # last turn only prefers them ('can i pay in euros' while talking about a sea)
    topics = set(about["topics"]) if about else None
    found = [(len(ph) + (0.5 if topics and ps["topic"] in topics else 0), n)
             for n, ps in enumerate(GEO["passages"])
             if topics is None or ps["topic"] in topics or not said
             for ph in ps["ask"] if hit(ph) and ((about and (not topics or ps["topic"] in topics)) or " " in ph)
             and (ph not in ps.get("short", ()) or not said
                  or about is BY_ID.get(ps.get("of") or GEO["main"].get(ps["topic"])))]
    if len(said) > 1:  # two things named: only a passage whose own phrase names them all
        found = [(n, i) for n, i in found
                 if any(len(ph) == int(n) and hit(ph) and all(
                     any(f" {a} " in f" {ph} " for a in x["aliases"]) for x in said)
                     for ph in GEO["passages"][i]["ask"])]
    if found:  # a paragraph written ahead of time for this kind of question
        ps = GEO["passages"][max(found)[1]]
        owner = (about if len(subjects) <= 1 else None) \
            or BY_ID.get(ps.get("of") or GEO["main"].get(ps["topic"]))
        if owner:
            STATE["last"] = owner
            return {"skill": "passage", "subject": owner, "passage": ps}
    for phrases, topic, recipe in GEO["triggers"]:  # a topic's own way of answering
        said = next((ph for ph in phrases if re.search(rf"\b{re.escape(ph)}\b", text)), None)
        if said:
            # only a subject named outside the trigger's own words counts:
            # 'national symbols' is not a misspelt 'national bank'
            outside = f" {re.sub(rf'\b{re.escape(said)}\b', '_', text)} "
            named = [x for x in subjects if any(f" {a} " in outside for a in x["aliases"])
                     or x is before and re.search(r" (it|its|they|their|this|that) ", outside)]
            main = BY_ID.get(GEO["main"].get(topic))
            about = next((x for x in named if topic in x["topics"]), None) \
                or (main if not named and main else None) \
                or (before if before and topic in before["topics"] and not named else None)
            if about and GEO["recipes"].get((topic, recipe)):
                STATE["last"] = about
                return dict(hints, skill="about", subject=about, recipe=recipe)
    asks_list = re.search(r"\b(what|which|list|name)\b", text) \
        and not re.search(r"\b(what|which) (is|was)\b", text)
    if not subjects and before and asks_list:  # 'what islands' right after talking about Denmark
        topic = list_named(text, {before["id"]})
        if topic:
            return {"skill": "list", "topic": topic}
    if not subjects:
        asked = bare_question(words, text)
        if asked and before:  # 'how big' right after talking about something
            subjects, rest = [before], text
        elif asked and asked not in GRAMMAR["question_words"]:
            return {"skill": "clarify", "class": "which_subject", "property": asked}
        elif asked:
            return {"skill": "clarify", "class": "rephrase"}

    if subjects and asks_list:  # 'what seas are around denmark', 'what are the largest islands in denmark'
        topic = list_named(text, {x["id"] for x in subjects}, owned=True)
        if topic:
            STATE["last"] = subjects[0]
            return {"skill": "list", "topic": topic}
    if len(subjects) == 1 and words[0] in RULES["yesno_starters"] \
            and not re.search(r"\b(than|compared|among|other|most|least)\b", text):
        verdict = judged(subjects[0], text)  # the topic wrote its own answer to 'is it big'
        if verdict:
            STATE["last"] = subjects[0]
            return {"skill": "judge", "subject": subjects[0], "entry": verdict[0],
                    "ok": verdict[1], "yesno": True}
    rank = rank_request(words, text, rest, subjects)
    if rank:
        STATE["last"] = rank["focal"] or STATE["last"]
        return rank

    if subjects and re.search(r"\b(what are|which are|list|name the|how many)\b", text):
        # a list that belongs to the thing named: 'what are the routes on kilimanjaro'
        for alias, topic in TOPIC_ALIASES:
            if topic.get("of") in [x["id"] for x in subjects] \
                    and re.search(rf"\b{re.escape(alias)}\b", text):
                STATE["last"] = subjects[0]
                return {"skill": "count" if "how many" in text else "list", "topic": topic}
    if not subjects:
        topic = list_named(text, {(STATE["last"] or {}).get("id")})
        if topic and "how many" in text:
            return {"skill": "count", "topic": topic}
        if topic and re.search(r"\b(what|list|name|which)\b", text):
            return {"skill": "list", "topic": topic}
        found = mentioned(before, words) if before else None
        if isinstance(found, dict):
            STATE["last"] = before
            return {"skill": "passage", "subject": before, "passage": found}
        if found is not None:  # a word picked out of what was just said
            STATE["last"] = before
            return {"skill": "mention", "subject": before,
                    "texts": found if isinstance(found, list) else [],
                    "word": found if isinstance(found, str) else None}
        head = head_name(words)  # 'the landscape' for the Danish landscape
        if head:
            subjects, rest = [head[0]], re.sub(rf"\b{head[1]}\b", "_", text, count=1)
    if not subjects:
        topic = unknown_topic(toks)
        if not topic or all(w in RULES["fillers"] for w in topic.lower().split()):
            return {"skill": "clarify", "class": "rephrase"}
        asked = next((r for r in RULES["how_rules"] if re.search(r["match"], text)), None)
        framed = bool(asked or wants_overview or cue
                      or any(re.search(f, text) for f in RULES["topic_frames"]))
        return {"skill": "unknown", "class": "topic", "topic": topic, "framed": framed,
                "classes": asked["classes"] if asked else None}

    subj = subjects[0]
    STATE["last"] = subj
    others = subjects[1:]
    only_subject = not [w for w in rest.split()
                        if w not in ("_", "the", "a", "an", "and", "or", "vs", "versus")]
    if only_subject and not wants_overview:  # a bare name continues the conversation
        waiting = STATE["expect"]
        if waiting and waiting["subject"] is not subj:  # answer to "it depends"
            return {"skill": "relative_compare", "name": waiting["name"],
                    "subjects": [waiting["subject"], subj]}
        if cue and STATE["last_ask"]:  # "and Mars?" repeats the last question
            return dict(STATE["last_ask"], subject=subj, others=[])
    if wants_detail and len(subjects) >= 2:
        return {"skill": "compare_detail", "subjects": subjects[:2]}
    if wants_overview and only_subject:
        return dict(hints, skill="about", subject=subj)
    if len(subjects) == 1 and before and before is not subj and "geo" in before and "geo" in subj \
            and geo_word(text) and re.search(r"\b(from|to)\b", text):
        # 'how far from moshi': the other end is what we were talking about
        subjects = [subj, before] if "from" in words else [before, subj]
    geo = geo_request(words, text, subjects)
    if geo:
        return geo
    if words[0] in RULES["yesno_starters"]:
        return classify_yesno(words, rest, subjects)
    if len(subjects) >= 2:
        asked = next((w for w in words if w in RULES["compare_words"]), None)
        if asked and re.search(r"\bhow much\b", text):
            return {"skill": "difference", "subjects": subjects[:2],
                    "rule": fit_rule(RULES["compare_words"][asked], *subjects[:2])}
        if re.search(r"\bcompared (to|with)\b|\bhow many times\b", text):
            name = fit_rule(RULES["compare_words"][asked], *subjects[:2])[0] if asked else None
            if not name:
                rule = next((r for r in RULES["how_rules"] if re.search(r["match"], text)), None)
                name = next((n for c in (rule["classes"] if rule else [])
                             for n, p in subj.get("props", {}).items() if p["class"] == c), None)
            if name:
                return {"skill": "ratio", "subjects": subjects[:2], "name": name}
        if asked:
            return {"skill": "compare", "subjects": subjects[:2],
                    "rule": fit_rule(RULES["compare_words"][asked], *subjects[:2])}
    qword = next((w for w in words if w in ("what", "who", "when", "where", "why", "how", "which")), "")
    if qword == "why":
        return {"skill": "why", "subject": subj, "text": text}
    if qword == "who":
        cls = verb_class(words, "agent_verbs")
        if cls:
            return {"skill": "who", "class": cls, "subject": subj}
        if hints["length"] != "medium" or hints["audience"] != "general":
            return dict(hints, skill="about", subject=subj)
        if subj.get("kind") != "person":  # 'who is the king of denmark': a word about the thing
            own = {w for a in subj["aliases"] for w in a.split()} | {subj.get("kind"), "_"}
            extra = [w for w in rest.split() if w not in STOP and w not in own and w not in SMALL
                     and w not in GRAMMAR["question_words"] and w not in SHORT_FORMS]
            found = mentioned(subj, extra) if 1 <= len(extra) <= 3 else None
            if isinstance(found, list) and found:
                return {"skill": "mention", "subject": subj, "texts": found, "word": None}
            if extra:
                return {"skill": "unsure", "subject": subj}
        return {"skill": "who", "class": "person", "subject": subj}
    if qword == "when" or "what year" in text:
        return {"skill": "when", "class": verb_class(words, "date_verbs"), "subject": subj}
    if qword == "where":
        cls = ("birthplace" if "born" in words else
               "habitat" if ("live" in words or "lives" in words) else
               "origin" if ("from" in words or "originate" in words) else "location")
        return {"skill": "where", "class": cls, "subject": subj}
    if any(p in text for p in RULES["material_phrases"]):
        return {"skill": "property", "classes": ["material"], "asked": "composition",
                "subject": subj, "others": others}
    for rule in RULES["how_rules"]:
        if re.search(rule["match"], text):
            return {"skill": "property", "classes": rule["classes"], "asked": rule["asked"],
                    "subject": subj, "others": others}
    for name in subj.get("props", {}):
        if name in words:
            return {"skill": "property", "name": name, "asked": name, "subject": subj,
                    "others": others}
    if qword in ("how", "") and not others:  # 'how expensive is denmark', 'denmark expensive?'
        verdict = judged(subj, text)
        if verdict:
            return {"skill": "judge", "subject": subj, "entry": verdict[0], "ok": verdict[1],
                    "yesno": False}
    m = re.search(r"\bwhat (?:is|are|was|were) (?:the |its |their )?(\w+) of\b", text)
    if m:
        return {"skill": "property", "name": m.group(1), "asked": m.group(1),
                "subject": subj, "others": others}
    m = re.fullmatch(r"what (?:is|are|was|were) _ (\w+)", rest) \
        or re.fullmatch(r"what (\w+) (?:is|are|was|were) _", rest)
    if m and m.group(1) not in STOP and m.group(1) not in KIND_WORDS and m.group(1) not in SMALL \
            and m.group(1) not in ("like", "called", "about", "for", "known", "famous", "made",
                                   "exactly", "really", "actually", "kind", "sort", "type"):
        # 'whats its shape', 'what shape is denmark': one named detail, not 'what is it'
        return {"skill": "property", "name": m.group(1), "asked": m.group(1),
                "subject": subj, "others": others}
    if hints["length"] != "medium" or hints["audience"] != "general":
        return dict(hints, skill="about", subject=subj)  # "what is the sun, for a kid?"
    # two or more words that nothing above explained: this asks for something
    # the notes do not hold, not for what the thing is ('the best time to visit denmark')
    own = {w for a in subj["aliases"] for w in a.split()} | {subj.get("kind"), "_"}
    extra = [w for w in rest.split() if w not in STOP and w not in own and w not in SMALL
             and w not in GRAMMAR["question_words"] and w not in SHORT_FORMS]
    if len(extra) >= (1 if text.startswith("who") else 2) and re.match(
            r"(what|which|when|where|who|how|why|is|are|does|do|can)\b", text):
        found = mentioned(subj, extra) if len(extra) <= 3 else None
        if isinstance(found, list) and found:  # the notes do use that word: 'who is the king of denmark'
            return {"skill": "mention", "subject": subj, "texts": found, "word": None}
        if len(extra) >= 2:
            return {"skill": "unsure", "subject": subj}
    return {"skill": "define", "subject": subj}


# ------------------------------------------------------------------- 3. lookup
def number(value):
    if not isinstance(value, (int, float)):
        return str(value)
    if abs(value) >= 1e15:  # too long to read out: 7.34 × 10^22
        mantissa, power = f"{value:.2e}".split("e")
        return f"{float(mantissa):g} \u00d7 10^{int(power)}"
    return f"{value:,}"


def tense_of(subj, key=None):
    """Tense lives with the facts: a subject is marked past, and single
    facts listed under "present" keep the present tense."""
    return "pres" if key in subj.get("present", []) else subj.get("tense", "pres")


def be(subj, past=False):
    if past or subj.get("tense") == "past":
        return "was" if subj["num"] == "sg" else "were"
    return "is" if subj["num"] == "sg" else "are"


def agree(text, subj):
    return re.sub(r"\{([^{}|]*)\|([^{}|]*)\}",
                  lambda m: m.group(1 if subj["num"] == "sg" else 2), text)


def wordset(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def miss_property(subj, asked):
    if asked in TOPIC_VERBS:  # 'climbed' is a verb class, not a property name
        return ({"skill": "unknown", "class": "detail"}, {"SUBJECT": subj["name"]})
    return ({"skill": "unknown", "class": "property", "num": subj["num"]},
            {"SUBJECT": subj["name"], "PROPERTY": asked})


def confirm(subj, detail, ok=True):
    return ({"skill": "yesno", "class": "confirm", "answer": "yes" if ok else "no"},
            {"SUBJECT": subj["name"], "DETAIL": detail})


def comparable(a, b, name):
    """Two stored numbers that may be compared: same fact, same unit."""
    pa, pb = a.get("props", {}).get(name), b.get("props", {}).get(name)
    if (pa and pb and unit_key(pa.get("unit")) == unit_key(pb.get("unit"))
            and not isinstance(pa["value"], str) and not isinstance(pb["value"], str)):
        return pa, pb
    return None


def ratio_phrase(r):
    """Turn a ratio into words: 0.27 -> 'roughly a quarter of', 11 -> 'about 11 times'."""
    if r < 0.01:
        return None
    if 0.9 <= r <= 1.1:
        return "about the same as"
    if r < 0.9:
        for value, words in PLANS["fractions"]:
            if abs(r - value) / value <= 0.10:
                return "roughly " + words
        return f"about {round(r * 100)} percent of"
    if 1.4 <= r <= 1.6:
        return "about one and a half times"
    if r < 1.8:
        return f"about {round((r - 1) * 100)} percent more than"
    if r <= 2.2:
        return "about twice"
    if r < 10 and abs(r - round(r)) > 0.25:
        return f"about {r:.1f} times"
    return f"about {round(r):,} times"


def ratio_item(subj, name, ref):
    pair = comparable(subj, ref, name) if ref else None
    words = ratio_phrase(pair[0]["value"] / pair[1]["value"]) if pair else None
    if not words:
        return None
    return ({"skill": "derive", "class": "ratio"},
            {"RATIO": words, "PROPERTY": name, "SUBJECT_2": ref["name"]})


def is_are(subj):
    return "is" if subj["num"] == "sg" else "are"


def km_between(a, b):
    """Great-circle distance between two entities with coordinates, rounded for speech."""
    (la1, lo1), (la2, lo2) = a["geo"], b["geo"]
    p1, p2 = math.radians(la1), math.radians(la2)
    h = math.sin((p2 - p1) / 2) ** 2 + \
        math.cos(p1) * math.cos(p2) * math.sin(math.radians(lo2 - lo1) / 2) ** 2
    d = 2 * 6371 * math.asin(math.sqrt(h))
    return max(1, round(d)) if d < 20 else int(round(d, -1)) if d < 1000 else int(round(d, -2))


def compass(a, b):
    """Where a lies as seen from b, as one of eight compass words."""
    (la1, lo1), (la2, lo2) = b["geo"], a["geo"]
    p1, p2, dl = math.radians(la1), math.radians(la2), math.radians(lo2 - lo1)
    bearing = math.degrees(math.atan2(
        math.sin(dl) * math.cos(p2),
        math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl))) % 360
    return ["north", "north-east", "east", "south-east", "south", "south-west",
            "west", "north-west"][int((bearing + 22.5) // 45) % 8]


def parents(subj):
    return [BY_ID[i] for i in subj.get("in", []) if i in BY_ID and "name" in BY_ID[i]]


def held_by(container):
    """'in' or 'on', by the kind of the thing that holds it: in a country, on a mountain."""
    return GEO["prep"].get(container.get("kind"), "in")


def path_in(a, b):
    """Follow 'in' links from a until b is reached: tower -> Paris -> France."""
    queue, seen = [[p] for p in parents(a)], set()
    while queue:
        path = queue.pop(0)
        if path[-1] is b:
            return path
        if path[-1]["id"] not in seen and len(path) < 5:
            seen.add(path[-1]["id"])
            queue += [path + [p] for p in parents(path[-1])]
    return None


def where_from_links(subj):
    """A place phrase built from 'in' links: 'in Paris, which is in France'."""
    first = parents(subj)
    if not first:
        return None
    text = f"{held_by(first[0])} " + " and ".join(p["name"] for p in first)
    above = parents(first[0]) if len(first) == 1 else []
    return text + (f", which is {held_by(above[0])} {above[0]['name']}" if above else "")


def stored_sentences(subj):
    """What the facts say about the subject in sentence form, minus the subject itself."""
    out = [subj.get("detail", "")] + [w["detail"] for w in subj.get("why", [])]
    out += [u["text"][len("[SUBJECT] "):].rstrip(".") for u in subj.get("units", [])
            if u["text"].startswith("[SUBJECT] ")]
    return [t for t in out if t]


def supported(subj, claim, verbs=None):
    """A stored sentence that contains every word of the claim, in any word form.
    With 'verbs', the sentence must also be built on one of those verbs, so
    'does the moon have oceans' cannot match a sentence about tides in oceans."""
    for told in stored_sentences(subj):
        if claim and claim <= lemset(told) and (verbs is None or lem(told.split()[0]) in verbs):
            return told
    return None


def backed(subj, told, negated=False, claim=()):
    """Yes when a stored sentence supports the claim; no when that sentence
    is itself a denial ('has almost no atmosphere'). A 'no' that comes after
    the claimed word belongs to a later part of the sentence: 'is a flat
    country, with no point higher than 170 m' still says it is flat."""
    said = [w.rstrip(".,;:!?") for w in told.lower().replace("\u2019", "'").split()]
    at = [n for n, w in enumerate(said) if lem(w) in claim]
    if at:
        said = said[:min(at) + 1]
    denies = bool(NEGATIONS & set(said)) or any(w.endswith("n't") for w in said)
    return confirm(subj, told, ok=(denies == negated))


def check_claim(req):
    """Yes/no questions. Says yes only when the stored fact supports the claim.
    When it does not, it states the stored fact and avoids a bare 'no',
    except for number comparisons, where both values are known."""
    kind = req["kind"]
    if kind == "compare":
        a, b = req["subjects"]
        name, bigger, smaller, want_larger = req["rule"]
        pair = comparable(a, b, name)
        if not pair:
            return miss_property(a if name not in a.get("props", {}) else b, name)
        truth = bigger if pair[0]["value"] > pair[1]["value"] else smaller
        return confirm(a, f"{be(a)} {truth} than {b['name']}",
                       truth == (bigger if want_larger else smaller))
    if kind == "inside":  # worked out by following 'in' links
        a, b = req["subjects"]
        path = path_in(a, b)
        if path:
            return confirm(a, f"{is_are(a)} " + ", which is ".join(
                f"{held_by(x)} {x['name']}" for x in path))
        linked = where_from_links(a)
        if linked and b.get("kind") in ("city", "country", "continent"):
            return confirm(a, f"{is_are(a)} {linked}", ok=False)
        return lookup({"skill": "where", "class": "location", "subject": a})
    subj = req["subject"]
    claim = set(req.get("claim", []))
    if kind == "category":
        forms = {lem(w) for w in claim}
        cat = subj.get("category", "")
        if forms and forms <= lemset(cat) - {"a", "an", "the", "and"}:
            return confirm(subj, f"{be(subj)} {cat}")
        told = supported(subj, forms)  # "is mars red" -> "Mars looks red"
        if told and req.get("article"):
            # 'is jutland an island' asks what it is: a sentence that only mentions
            # an island ('is linked to the island of Funen') does not say so
            first = next((n for n, w in enumerate(told.lower().split()) if lem(w.strip(".,;:")) in forms), 9)
            lead = told.lower().split()[:first]
            if first > 4 or not lead or lead[0] not in ("is", "are", "was", "were") \
                    or any(w in ("to", "by", "of", "in", "on", "with", "from", "near") for w in lead):
                told = None
        if told:
            return backed(subj, told, claim=forms)
        if not req.get("article") or forms <= {"lot", "bit", "few", "many", "much"}:
            # a quality the facts say nothing about ('is that a lot' is not 'is it a planet')
            return {"skill": "unknown", "class": "detail"}, {"SUBJECT": subj["name"]}
        return lookup({"skill": "who", "class": "person", "subject": subj}
                      if "known_for" in subj else {"skill": "define", "subject": subj})
    if kind == "place":
        place = subj.get("places", {}).get("location")
        if not place:
            return miss_property(subj, "location")
        if claim and claim <= wordset(place):
            return confirm(subj, f"{be(subj)} {place}")
        return lookup({"skill": "where", "class": "location", "subject": subj})
    if kind == "born":
        claim -= {"in", "on", "at", "the"}
        digits = {w for w in claim if w.isdigit()}
        fact = subj.get("dates", {}).get("birth") if digits else \
            subj.get("places", {}).get("birthplace")
        if not fact:
            return miss_property(subj, "date of birth" if digits else "birthplace")
        if (digits or claim) and (digits or claim) <= wordset(fact):
            return confirm(subj, f"{be(subj, past=True)} born {fact}")
        return lookup({"skill": "when", "class": "birth", "subject": subj} if digits
                      else {"skill": "where", "class": "birthplace", "subject": subj})
    if kind == "date":
        fact = subj.get("dates", {}).get(req["class"])
        if not fact:
            return miss_property(subj, "date")
        if claim <= wordset(fact):
            return confirm(subj, f"{agree(RULES['date_phrases'][req['class']], subj)} {fact}")
        return lookup({"skill": "when", "class": req["class"], "subject": subj})
    if kind == "agent":
        person = subj.get("agents", {}).get(req["class"])
        if not person:
            return miss_property(subj, req["class"])
        names = {w for w in wordset(person) if len(w) >= 4}
        if names & claim:
            part = RULES["agent_participles"][req["class"]]
            return confirm(subj, f"{be(subj, past=True)} {part} by {person}")
        return lookup({"skill": "who", "class": req["class"], "subject": subj})
    asks_with_be = lem(req.get("starter", "is")) == "be"
    told = supported(subj, claim, None if asks_with_be else set(req.get("verbs", [])))
    if told:  # "does mars have moons" -> "Mars has two small moons, Phobos and Deimos"
        return backed(subj, told, req.get("negated", False))
    return {"skill": "unknown", "class": "detail"}, {"SUBJECT": subj["name"]}


def rank_answer(req):
    """Worked out: order every known thing of one kind by one measure."""
    kind, focal, region = req["kind"], req["focal"], req["region"]
    members = [x for x in FACTS["subjects"] if x.get("kind") == kind
               and (not region or x is region or path_in(x, region))]
    chosen, name = [], None
    for cls in req["classes"]:  # first measure that at least two of them share
        found = [(x, n, f) for x in members for n, f in x.get("props", {}).items()
                 if f["class"] == cls and not isinstance(f["value"], str)]
        units = {f.get("unit") for _, _, f in found}
        if len(found) >= 2 and len(units) == 1:
            chosen, name = found, found[0][1]
            break
    if not chosen or (focal and focal not in [x for x, _, _ in chosen]):
        who = focal or region
        return ({"skill": "unknown", "class": "detail"}, {"SUBJECT": who["name"]}) if who else \
            ({"skill": "clarify", "class": "rephrase"}, {})
    chosen.sort(key=lambda item: item[2]["value"], reverse=True)
    bigger, smaller, biggest, smallest = RULES["prop_words"].get(
        name, ["greater", "smaller", "greatest", "smallest"])
    place = f" in {region['name']}" if region else ""
    count = len(chosen)
    if not focal:  # "what is the tallest mountain"
        best, _, fact = chosen[0] if req["want"] == "max" else chosen[-1]
        return ({"skill": "derive", "class": "top", "num": best["num"]},
                {"SUBJECT": best["name"], "KIND": kind + place, "VALUE": number(fact["value"]),
                 "SUPERLATIVE": biggest if req["want"] == "max" else smallest,
                 "UNIT": fact.get("unit", "")})
    pos = [x for x, _, _ in chosen].index(focal)
    fact = chosen[pos][2]
    slots = {"SUBJECT": focal["name"], "KINDS": KINDS[kind] + place,
             "VALUE": number(fact["value"]), "UNIT": fact.get("unit", "")}
    at_end = pos in (0, count - 1)
    if at_end:
        slots.update(SUPERLATIVE=biggest if pos == 0 else smallest, COUNT=str(count))
        detail = (f"{is_are(focal)} the {slots['SUPERLATIVE']} of the {count} {slots['KINDS']} "
                  f"I know of, at about {slots['VALUE']} {slots['UNIT']}").strip()
    else:
        slots.update(COMPARATIVE=bigger, BELOW=str(count - 1 - pos), COUNT=str(count - 1))
        detail = (f"{is_are(focal)} {bigger} than {slots['BELOW']} of the {count - 1} other "
                  f"{slots['KINDS']} I know of, at about {slots['VALUE']} {slots['UNIT']}").strip()
    if req["asked_top"] and req["yesno"]:  # "is France the biggest country in the EU"
        hit = (pos == 0) if req["want"] == "max" else (pos == count - 1)
        return confirm(focal, detail, ok=hit)
    return ({"skill": "derive", "class": "rank_end" if at_end else "rank_mid",
             "num": focal["num"]}, slots)


def lookup(req):
    """Return (tags, slots) for one answer sentence, using only stored facts.
    A tag starting with "_" is a note for the wording stage, not a template tag."""
    skill = req["skill"]
    if skill == "unsure":  # a known thing, but a question none of the rules could place
        return {"skill": "unknown", "class": "detail"}, {"SUBJECT": req["subject"]["name"]}
    if skill == "asked":  # a topic's own 'ask' phrase pointed straight at one of its lines
        subj, key = req["subject"], req["key"]
        kind, _, rest = key.partition(" ")
        if key == "is":
            return lookup({"skill": "who" if subj.get("kind") == "person" else "define",
                           "class": "person", "subject": subj})
        if kind in ("date", "agent", "place") and rest:
            return lookup({"skill": {"date": "when", "agent": "who", "place": "where"}[kind],
                           "class": rest, "subject": subj})
        if kind == "why":
            return lookup({"skill": "why", "subject": subj, "text": rest})
        return lookup({"skill": "property", "name": key, "asked": key, "subject": subj, "others": []})
    if skill in ("smalltalk", "clarify"):
        return ({"skill": skill, "class": req["class"]},
                {"NAME": PERSONA["name"], "PROPERTY": req.get("property", "detail")})
    if skill == "unknown":
        if STATE["log_misses"]:
            with open(os.path.join(HERE, "misses.log"), "a", encoding="utf-8") as f:
                f.write(req["topic"] + "\n")
        return {"skill": "unknown", "class": "topic", "queued": "no"}, {"TOPIC": req["topic"]}
    if skill in ("list", "count"):
        t, items = req["topic"], req["topic"]["items"]
        STATE["last_list"] = t
        if skill == "count" and not t.get("some"):  # never count a list of examples
            return ({"skill": "count", "class": "total", "approx": "no"},
                    {"TOPIC": t["topic"], "VALUE": str(len(items))})
        return ({"skill": "list", "class": "some" if t.get("some") else "items"},
                {"TOPIC": t["topic"], "LIST": ", ".join(items[:-1]) + " and " + items[-1]})
    if skill == "yesno":
        return check_claim(req)
    if skill == "calc":
        return {"skill": "derive", "class": "calc"}, {"EXPR": req["expr"], "VALUE": req["value"]}
    if skill == "rank":
        return rank_answer(req)
    if skill == "geo_missing":
        return miss_property(req["subject"], "location")
    if skill == "geo":  # worked out from coordinates
        a, b = req["subjects"]
        dist = km_between(a, b)
        told = f"{is_are(a)} about {number(dist)} km from {b['name']}"
        if req["kind"] == "direction":
            way = compass(a, b)
            if req["yesno"] and req["asked"]:
                return confirm(a, f"{is_are(a)} {way} of {b['name']}", req["asked"] in way)
            return ({"skill": "geo", "class": "direction", "num": a["num"]},
                    {"SUBJECT": a["name"], "SUBJECT_2": b["name"], "DIRECTION": way})
        if req["yesno"] and req["kind"] in ("near", "far"):
            close, far = dist <= GEO["scale"]["close"][1], dist >= GEO["scale"]["far"][0]
            if close or far:  # in between there is no honest yes or no
                return confirm(a, told, ok=(close if req["kind"] == "near" else far))
        return ({"skill": "property", "class": "distance", "num": a["num"], "approx": "yes"},
                {"SUBJECT": a["name"], "SUBJECT_2": b["name"], "VALUE": number(dist), "UNIT": "km"})
    if skill in ("compare", "difference"):
        a, b = req["subjects"]
        name, bigger, smaller, want_larger = req["rule"]
        pair = comparable(a, b, name)
        if not pair:
            return miss_property(a if name not in a.get("props", {}) else b, name)
        pa, pb = pair
        if skill == "difference":  # worked out: the gap between two stored values
            gap = round(abs(pa["value"] - pb["value"]), 2)
            return ({"skill": "derive", "class": "difference", "num": a["num"]},
                    {"SUBJECT": a["name"], "SUBJECT_2": b["name"], "VALUE": number(gap),
                     "UNIT": pa["unit"],
                     "COMPARATIVE": bigger if pa["value"] >= pb["value"] else smaller})
        hi, lo = ((a, pa), (b, pb)) if pa["value"] >= pb["value"] else ((b, pb), (a, pa))
        (s1, p1), (s2, p2) = (hi, lo) if want_larger else (lo, hi)
        return ({"skill": "compare", "class": "values", "num": s1["num"]},
                {"SUBJECT": s1["name"], "SUBJECT_2": s2["name"],
                 "COMPARATIVE": bigger if want_larger else smaller,
                 "VALUE": number(p1["value"]), "VALUE_2": number(p2["value"]),
                 "UNIT": p1["unit"]})

    subj = req["subject"]
    base = {"SUBJECT": subj["name"]}
    if skill == "property":
        props, name = subj.get("props", {}), req.get("name")
        if not name:
            name = own_fact(subj, req["classes"])
        if name not in props and req.get("others"):  # "how far is Earth from the Moon"
            other = req["others"][0]
            p = other.get("props", {}).get(name or "distance")
            if p and p.get("to") == subj["name"]:
                return lookup(dict(req, subject=other, others=[subj], name=name or "distance"))
        if name not in props:
            return miss_property(subj, req["asked"])
        p = props[name]
        tags = {"skill": "property", "class": p["class"], "num": subj["num"],
                "_tense": tense_of(subj, name)}
        slots = dict(base, PROPERTY=name, VALUE=number(p["value"]))
        if "unit" in p:
            slots["UNIT"] = p["unit"]
        if p["class"] not in ("generic", "material"):
            tags["approx"] = "yes" if p.get("approx") else "no"
        if p["class"] == "distance":
            slots["SUBJECT_2"] = p["to"]
        return tags, slots
    if skill == "define" or (skill == "who" and req["class"] == "person"
                             and "known_for" not in subj):
        if "category" not in subj:
            return miss_property(subj, "description")
        tags = {"skill": "define", "num": subj["num"], "_tense": tense_of(subj)}
        if "detail" in subj:
            return (dict(tags, **{"class": "full"}),
                    dict(base, CATEGORY=subj["category"], DETAIL=subj["detail"]))
        return dict(tags, **{"class": "short"}), dict(base, CATEGORY=subj["category"])
    if skill == "who":
        if req["class"] == "person":
            return ({"skill": "who", "class": "person", "tense": subj.get("tense", "pres")},
                    dict(base, CATEGORY=subj["category"], KNOWN_FOR=subj["known_for"]))
        person = subj.get("agents", {}).get(req["class"])
        if not person:
            return miss_property(subj, req["class"])
        if req["class"] in TOPIC_VERBS:
            return ({"skill": "who", "class": "verb", "_cls": req["class"]},
                    dict(base, PERSON=person, VERBED=agree(TOPIC_VERBS[req["class"]], subj)))
        return ({"skill": "who", "class": req["class"], "num": subj["num"]},
                dict(base, PERSON=person))
    if skill == "when":
        dates = subj.get("dates", {})
        cls = req["class"] or (next(iter(dates)) if len(dates) == 1 else None)
        if cls not in dates:
            return miss_property(subj, "date")
        if cls in TOPIC_VERBS:
            return ({"skill": "when", "class": "verb", "_cls": cls},
                    dict(base, DATE=dates[cls], VERBED=agree(TOPIC_VERBS[cls], subj)))
        return {"skill": "when", "class": cls, "num": subj["num"]}, dict(base, DATE=dates[cls])
    if skill == "where":
        place = subj.get("places", {}).get(req["class"])
        if not place and req["class"] == "location":
            place = where_from_links(subj)
        if not place:
            return miss_property(subj, "location")
        tags = {"skill": "where", "class": req["class"], "_tense": tense_of(subj, req["class"])}
        if req["class"] != "birthplace":
            tags["num"] = subj["num"]
        return tags, dict(base, PLACE=place)
    if skill == "why":
        for w in subj.get("why", []):
            if any(k in req["text"] for k in w["keywords"]):
                return ({"skill": "why", "class": "reason"},
                        dict(base, DETAIL=w["detail"], REASON=w["reason"]))
        return miss_property(subj, "reason")
    return {"skill": "clarify", "class": "rephrase"}, {}


# ---------------------------------------------------------------------- plans
WORDED_PICK = {}


def worded_text(subj, tags, slots):
    """A sentence the topic file already wrote for this exact fact, or None.
    The big model that made the topic knew what the fact means, so its wording
    is used before the templates or the small model get a say."""
    ready = subj.get("worded")
    if not ready:
        return None
    key = fact_key(subj, tags, slots)
    if key not in ready:
        return None
    # one wording per fact for the whole session, so the same fact is never said twice
    return WORDED_PICK.setdefault((subj["id"], key), random.choice(ready[key]))


def fact_key(subj, tags, slots):
    """The name a topic file uses for the fact an answer is about: 'is', 'area',
    'date built', 'place location', 'why hard'."""
    skill, cls = tags.get("skill"), tags.get("class")
    if skill == "define" or (skill == "who" and cls == "person"):
        key = "is"
    elif skill == "property":
        key = slots.get("PROPERTY")
    elif skill == "when":
        key = "date " + (tags.get("_cls") or ("birth" if cls == "birth_full" else cls or ""))
    elif skill == "who":
        key = "agent " + (tags.get("_cls") or cls or "")
    elif skill == "where":
        key = "place " + (cls or "")
    elif skill == "why":
        entry = next((w for w in subj.get("why", []) if w["detail"] == slots.get("DETAIL")), None)
        key = entry and "why " + entry["keywords"][0]
    else:
        key = None
    return key


def recipe_for(subj, name=None):
    """The recipe to follow for this subject: a named one from a trigger, else its
    topic's own 'about' recipe, else the general one in plans.json."""
    for topic in reversed(subj.get("topics", [])):  # the most specific topic is read last
        steps = GEO["recipes"].get((topic, name or "about"))
        if steps:
            return steps
    return PLANS["recipes"]["about"]


def build_plan(subj, audience, recipe=None):
    """Follow the 'about' recipe: collect every sentence the facts can support,
    in order. Each item is one sentence to word later."""
    items = []
    detail = subj.get("detail", "").lower()

    def add(found, link, attach=False):
        tags, slots = found
        ready = tags["skill"] != "unknown" and worded_text(subj, tags, slots)
        if ready:  # the topic file wrote this sentence itself
            mine = lemset(ready.replace("[SUBJECT]", "")) - STOP
            repeat = any("text" in it and len(mine & lemset(it["text"])) >= 0.6 * max(1, len(mine))
                         for it in items)  # 'lies between the North Sea and the Baltic Sea' twice
            if not repeat:
                items.append({"text": ready, "link": link, "attach": attach})
        elif tags["skill"] != "unknown":
            items.append({"tags": tags, "slots": slots, "link": link, "attach": attach})

    def said_already(text):  # skip a place or date the opening sentence already gave
        core = re.sub(r"^(in|on|at|near|between) ", "", text.lower())
        return core in detail

    props = subj.get("props", {})
    dates, places = dict(subj.get("dates", {})), dict(subj.get("places", {}))
    for step in recipe_for(subj, recipe):
        kind, link = step["step"], step["link"]
        if kind == "define":
            add(lookup({"skill": "who", "class": "person", "subject": subj}), link)
        elif kind == "prop":
            names = [n for c in step["classes"] for n, p in props.items() if p["class"] == c]
            for name in names[:step.get("max", 1)]:
                add(lookup({"skill": "property", "name": name, "asked": name,
                            "subject": subj, "others": []}), link)
                extra = step.get("ratio") and ratio_item(
                    subj, name, BY_NAME.get(subj.get("compare_to")))
                if extra:
                    add(extra, "same", attach=True)
        elif kind == "born" and "birth" in dates and "birthplace" in places:
            add(({"skill": "when", "class": "birth_full", "num": subj["num"]},
                 {"SUBJECT": subj["name"], "DATE": dates.pop("birth"),
                  "PLACE": places.pop("birthplace")}), link)
        elif kind == "where":
            for cls, place in places.items():
                if not said_already(place):
                    add(lookup({"skill": "where", "class": cls, "subject": subj}), link)
        elif kind == "when":
            for cls, date in dates.items():
                if not said_already(date):
                    add(lookup({"skill": "when", "class": cls, "subject": subj}), link)
        elif kind == "agent":
            for cls in subj.get("agents", {}):
                add(lookup({"skill": "who", "class": cls, "subject": subj}), link)
        elif kind == "why":
            wanted = [w for w in subj.get("why", [])
                      if not step.get("words") or set(step["words"]) & set(w["keywords"])]
            for w in wanted[:step.get("max", 1)]:
                add(({"skill": "why", "class": "reason"},
                     {"SUBJECT": subj["name"], "DETAIL": w["detail"], "REASON": w["reason"]}), link)
                items[-1]["need"] = ["DETAIL"]  # the sentence must say what it explains
        elif kind == "unit":  # sentences written ahead of time by the desktop converter
            chosen = [u for u in subj.get("units", [])
                      if u["kind"] == step["kind"] and u.get("audience", audience) == audience
                      and (not step.get("words")
                           or any(re.search(rf"\b{re.escape(w.lower())}", u["text"].lower()) for w in step["words"]))]
            for u in chosen[:step.get("max", len(chosen))]:
                if not any(it.get("text") == u["text"] for it in items):
                    items.append({"text": u["text"], "link": link, "attach": False})
    return items


def item_key(it):
    """What a sentence is about, so the same thing is not said twice."""
    if "text" in it:
        return it["text"]
    t, sl = it["tags"], it["slots"]
    return (t["skill"], t.get("class"), sl.get("PROPERTY"), sl.get("DATE"), sl.get("PLACE"),
            sl.get("PERSON"), sl.get("REASON"), sl.get("RATIO"))


def told(subj):
    return STATE["told"].setdefault(subj["id"], set())


def untold(subj, audience="general"):
    """Plan sentences not said yet. A worked-out sentence ('that is 11 times...')
    only makes sense right after its own fact, so it goes when that fact is gone."""
    out, parent_kept = [], False
    for it in build_plan(subj, audience):
        if it["attach"]:
            if parent_kept:
                out.append(it)
            continue
        parent_kept = item_key(it) not in told(subj)
        if parent_kept:
            out.append(it)
    return out


def take(items, n):
    """First n sentences; a derived sentence stays attached to the one before it."""
    count, cut = 0, len(items)
    for i, it in enumerate(items):
        if not it["attach"]:
            count += 1
        if count > n:
            cut = i
            break
    return items[:cut], items[cut:]


# ---------------------------------------------- the wording model (language/model.json)
def plan_line(items, subj, tone, opening):
    """A plan as the model sees it: what each sentence is for and which
    placeholders it must use. No fact appears in it. Returns the line and the
    values that go back into the placeholders afterwards.
    The subject is [SUBJECT]; every other placeholder carries the letter of
    its sentence, e.g. [VALUE-b], so each can be checked on its own."""
    pron = subj.get("pronoun", "it" if subj["num"] == "sg" else "they")
    parts, slots = [], {"SUBJECT": subj["name"]}
    for letter, it in zip("abcdefgh", items):
        if "text" in it:  # a sentence written ahead of time in the topic file
            lead = it["text"].startswith("[SUBJECT] ") and it["text"].count("[SUBJECT]") == 1
            first = opening and letter == "a"
            said = it["text"]
            if not said.startswith("[SUBJECT]") and not said.startswith(subj["name"]):
                said = said[0].lower() + said[1:]  # 'More than a million...' may follow a comma
            slots[f"SAY-{letter}"] = said.replace(
                "[SUBJECT]", pron if lead and not first else subj["name"]).rstrip(". ")
            parts.append(f"{letter} say: SAY-{letter}")
            continue
        tags, names = it["tags"], []
        for name, value in it["slots"].items():
            if name == "PROPERTY" and tags["skill"] == "property" \
                    and tags.get("class") not in ("generic", "material", "measured"):
                continue  # 'height' is already said by the kind of fact: property/height
            if name == "SUBJECT" and value == subj["name"]:
                names.append("SUBJECT")
            else:
                names.append(f"{name}-{letter}")
                slots[f"{name}-{letter}"] = value
        flags = "".join(
            [" past" if "past" in (tags.get("tense"), tags.get("_tense")) else "",
             " approx" if tags.get("approx") == "yes" else ""])
        parts.append(f"{letter} {tags['skill']}/{tags.get('class', '-')}{flags}: {' '.join(names)}")
    head = f"tone={tone} pron={pron} open={'yes' if opening else 'no'}"
    return f"{head} | " + " ; ".join(parts), slots


def check_wording(plan, text):
    """Does a paragraph follow its plan? Returns a list of problems (empty = good).
    Used on training pairs and on every model output before it is shown."""
    head, _, body = plan.partition(" | ")
    needed = set(re.findall(r"[A-Z][A-Z0-9_]*-[a-h]", body))
    found = re.findall(r"\[([^\[\]]*)\]", text)
    problems = []
    for name in sorted(needed):
        n = found.count(name)
        if n != 1:
            problems.append(f"[{name}] used {n} times, must be once")
    for name in sorted(set(found) - needed - {"SUBJECT"}):
        problems.append(f"[{name}] is not in the plan")
    subject = found.count("SUBJECT")
    if "open=yes" in head and "SUBJECT" in body.split() and subject == 0:
        problems.append("[SUBJECT] is never named in an opening paragraph")
    if subject > max(2, len(needed)):
        problems.append("[SUBJECT] is repeated too often; use the pronoun")
    bare = re.sub(r"\[[^\[\]]*\]", "", text)
    if re.search(r"\d", bare):
        problems.append("a number appears outside a placeholder")
    if "[" in bare or "]" in bare or "=>" in text or "|" in text:
        problems.append("stray bracket or plan text in the paragraph")
    if not text.strip() or text.strip()[-1] not in ".!?":
        problems.append("does not end with a full stop")
    if len(text) > 700 or len(text) < 8:
        problems.append("too long or too short")
    return problems or check_meaning(head, body, text)


def check_meaning(head, body, text):
    """The placeholders are right; is the wording about the right kind of fact?
    Catches 'can weigh [VALUE] [UNIT]' for a lifespan, 'was born' for a death,
    the wrong pronoun, and words the model made up."""
    problems = []
    kinds = {}  # letter -> kind, e.g. 'b' -> 'property/lifespan'
    for part in body.split(" ; "):
        label = part.split(":")[0].split()
        if len(label) >= 2:
            kinds[label[0]] = label[1]
    spans = [(m.start(), m.end(), m.group(1)) for m in re.finditer(r"\[([^\[\]]*)\]", text)]
    owner = lambda name: name.rsplit("-", 1)[1] if "-" in name else None  # noqa: E731
    for letter, kind in kinds.items():
        mine = [sp for sp in spans if owner(sp[2]) == letter]
        if kind == "say" or not mine:
            continue
        before = [sp for sp in spans if sp[1] <= mine[0][0] and owner(sp[2]) not in (letter, None)]
        after = [sp for sp in spans if sp[0] >= mine[-1][1] and owner(sp[2]) not in (letter, None)]
        # Words leading up to this fact: back to the fact before it, or to the start of the sentence.
        start = before[-1][1] if before else 0
        breaks = [m.end() for m in re.finditer(r"[.!?]", text[start:mine[0][0]])]
        same_sentence = not breaks
        start += breaks[-1] if breaks else 0
        # Words after it: up to the next fact or the end of the sentence.
        stop = re.search(r"[.!?]", text[mine[-1][1]:])
        end = min(after[0][0] if after else len(text),
                  mine[-1][1] + (stop.start() if stop else len(text)))
        strip = lambda t: re.sub(r"\[[^\[\]]*\]", " ", t).lower()  # noqa: E731
        lead, tail = strip(text[start:mine[-1][1]]), strip(text[mine[-1][1]:end])
        window = lead + " " + tail
        for part, neighbour in ((lead, before[-1:] if same_sentence else []), (tail, after[:1])):
            near = {kinds.get(owner(sp[2])) for sp in neighbour} | {kind}
            allowed = [CUES["cues"][k] for k in near if k in CUES["cues"]]
            for other, cue in CUES["cues"].items():
                if other in near:
                    continue
                m = next((m for m in re.finditer(rf"\b(?:{cue})", part)
                          if not any(re.search(rf"\b(?:{a})", m.group(0)) for a in allowed)), None)
                if m:
                    problems.append(f"'{m.group(0)}' is wording for {other}, but [{mine[0][2]}] is {kind}")
        if kind in CUES["required"] and not re.search(rf"\b(?:{CUES['cues'][kind]})", window):
            problems.append(f"the sentence with [{mine[0][2]}] never says what happened ({kind})")
    bare = re.sub(r"\[[^\[\]]*\]", " ", text).lower()
    pron = re.search(r"pron=(\w+)", head)
    wrong = pron and re.search(rf"\b({CUES['pronouns'].get(pron.group(1), 'zzz')})\b", bare)
    if wrong:
        problems.append(f"'{wrong.group(1)}' does not fit pron={pron.group(1)}")
    if MODEL_WORDS:
        made_up = [w for w in re.findall(r"[a-z]+(?:'[a-z]+)?", bare) if w not in MODEL_WORDS]
        if made_up:
            problems.append(f"not a word from the training text: {', '.join(sorted(set(made_up))[:4])}")
    if re.search(r"\b(\w{4,})[ ,]+\1\b", bare):
        problems.append("a word is repeated")
    return problems


def model_groups(items, size=None):
    """Cut plan items into the groups the model words at a time. A worked-out
    sentence ('that is two thirds of...') stays with the fact before it."""
    size, groups = size or MODEL["max_items"], []
    for it in items:
        if groups and (len(groups[-1]) < size or it.get("attach")) and len(groups[-1]) < 8:
            groups[-1].append(it)
        else:
            groups.append([it])
    return groups


def model_program():
    """Full path of the model program if it is a file (run, or run.exe on Windows).
    None for a program found on the PATH, such as python."""
    path = os.path.normpath(os.path.join(HERE, MODEL["command"][0]))
    return next((c for c in (path, path + ".exe") if os.path.isfile(c)), None)


def run_model(plan):
    """Ask the model program for a paragraph. None if it cannot be run."""
    command = [part.replace("{prompt}", plan + " =>") for part in MODEL["command"]]
    command[0] = model_program() or command[0]
    try:
        out = subprocess.run(command, cwd=HERE, capture_output=True, text=True,
                             timeout=MODEL["timeout_seconds"]).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    text = out.split("=>", 1)[1] if "=>" in out else out
    return text.strip().split("\n")[0].strip()


def model_words(items, subj, tone, opening):
    """One paragraph from the model for these plan items, checked and filled.
    None means: use the templates."""
    plan, slots = plan_line(items, subj, tone, opening)
    for _ in range(MODEL["tries"]):
        text = run_model(plan)
        if text is None:
            return None
        if not check_wording(plan, text):
            return finish(text, slots)
    return None


def render(items, subj, tone, opening=True):
    """Word plan items. With the model on, it writes each group of sentences
    and the templates step in for any group that fails the check."""
    if not (MODEL["on"] and subj and items):
        return render_templates(items, subj, tone, opening)
    out = []
    for n, group in enumerate(model_groups(items)):
        first = opening and n == 0
        text = model_words(group, subj, tone, first)
        STATE["wording"].append("model" if text else "template")
        if text:
            for it in group:
                told(subj).add(item_key(it))
        out.append(text or render_templates(group, subj, tone, first))
    return " ".join(x for x in out if x)


def render_templates(items, subj, tone, opening=True):
    """Word a list of plan items as one flowing answer: the name first,
    a pronoun afterwards, and now and then a connective."""
    pron = subj.get("pronoun", "it" if subj["num"] == "sg" else "they") if subj else None
    out = []
    for i, it in enumerate(items):
        want_pron = pron if (subj and not (opening and i == 0)) else None
        if "text" in it:
            lead = it["text"].startswith("[SUBJECT] ") and it["text"].count("[SUBJECT]") == 1
            used = bool(want_pron and lead)
            s = finish(it["text"], {"SUBJECT": pron if used else subj["name"]})
        else:
            need = list(it.get("need", ()))
            if "SUBJECT" in it["slots"] and not it.get("free"):
                need.append("SUBJECT")
            t, used = choose(it["tags"], it["slots"], tone, want_pron, need)
            if not t:
                continue
            s = finish(t, dict(it["slots"], SUBJECT=pron) if used else it["slots"])
        if subj:
            told(subj).add(item_key(it))
        conn = random.choice(PLANS["connectives"].get(it["link"], [""])) if i >= 2 else ""
        if conn:
            keep = not used and s.split()[0] not in ("The", "A", "An", "That", "For", "This")
            s = conn + (s if keep else s[0].lower() + s[1:])
        out.append(s)
    return " ".join(out)


def plan_answer(req, tone, debug):
    skill = req["skill"]
    if skill == "compare_detail":
        a, b = req["subjects"]
        items = []
        for s in (a, b):
            tags, slots = lookup({"skill": "who", "class": "person", "subject": s})
            if tags["skill"] != "unknown":
                items.append({"tags": tags, "slots": slots, "link": "opening", "attach": False})
        for name in a.get("props", {}):
            if comparable(a, b, name):
                bigger, smaller = PROP_WORDS.get(name, ("greater", "smaller"))
                tags, slots = lookup({"skill": "compare", "subjects": [a, b],
                                      "rule": [name, bigger, smaller, True]})
                items.append({"tags": tags, "slots": slots, "link": "same", "attach": False})
        if debug:
            print(f"    [plan: {[it['tags']['skill'] + '/' + it['tags']['class'] for it in items]}]")
        return render(items, None, tone) or None
    if skill == "ratio":
        a, b = req["subjects"]
        first = lookup({"skill": "property", "name": req["name"], "asked": req["name"],
                        "subject": a, "others": []})
        second = ratio_item(a, req["name"], b)
        if first[0]["skill"] == "unknown" or not second:
            return None
        items = [{"tags": first[0], "slots": first[1], "link": "opening", "attach": False},
                 {"tags": second[0], "slots": second[1], "link": "same", "attach": True}]
        return render(items, None, tone)
    if skill == "relative":  # 'is it big' and the topic wrote no verdict: the fact, and a comparison to judge by
        subj = req["subject"]
        name = own_fact(subj, req["classes"], strict=True)
        if not name:
            return None
        tags, slots = lookup({"skill": "property", "name": name, "asked": name,
                              "subject": subj, "others": []})
        ready = worded_text(subj, tags, slots)
        items = [{"text": ready, "link": "opening", "attach": False} if ready else
                 {"tags": tags, "slots": slots, "link": "opening", "attach": False}]
        extra = ratio_item(subj, name, BY_NAME.get(subj.get("compare_to")))
        if extra:
            items.append({"tags": extra[0], "slots": extra[1], "link": "same", "attach": True})
        STATE["expect"] = {"subject": subj, "name": name}  # the user may name a comparison
        STATE["compared"] = []
        if subj["props"][name].get("unit"):
            STATE["measure"] = (subj, name)
        return render(items, subj, tone)
    if skill == "relative_compare":  # the user named what to compare with
        a, b = req["subjects"]
        name = req["name"]
        pair = comparable(a, b, name)
        if not pair:
            return None
        bigger, smaller = PROP_WORDS.get(name, ("greater", "smaller"))
        a_wins = pair[0]["value"] >= pair[1]["value"]
        earlier = [c for c in STATE["compared"] if c["a"] is a and c["name"] == name]
        STATE["compared"].append({"a": a, "name": name, "b": b, "a_wins": a_wins})
        if not earlier:  # first comparison: state it in full, with a ratio
            first = lookup({"skill": "compare", "subjects": [a, b],
                            "rule": [name, bigger, smaller, a_wins]})
            items = [{"tags": first[0], "slots": first[1], "link": "opening", "attach": False}]
            extra = ratio_item(a, name, b)
            if extra:
                items.append({"tags": extra[0], "slots": extra[1], "link": "same", "attach": True})
            return render(items, None, tone)
        # asked again with another thing: say how it lines up with the answer before
        word = smaller if a_wins else bigger  # how b stands against a
        same = earlier[-1]["a_wins"] == a_wins
        items = [{"tags": {"skill": "discourse", "class": "also" if same else "but",
                           "num": b["num"]},
                  "slots": {"SUBJECT": a["name"], "SUBJECT_2": b["name"], "COMPARATIVE": word,
                            "VALUE_2": number(pair[1]["value"]), "UNIT": pair[1]["unit"]},
                  "link": "opening", "attach": False, "free": True}]
        kind = b.get("kind")
        peers = [x for x in FACTS["subjects"]
                 if x.get("kind") == kind and x is not a and comparable(a, x, name)]
        told = [c for c in earlier if c.get("pattern") == kind]
        if kind in KINDS and len(peers) >= 2 and not told:  # notice a pattern across the kind
            agree = sum((comparable(a, x, name)[0]["value"] >= comparable(a, x, name)[1]["value"])
                        == a_wins for x in peers)
            cls = "pattern_all" if agree == len(peers) else \
                "pattern_most" if agree / len(peers) >= 0.6 else None
            if cls:
                STATE["compared"][-1]["pattern"] = kind
                items.append({"tags": {"skill": "discourse", "class": cls},
                              "slots": {"SUBJECT": a["name"], "KIND": kind,
                                        "KINDS": KINDS[kind], "COMPARATIVE": word},
                              "link": "same", "attach": True, "free": True})
        return render(items, None, tone)
    if skill == "about":
        subj = req["subject"]
        now, later = take(build_plan(subj, req["audience"], req.get("recipe")),
                          PLANS["lengths"][req["length"]])
        STATE["plan"] = {"subject": subj, "pending": later}
        opening = True
    else:  # more
        plan = STATE["plan"]
        if not plan and STATE["last"]:
            plan = {"subject": STATE["last"], "pending": untold(STATE["last"], req["audience"])}
        if not plan:
            return None
        subj = plan["subject"]
        now, later = take(plan["pending"], PLANS["lengths"]["more"])
        STATE["plan"] = {"subject": subj, "pending": later}
        opening = False
        if not now:
            t, _ = choose({"skill": "plan", "class": "done"}, {"SUBJECT": subj["name"]}, tone)
            return finish(t, {"SUBJECT": subj["name"]})
    if debug:
        steps = [it["tags"]["skill"] + "/" + it["tags"]["class"] if "tags" in it else "unit"
                 for it in now]
        print(f"    [plan: {steps}, {len(STATE['plan']['pending'])} left for 'more']")
    text = render(now, subj, tone, opening) or None
    if debug and STATE["wording"]:
        print(f"    [wording: {', '.join(STATE['wording'])}]")
    return text


# --------------------------------------------------------------- 4 and 5. word
def to_past(template):
    """Re-tense a present-tense template with the verb table. Slots are skipped."""
    parts = re.split(r"(\[[A-Z_0-9]+\])", template)
    for i, part in enumerate(parts):
        if part.startswith("["):
            continue
        for a, b in RULES["past_phrases"].items():
            part = re.sub(rf"\b{re.escape(a)}\b", b, part)

        def swap(m):
            new = RULES["past_forms"].get(m.group().lower())
            if not new:
                return m.group()
            return new[0].upper() + new[1:] if m.group()[0].isupper() else new
        parts[i] = re.sub(r"[A-Za-z']+", swap, part)
    return "".join(parts)


def choose(tags, slots, tone, pronoun=None, need=()):
    """Pick a template for these tags. Returns (template, pronoun_used).
    'need' lists slots the sentence must contain. When the wanted tone has
    nothing suitable, the neutral tone is used instead."""
    past = tags.get("_tense") == "past" and tags["skill"] in RULES["past_skills"]

    def pool(t):
        key = frozenset(f"{k}={v}" for k, v in dict(tags, tone=t).items()
                        if not k.startswith("_"))
        found = [out for out in TEMPLATES.get(key, [])
                 if set(re.findall(r"\[([A-Z_0-9]+)\]", out)) <= set(slots)]
        if past:
            found = [x for x in found if not any(k in x for k in RULES["past_skip"])] or found
        return found

    def needing(found):
        return [x for x in found if all(f"[{n}]" in x for n in need)]

    def leads(found):  # the subject opens the sentence, so a pronoun can stand in
        return [x for x in found if x.startswith("[SUBJECT] ") and x.count("[SUBJECT]") == 1
                and not x.startswith("[SUBJECT] and ")]

    cands = needing(pool(tone)) or needing(pool("neutral")) or pool(tone) or pool("neutral")
    used = False
    if pronoun:
        lead = leads(cands) or leads(needing(pool("neutral")))
        if lead:
            cands, used = lead, True
    if not cands:
        return None, False
    t = random.choice(cands)
    return (to_past(t) if past else t), used


UNITS = json.loads(load("units.json"))["units"]
UNIT_NAME = {s.lower(): u for u, d in UNITS.items() for s in [u] + d["same"]}
UNIT_MODE = {"imperial": PERSONA.get("units") == "imperial"}  # /unit metric | imperial, or 'units:' in i.am


NUM = r"((?:minus |-)?\d[\d,]*(?:\.\d+)?)"
# written units the device will convert by itself; one-letter units other than 'm' are too easy to mistake
UNIT_WORDS = "|".join(re.escape(u) for u in sorted(UNIT_NAME, key=len, reverse=True)
                      if len(u) > 1 or u == "m")


def unit_key(unit):
    """The one name of a unit however it was written: 'square km' and 'km2' are the same."""
    return UNIT_NAME.get((unit or "").strip().lower(), unit)


def unit_asked(phrase):
    """The unit a user typed, however it was spelled: 'square kilomateres' ->
    ('area', False). Returns (kind, imperial) or None."""
    names = {}
    for key, spec in UNITS.items():
        for n in [key, spec["show"], *spec.get("same", [])]:
            names.setdefault(n.lower(), (spec["kind"], False))
        for n in [spec["to"], spec["one"], *spec.get("heard", [])]:
            names.setdefault(n.lower(), (spec["kind"], True))
    words = phrase.split()
    for size in (3, 2, 1):
        said = " ".join(words[-size:])
        if len(words) >= size and said in names:
            return names[said]
    for size in (3, 2, 1):  # a typing slip: the closest unit name of the same length in words
        said = " ".join(words[-size:])
        if len(words) < size or len(said) < 4:
            continue
        close = difflib.get_close_matches(said, [n for n in names if n.count(" ") == size - 1
                                                 and len(n) > 3], n=1, cutoff=0.8)
        if close:
            return names[close[0]]
    return None


CONVERT = re.compile(
    r"^(?:(?:and|so|ok|okay|but|wow|hm+) )*(?:"
    r"how many (?P<a>[a-z ]+?) (?:is|are|s) (?:that|it|this)"
    r"|(?:(?:how (?:much|many|big|long|far|high|tall|large) |what )?(?:is |s |are |would )?(?:that|it|this) (?:be )?"
    r"|convert (?:that|it|this) |what about |how about )?(?:in|to|into) (?P<b>[a-z ]+)"
    r")$")


def convert_request(said):
    """'and in square miles', 'what is that in feet', 'how many miles is that':
    the last measurement again, in the unit asked for. When the unit measures
    something else ('in square kilometers' after a length), the thing's own fact
    of that kind is given. Returns the answer text, or None when this is not one."""
    last = STATE.get("measure")
    if STATE.get("last") and (not last or last[0] is not STATE["last"]):
        last = (STATE["last"], None)  # the talk has moved on to another thing
    m = CONVERT.match(said.replace("whats", "what s").replace("what's", "what s"))
    if not last or not m:
        return None
    asked = unit_asked(m.group("a") or m.group("b"))
    if not asked:
        return None
    subj, name = last  # no number said yet: the thing's own fact of that kind
    kind, imperial = asked
    props = subj.get("props", {})

    def kind_of(n):
        return UNITS.get(unit_key(props[n].get("unit")), {}).get("kind")
    same = name is not None and kind_of(name) == kind
    if not same:
        # the thing's own measurement of that kind ('area', 'height'), never a part's ('coastline')
        name = next((n for n in props if kind_of(n) == kind and n == props[n]["class"]), None)
        if not name:
            return None
    was = UNIT_MODE["imperial"]
    UNIT_MODE["imperial"] = imperial
    try:
        p = props[name]
        if same:  # just the number again: 'That is about 4,545 miles.'
            amount, unit = measure(p["value"], p["unit"])
            slots = {"VALUE": f"{amount} {unit}"}
            tags = {"skill": "derive", "class": "convert", "approx": "yes" if p.get("approx") else "no"}
            text = finish(choose(tags, slots, "neutral")[0], slots)
        else:
            tags, slots = lookup({"skill": "property", "name": name, "asked": name,
                                  "subject": subj, "others": []})
            ready = worded_text(subj, tags, slots)
            text = measures(finish(ready or choose(tags, slots, "neutral")[0],
                                   dict(slots, SUBJECT=subj["name"])))
            STATE["measure"] = (subj, name)
    finally:
        UNIT_MODE["imperial"] = was
    STATE["last"] = subj
    return text


def figures(text):
    """How exact a written number is: 43000 -> 2, 170.86 -> 5, 8750 -> 3."""
    digits = re.sub(r"[^0-9.]", "", text)
    if "." in digits:
        return max(2, len(digits.replace(".", "").lstrip("0")))
    return max(2, len(digits.rstrip("0").lstrip("0")))


def measure(amount, unit):
    """One measurement as (number text, unit text) in the chosen system. 'amount'
    is the number as written (text or number), stored in metric. The imperial
    number is rounded to be as exact as the metric one was written."""
    key = unit_key(unit)
    spec = UNITS.get(key)
    written = amount if isinstance(amount, str) else repr(amount)
    try:
        value = float(written.replace(",", ""))
    except ValueError:
        return str(amount), unit
    plain = number(int(value) if value == int(value) and "." not in written else value)
    if not spec:
        return plain, unit
    if not UNIT_MODE["imperial"]:
        return plain, spec["show"]
    turned = value * spec["factor"] + spec.get("offset", 0)
    if "offset" in spec:  # a temperature: as many decimals as it was written with
        places = len(written.split(".")[1]) if "." in written else 0
        turned = round(turned, places)
    elif turned:
        sig = figures(written)
        turned = round(turned, sig - 1 - math.floor(math.log10(abs(turned))))
    turned = int(turned) if turned == int(turned) else turned
    return number(turned), spec["one"] if turned == 1 else spec["to"]


def measures(text):
    """Every marked measurement in a finished answer, written out:
    '{43000 km2}' -> '43,000 square kilometers' or '17,000 square miles'."""
    def one(m):
        amount, unit = measure(m.group(1), m.group(2).strip())
        return f"{amount} {unit}".strip()
    text = re.sub(r"\{\s*(-?\d[\d.,]*)\s+([^{}|]+?)\s*\}", one, text)
    if not UNIT_MODE["imperial"]:
        return text  # metric text is printed just as the topic wrote it

    # imperial: also catch measurements a topic wrote out without marking them
    def turn(num, unit):
        amount, shown = measure(num.replace("minus ", "-"), unit)
        return (amount.replace("-", "minus ", 1) if num.startswith("minus") else amount), shown

    def pair(m):  # '16 to 32 km', 'between 80 and 140 km'
        if m.group(4) == "M":
            return m.group(0)  # '5 M' is millions, not meters
        a, _ = turn(m.group(1), m.group(4))
        b, shown = turn(m.group(3), m.group(4))
        return f"{a}{m.group(2)}{b} {shown}"

    def single(m):
        if m.group(2) == "M":
            return m.group(0)
        amount, shown = turn(m.group(1), m.group(2))
        return f"{amount} {shown}"
    text = re.sub(rf"(?<![\w.,]){NUM}( to | and | or |\u2013|-){NUM}\s?({UNIT_WORDS})(?![\w/])", pair, text,
                  flags=re.I)
    return re.sub(rf"(?<![\w.,]){NUM}\s?({UNIT_WORDS})(?![\w/])", single, text, flags=re.I)


def finish(sentence, slots):
    if slots.get("UNIT") and (slots["UNIT"].lower() in UNIT_NAME):
        slots = dict(slots)  # the stored fact stays metric; only what is said changes
        unit = slots["UNIT"]
        for name in ("VALUE", "VALUE_2"):
            if name in slots:
                slots[name], slots["UNIT"] = measure(slots[name], unit)
    for name, value in slots.items():
        sentence = sentence.replace(f"[{name}]", value)
    sentence = re.sub(r"\b([Aa]) (?=[aeiouAEIOU])", r"\1n ", sentence)
    sentence = re.sub(r"\s+([.,!?])", r"\1", sentence)  # an empty unit leaves a gap
    return re.sub(r"(^|[.!?] )([a-z])", lambda m: m.group(1) + m.group(2).upper(), sentence)


# ---------------------------------------------------------- tone and conversation
FACT_SKILLS = set(MODS["openers"]["applies_to_skills"])
GREETINGS = phrase_list(RULES["greetings"])


def read_tone(raw, manual=None):
    """Judge the mood of a prompt and decide how to answer it (tone.json)."""
    padded = " " + " ".join(re.sub(r"[^a-z0-9' ]", " ", raw.lower()).split()) + " "
    asks = any(f" {p} " in padded for p in TONE["request_words"])
    if manual:
        return {"register": "set by hand", "tone": manual, "opener": "request", "extra": 0,
                "has_request": asks}
    score = {name: sum(f" {w} " in padded for w in words)
             for name, words in TONE["signals"].items()}
    for name, mark in TONE["marks"].items():
        score[name] += raw.count(mark)
    words = [t.lower() for t in tokens(raw)[0]]
    if raw.strip() and raw == raw.lower() and raw.strip()[-1] not in ".?!" and len(words) > 1:
        score["casual"] += 1  # all lower case, no full stop: typed in a hurry
    name = next((n for n in ("annoyed", "excited", "polite") if score[n]), None)
    if not name and len(words) <= TONE["terse_max_words"] and not (
            set(words) & set(GRAMMAR["question_words"] + GRAMMAR["auxiliaries"])):
        name = "terse"  # keywords only: 'moon size'
    name = name or next((n for n in ("casual", "curious") if score[n]), "plain")
    return dict(TONE["registers"][name], register=name, has_request=asks)


def say(cls, tone, slots=None):
    slots = slots or {}
    template, _ = choose({"skill": "smalltalk", "class": cls}, slots, tone)
    return finish(template, slots)


def reaction_reply(cls, tone):
    """Pick a reply to a reaction from reactions.json, fitted to what was just said:
    a serious subject first, then the kind of fact, then the kind of thing."""
    subj, fact = STATE["last"], STATE["last_class"]
    loss = bool(subj) and fact in REACT["loss_facts"]
    serious = loss or bool(subj) and (subj.get("mood") == "serious"
                                      or subj.get("kind") in REACT["serious_kinds"])
    pool = []
    own = (subj or {}).get("react", {}).get(cls)
    if own and not loss and random.random() < 0.7:
        pool = own  # the topic file wrote replies for this very thing
    elif serious:
        pool = REACT["loss" if loss else "serious"].get(cls, [])
    elif tone in ("neutral", "friendly") and random.random() < REACT["specific_rate"]:
        pool = REACT["by_fact"].get(fact, {}).get(cls, []) \
            or REACT["by_kind"].get((subj or {}).get("kind"), {}).get(cls, [])
    pool = pool or REACT["general"].get(cls, {}).get(tone) or REACT["general"][cls]["neutral"]
    fresh = [r for r in pool if r not in STATE["said"]] or pool  # do not repeat a recent one
    reply = random.choice(fresh)
    STATE["said"] = (STATE["said"] + [reply])[-REACT["remember"]:]
    return reply, serious


def small_talk(req, tone, debug):
    """Conversation that is not a question about a topic."""
    cls = req["class"]
    if cls == "greet":
        STATE["greeted"] = True
    if cls == "callme":
        STATE["user"] = req["username"]
        return say("callme", tone, {"USERNAME": STATE["user"]})
    if cls == "myname":
        return say("myname", tone, {"USERNAME": STATE["user"]}) if STATE["user"] \
            else say("noname", tone)
    if cls == "repeat":
        STATE["keep_last"] = True
        return say("repeat", tone) + " " + STATE["last_answer"] if STATE["last_answer"] \
            else say("norepeat", tone)
    if cls == "recap":
        return say("recap", tone, {"SUBJECT": STATE["last"]["name"]}) if STATE["last"] \
            else say("norecap", tone)
    if cls == "time":
        now = datetime.datetime.now()
        return say("time", tone, {"VALUE": f"{now:%H:%M} on {now:%A} {now.day} {now:%B %Y}"})
    if cls == "random":
        spare = [(x, u) for x in FACTS["subjects"] for u in x.get("units", [])
                 if u["text"] not in told(x)]
        if not spare:
            return say("nofact", tone)
        here = [(x, u) for x, u in spare if x is STATE["last"]]  # 'something interesting' about what we are on
        subj, unit = random.choice(here or spare)
        told(subj).add(unit["text"])
        STATE["last"] = subj
        return say("factlead", tone) + " " + finish(unit["text"], {"SUBJECT": subj["name"]})
    if cls == "react":
        cls = "approve"
    if cls in REACT["general"]:
        subj = STATE["last"]
        if not STATE["last_answer"]:
            return say("unsure", tone)  # nothing has been said to react to
        reply, serious = reaction_reply(cls, tone)
        if serious or cls not in ("approve", "surprise") or "?" in reply:
            return reply  # no cheerful add-ons, and no second question
        spare = [u for u in (subj or {}).get("units", []) if u["text"] not in told(subj)]
        if cls != "doubt" and spare and random.random() < TONE["another_rate"]:
            told(subj).add(spare[0]["text"])  # keep the talk going with one more thing
            return reply + " " + say("another", tone) + " " + finish(
                spare[0]["text"], {"SUBJECT": subj["name"]})
        if cls != "doubt" and subj and untold(subj) and STATE.get("offered") is not subj:
            STATE["offer"] = STATE["offered"] = subj  # offer once, not after every reaction
            offers = [o for o in TONE["offers"][tone] if o] or TONE["offers"]["neutral"]
            return reply + " " + random.choice(offers).replace("[SUBJECT]", subj["name"])
        return reply
    if cls == "yes" and isinstance(STATE["offer"], dict) and "lookup" in STATE["offer"]:
        wanted, STATE["offer"] = STATE["offer"]["lookup"], None  # agreed to an online lookup
        if isinstance(wanted, str):
            wanted = {"req": {"skill": "unknown", "class": "topic", "topic": wanted, "classes": None}}
        lead = choose({"skill": "lookup", "class": "found"}, {}, tone)[0] + " "
        missing = finish(choose({"skill": "unknown", "class": "not_found"}, {}, tone)[0], {})
        if "compare" in wanted:  # fetch the other thing, then answer the question as asked
            got = learn({"skill": "unknown", "class": "topic", "topic": wanted["compare"],
                         "classes": wanted["classes"]}, tone)
            if not got:
                return missing
            if got[0]["skill"] != "property":  # it knows what the thing is now, but not the number
                said = {"TOPIC": got[0]["subject"]["name"]}
                return finish(choose({"skill": "unknown", "class": "no_compare"}, said, tone)[0], said)
            STATE["last"] = BY_ID.get(wanted.get("subject")) or STATE["last"]  # 'it' is still the first thing
            was, ONLINE["on"] = ONLINE["on"], False  # one lookup per question
            try:
                again = answer_one(wanted["raw"], read_tone(wanted["raw"], tone), debug, False)
            finally:
                ONLINE["on"] = was
            return offer_memory(lead + again, tone)
        found = learn(wanted["req"], tone)
        if not found:
            return missing
        if found[1]:
            return offer_memory(lead + found[1], tone)
        tags, slots = lookup(found[0])
        return offer_memory(lead + finish(choose(tags, slots, tone)[0], slots), tone)
    if cls in ("yes", "no") and isinstance(STATE["offer"], dict) and "memorize" in STATE["offer"]:
        paths, STATE["offer"] = STATE["offer"]["memorize"], None
        if cls == "no":
            return choose({"skill": "lookup", "class": "memorize_no"}, {}, tone)[0]
        STATE["offer"] = {"name_for": paths}  # the next message is the name
        return choose({"skill": "lookup", "class": "memorize_name"}, {}, "neutral" if tone == "brief" else tone)[0]
    if cls == "yes" and STATE["offer"]:  # accepting an offer to hear more
        subj, STATE["offer"] = STATE["offer"], None
        if not STATE["plan"] or STATE["plan"]["subject"] is not subj:
            STATE["plan"] = {"subject": subj, "pending": untold(subj)}
        return plan_answer({"skill": "more", "audience": "general", "length": "medium"}, tone, debug)
    if cls == "no":
        STATE["offer"] = None
    if cls == "gender" or (cls == "age" and PERSONA_MENU["age"][PERSONA["age"]]):
        return random.choice(PERSONA_MENU[cls][PERSONA[cls]])  # who the device is: i.am
    if cls == "joke" and not PERSONA["jokes"]:
        return random.choice(PERSONA_MENU["no_jokes"])
    return say(cls, tone, {"NAME": PERSONA["name"]})


def also(sentence, short):
    """'It is the southernmost...' -> 'It is also the southernmost...': the plainest
    way to add a second fact. None when the sentence does not start that simply."""
    words = sentence.split()
    if len(words) < 4 or words[0] not in ("It", "They", "He", "She"):
        return None
    if words[1] in ("is", "are", "was", "were", "has", "have", "had", "can", "will"):
        if short and words[1] in ("is", "are") and words[2] not in ("not", "no"):
            head = words[0] + ("'s" if words[1] == "is" else "'re")
            return " ".join([head, "also"] + words[2:])
        if words[2] in ("not", "no", "never", "also", "only"):
            return None
        done = words[2] == "been" or words[2].endswith("ed") or words[2] in (
            "kept", "given", "grown", "become", "held", "won", "lost", "made", "taken", "seen", "had")
        if words[1] in ("has", "have", "had") and not done:
            return " ".join([words[0], "also"] + words[1:])  # 'It also has its capital ...'
        return " ".join(words[:2] + ["also"] + words[2:])
    if words[1].endswith("ly") or words[1] in ("also", "never", "no", "not", "only", "still"):
        return None
    return " ".join([words[0], "also"] + words[1:])


def extra_fact(subj, reg, key=None):
    """Now and then add one related fact to a one-fact answer, or offer more.
    Best is a sentence the topic wrote to follow this very fact ('more KEY:'):
    it is about what was asked and brings its own way in. Failing that, one of
    the topic's other sentences, joined in one of several plain ways."""
    if random.random() >= reg["extra"]:
        return ""
    tone = reg["tone"]
    name = subj["name"]
    done = told(subj)
    follow = [s for s in subj.get("more", {}).get(key, []) if s not in done]
    if follow:
        pick = random.choice(follow)
        done.add(pick)
        return " " + finish(pick, {"SUBJECT": name})
    trivia = {u["text"] for u in subj.get("units", [])}  # the topic's own extra sentences
    spare = [it for it in untold(subj) if it.get("text") in trivia]  # not the definition, not a bare number
    if not spare:
        return ""
    sentence = render([spare[0]], subj, tone, opening=False)
    ways = TONE["extra_ways"].get(tone, TONE["extra_ways"]["neutral"])
    way = random.choices(list(ways), weights=list(ways.values()))[0]
    joined = also(sentence, tone == "friendly") if way == "also" else None
    if joined:
        out = " " + joined
    elif way == "lead" and TONE["extra_leads"].get(tone):
        lead = random.choice([x for x in TONE["extra_leads"][tone] if x != STATE.get("last_lead")]
                             or TONE["extra_leads"][tone])
        STATE["last_lead"] = lead
        lead = lead.replace("[SUBJECT]", name)
        if sentence.split()[0] in ("It", "They", "She", "He", "The", "A", "An", "That"):
            sentence = sentence[0].lower() + sentence[1:]
        out = " " + lead + sentence
    else:
        out = " " + sentence
    offers = [o for o in TONE["offers"][tone] if o]
    if len(spare) > 1 and offers and random.random() < TONE["offer_rate"]:
        out += " " + random.choice(offers).replace("[SUBJECT]", name)
        STATE["offer"] = subj
    return out


# ------------------------------------------------------- looking things up online
def wd_get(**params):
    """One request to Wikidata. Any failure simply means 'nothing found'."""
    if not ONLINE["on"]:
        return None
    url = LOOKUP["endpoint"] + "?" + urllib.parse.urlencode(dict(params, format="json"))
    try:
        request = urllib.request.Request(url, headers={"User-Agent": LOOKUP["user_agent"]})
        with urllib.request.urlopen(request, timeout=LOOKUP["timeout_seconds"]) as reply:
            return json.loads(reply.read().decode("utf-8"))
    except Exception:
        return None


def wd_find(name):
    data = wd_get(action="wbsearchentities", language="en", limit=1,
                  search=re.sub(r"^the ", "", name, flags=re.I))
    hits = (data or {}).get("search") or []
    return hits[0] if hits else None


def wd_label(qid):
    data = wd_get(action="wbgetentities", ids=qid, props="labels", languages="en") or {}
    return data.get("entities", {}).get(qid, {}).get("labels", {}).get("en", {}).get("value")


def plural_unit(label, amount):
    if not label or amount == 1:
        return label or ""
    head, sep, tail = label.partition(" per ")
    words = head.split()
    i = 0 if words[0] == "degree" else len(words) - 1
    if not words[i].endswith("s"):
        words[i] += "s"
    return " ".join(words) + sep + tail


def wd_fact(qid, pids):
    """The first of these properties that the item has, as (fact name, fact)."""
    for pid in pids:
        data = wd_get(action="wbgetclaims", entity=qid, property=pid) or {}
        claims = [c for c in data.get("claims", {}).get(pid, [])
                  if c.get("mainsnak", {}).get("snaktype") == "value"]
        claims.sort(key=lambda c: c.get("rank") != "preferred")
        if not claims:
            continue
        value = claims[0]["mainsnak"]["datavalue"]
        label, cls = LOOKUP["properties"][pid]
        if value["type"] == "quantity":
            digits = value["value"]["amount"].lstrip("+")
            amount = int(digits) if re.fullmatch(r"-?\d+", digits) else round(float(digits), 2)
            unit = value["value"].get("unit", "1")
            unit = "" if unit == "1" else wd_label(unit.rsplit("/", 1)[-1])
            unit = LOOKUP["units"].get(unit) or plural_unit(unit, amount)
            return label, {"class": cls, "value": amount, "unit": unit, "approx": False}
        if value["type"] == "wikibase-entityid":
            named = wd_label(value["value"]["id"])
            if named:
                return label, {"class": "generic", "value": named}
    return None


def with_article(description):
    """Wikidata descriptions carry no article: 'volcano in Japan' -> 'a volcano in Japan'."""
    first = description.split()[0].lower()
    if first in ("a", "an", "the", "one"):
        return description
    if first in LOOKUP["the_words"] or first.endswith("est"):
        return "the " + description
    return ("an " if first[0] in "aeiou" else "a ") + description


def save_learned(entity_id, lines, qid):
    """Write what was found to its own file, lookups/<id>.topic. It is read for
    the rest of this conversation; memorize() moves it into the knowledge folder."""
    folder = os.path.join(os.path.dirname(KNOWLEDGE), "lookups")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, entity_id + ".topic")
    fresh = not os.path.exists(path)
    with open(path, "a", encoding="utf-8") as f:
        if fresh:
            f.write(f"topic: {entity_id}\nversion: 1\n"
                    "about: Looked up on Wikidata while answering. Kept only if memorized.\n")
        f.write(f"\n[entity {entity_id}]\n# from Wikidata {qid}, fetched {datetime.date.today()}\n"
                + "\n".join(lines) + "\n")
    if path not in SESSION_FILES:
        SESSION_FILES.append(path)
    STATE.setdefault("fresh_lookups", [])
    if path not in STATE["fresh_lookups"]:
        STATE["fresh_lookups"].append(path)


def memorize(paths, name):
    """Move looked-up files into knowledge/<name>.knowledge/, each named
    <name>_<id>.topic. Returns the folder name, or None when the name has no letters."""
    slug = re.sub(r"[^a-z0-9]+", "_", listen_form(name)).strip("_")
    if not slug:
        return None
    folder = os.path.join(KNOWLEDGE, slug + ".knowledge")
    os.makedirs(folder, exist_ok=True)
    for path in paths:
        if not os.path.exists(path):
            continue
        stem = os.path.basename(path)[:-6]
        stem = stem if stem.startswith(slug + "_") else f"{slug}_{stem}"
        text = open(path, encoding="utf-8").read()
        dest = os.path.join(folder, stem + ".topic")
        if os.path.exists(dest):  # more about something memorized before: add the new lines
            with open(dest, "a", encoding="utf-8") as f:
                f.write("\n" + text.split("\n\n", 1)[-1])
        else:
            text = re.sub(r"^topic: .*$", f"topic: {stem}", text, count=1, flags=re.M)
            text = text.replace("Kept only if memorized.", "Memorized at the user's request.")
            with open(dest, "w", encoding="utf-8") as f:
                f.write(text)
        os.remove(path)
        if path in SESSION_FILES:
            SESSION_FILES.remove(path)
    reindex()
    return slug


def offer_memory(text, tone):
    """After an answer that came from a lookup: ask whether to keep it."""
    fresh = STATE.get("fresh_lookups") or []
    if not fresh:
        return text
    STATE["fresh_lookups"] = []
    STATE["offer"] = {"memorize": fresh}
    asking = "neutral" if tone == "brief" else tone
    return text + " " + choose({"skill": "lookup", "class": "memorize_ask"}, {}, asking)[0]


def fact_line(name, fact):
    if fact["class"] == "generic":
        return f"fact {name}: generic | {fact['value']}"
    return f"fact {name}: {fact['class']} | {fact['value']} | {fact.get('unit', '')} | exact"


def lookup_plan(req, raw):
    """What the network could be asked for this gap, or None when a lookup
    would only disappoint. Wikidata knows what a thing is and a fixed set of
    its measurements; it cannot answer free questions."""
    subj = req.get("subject")
    if req["skill"] == "unknown" and req.get("class") == "topic":
        return {"req": req}
    if req["skill"] == "property" and subj:
        known = req.get("name") in LOOKUP["names"] or any(
            LOOKUP["classes"].get(c) for c in req.get("classes", []))
        return {"req": req} if known else None
    words = [t.lower() for t in tokens(raw)[0]]
    word = next((w for w in words if w in RULES["compare_words"]), None)
    if subj and word and "than" in words:  # 'is denmark bigger than the netherlands'
        other = " ".join(w for w in words[words.index("than") + 1:] if w not in ("the", "a", "an"))
        if not other or len(other.split()) > 4 or any(
                f" {a} " in f" {other} " for a, _ in ALIASES):
            return None
        wanted = RULES["compare_classes"].get(RULES["compare_words"][word][0], [])
        have = {f["class"] for f in subj.get("props", {}).values()}
        classes = [c for c in wanted if c in have and LOOKUP["classes"].get(c)] or \
            [c for c in wanted if LOOKUP["classes"].get(c)]
        return {"compare": other, "classes": classes, "raw": raw, "subject": subj["id"]} if classes else None
    return None


def learn(req, tone):
    """Try to fill a gap from Wikidata. Returns (new request, ready text) or None."""
    if req["skill"] == "property" and "subject" in req:
        subj = req["subject"]
        pids = [LOOKUP["names"][req["name"]]] if req.get("name") in LOOKUP["names"] else \
            [p for c in req.get("classes", []) for p in LOOKUP["classes"].get(c, [])]
        hit = wd_find(subj["name"]) if pids else None
        got = wd_fact(hit["id"], pids) if hit else None
        if not got:
            return None
        name, fact = got
        subj.setdefault("props", {})[name] = fact
        save_learned(subj["id"], [fact_line(name, fact)], hit["id"])
        return dict(req, name=name, asked=name), None
    if req["skill"] == "unknown" and req.get("class") == "topic":
        hit = wd_find(req["topic"])
        if not hit:
            return None
        label = hit.get("label") or req["topic"]
        entity_id = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")
        if re.search(r"^(United|Republic|Kingdom|Netherlands|Philippines|Bahamas|Maldives)\b|Islands$", label):
            label = "the " + label  # 'smaller than the United States'

        typed = listen_form(req["topic"])
        bare = re.sub(r"^the ", "", label.lower())
        lines = [f"name: {label}", "alias: " + " | ".join(dict.fromkeys([label.lower(), bare, typed]))]
        pids = [p for c in req.get("classes") or [] for p in LOOKUP["classes"].get(c, [])]
        got = wd_fact(hit["id"], pids) if pids else None
        if got:
            save_learned(entity_id, lines + [fact_line(*got)], hit["id"])
            reindex()
            STATE["last"] = BY_ID[entity_id]
            return {"skill": "property", "name": got[0], "asked": got[0],
                    "subject": BY_ID[entity_id], "others": []}, None
        if hit.get("description"):
            words = with_article(hit["description"].rstrip("."))
            save_learned(entity_id, lines + [f"is: {words}"], hit["id"])
            reindex()
            STATE["last"] = BY_ID[entity_id]
            return {"skill": "define", "subject": BY_ID[entity_id]}, None
    return None


# ------------------------------------------------------------------- answering
def loose_passage(raw, subj):
    """The passage of this subject's topics that shares the most telling words
    with the question; None unless at least two are shared."""
    own = {lem(w) for x in FACTS["subjects"] if set(x["topics"]) & set(subj["topics"])
           for a in x["aliases"] for w in a.split()}  # names are in every phrase: not telling
    asked = {lem(w.lower()) for w in tokens(raw)[0]} - STOP - own - set(GRAMMAR["question_words"])
    if any(len(w) >= 4 and w not in listening() and lem(w) not in listening() for w in asked):
        return None  # the question is about something the notes do not hold ('bigger than ireland')
    best, score, holders = None, 1, {}
    for ps in GEO["passages"]:
        if ps["topic"] in subj["topics"]:
            heard = {lem(w) for ph in ps["ask"] for w in ph.split()} - STOP
            for w in asked & heard:
                holders.setdefault(w, []).append(ps)
            shared = len(asked & heard)
            if shared > score:
                best, score = ps, shared
    if not best:  # one telling word, and exactly one paragraph listens for it: 'is denmark in the eu'
        lone = [found[0] for w, found in holders.items() if len(found) == 1 and len(w) > 1
                and found[0].get("of") in (None, subj["id"])]
        if len({id(x) for x in lone}) == 1:
            best = lone[0]
    return best


def named_again(said):
    """A follow-up with the name of what is being talked about put back in:
    'is it safe' -> 'is denmark safe', 'whats the currency' -> 'whats the
    currency of denmark'. Returns the fuller questions to try, best first."""
    last = STATE.get("last")
    if not last or not said or said.startswith("/") or len(said.split()) < 2:
        return []
    name = last["name"].lower()
    if any(re.search(rf"\b{re.escape(a)}\b", said) for a in last["aliases"]):
        return []
    bare = re.sub(r"^the ", "", name)
    out = []
    if re.search(r"\b(its|their)\b", said):
        out.append(re.sub(r"\b(?:the )?(its|their) (.+)$", rf"the \2 of {name}", said, count=1))
        out.append(re.sub(r"\b(its|their)\b", bare, said, count=1))
    elif re.search(r"\b(it|they|them)\b", said):
        out.append(re.sub(r"\b(it|they|them)\b", name, said, count=1))
    elif re.search(r"\bthere\b", said):
        out.append(re.sub(r"\bthere\b", f"in {name}", said, count=1))
        out.append(re.sub(r"\bthere\b", name, said, count=1))
    elif re.match(r"(what|whats|what s|which|who|whos|when|where|how|why|is|are|does|do|did|can|was|were)\b", said) \
            and not re.search(r"\b(that|this|you|your|i|my|me)\b", said):
        out += [f"{said} of {name}", f"{said} in {name}", f"{said} {name}"]
    return [q for q in out if q != said]


def named_thing(value):
    """The known thing a fact's value names, by its own name: 'Møllehøj' or 'the
    Gudenå'. Other names do not count: the language 'Danish' is not 'the Danes'."""
    def plain(s):
        return listen_form(re.sub(r"^(the|a|an) ", "", s.strip(), flags=re.I))
    heard = plain(value)
    return next((x for x in FACTS["subjects"] if heard and plain(x["name"]) == heard), None)


def judge_text(req, tone):
    """Word a topic's own verdict. After a yes/no question it opens with yes or no,
    which the topic settled by listing the word as true or not true of the thing."""
    subj, entry = req["subject"], req["entry"]
    fresh = [t for t in entry["texts"] if item_key({"text": t}) not in told(subj)] or entry["texts"]
    pick = random.choice(fresh)
    told(subj).add(item_key({"text": pick}))
    slots = {"SUBJECT": subj["name"]}
    if req["yesno"] and pick.startswith("[SUBJECT] "):
        tags, slots = confirm(subj, pick[len("[SUBJECT] "):].rstrip("."), req["ok"])
        tags["class"] = "judge"
        return finish(choose(tags, slots, tone)[0], slots)
    return finish(pick, slots)


def answer_one(raw, reg, debug, first):
    tone = reg["tone"]
    GUESS["subject"] = None
    SLIPS.clear()
    said = " ".join(t.lower() for t in tokens(raw)[0])
    m = re.match(rf"({PLANS['triggers']['accept']})\b ?(.*)", said)
    rest = m.groups()[-1] if m else ""
    if m and rest and (STATE["offer"] or STATE["last"]):
        # 'yes pls tell me something interesting' takes up an offer; without one it
        # is still a request for more. 'yes but how big is it': the question counts.
        wants_more = re.fullmatch(PLANS["triggers"]["more"], rest)
        raw = "yes" if wants_more and STATE["offer"] else rest
    turned = convert_request(said.rstrip(" ?!."))
    if turned:
        return turned
    focus, STATE["focus"] = STATE.get("focus"), None
    if focus and re.search(r"\b(it|its|that|this|there)\b", said) \
            and not re.search(rf"\b{re.escape(focus['aliases'][0])}\b", said):
        before = STATE["last"]
        STATE["last"] = focus  # 'how high is that' after an answer that named Møllehøj
        probe = understand(raw)
        if probe["skill"] in ("unknown", "clarify", "unsure") or probe.get("subject", focus) is not focus:
            STATE["last"] = before  # it made no sense about Møllehøj: still about Denmark
    again = named_again(said.rstrip(" ?!."))
    req = None
    if again:
        # a follow-up is first heard with the name put back: 'is it safe' is the
        # question 'is denmark safe', which the topic may have an answer ready for
        kept, guess = dict(STATE), GUESS["subject"]
        for fuller in again:
            tried = understand(fuller)
            holder = tried.get("subject") or {}
            if tried["skill"] in ("passage", "asked", "judge") or (
                    tried["skill"] == "property" and tried.get("name") in holder.get("props", {})) or (
                    tried["skill"] == "when" and tried.get("class") in holder.get("dates", {})):
                req, raw = tried, fuller
                break
            STATE.clear()
            STATE.update(kept)
            GUESS["subject"] = guess
    req = req or understand(raw)
    if SLIPS and not GUESS["subject"]:  # a name was repaired by more than a vowel: say which was meant
        named = [req.get("subject")] + list(req.get("subjects") or []) + list(req.get("others") or [])
        GUESS["subject"] = next((x for x in named if isinstance(x, dict) and any(
            w in SLIPS for a in x.get("aliases", ()) for w in a.split())), None)
    if not req["skill"].startswith("relative"):  # keep waiting while comparisons continue
        STATE["expect"] = None
    if req["skill"] in ("property", "where", "when", "who") and "subject" in req:
        STATE["last_ask"] = {k: v for k, v in req.items() if k not in ("subject", "others")}
    if debug:
        shown = {k: (v["name"] if isinstance(v, dict) and "name" in v else v)
                 for k, v in req.items()
                 if k not in ("text", "subjects", "others", "topic", "rule", "claim", "classes")}
        print(f"    [cleaned: {' '.join(clean(*tokens(raw)))}]")
        print(f"    [understood: {shown}]")
        print(f"    [tone: {reg['register']} -> {tone}]")
    text, skill, note = None, req["skill"], ""
    STATE["wording"] = []
    if skill not in ("about", "more", "smalltalk"):
        STATE["plan"] = None
    if skill == "unknown":
        STATE["last"] = None
    if skill == "smalltalk":
        warm = PERSONA["warm"] if reg["register"] in ("terse", "plain", "casual", "excited", "curious") \
            else tone
        return small_talk(req, warm, debug)
    STATE["offer"] = None
    planned = ("about", "more", "compare_detail", "ratio", "relative", "relative_compare")
    if skill in planned:
        text = plan_answer(req, tone, debug)
        if text is None:  # nothing to plan with: fall back to a single answer
            if skill == "ratio":
                req = {"skill": "compare", "subjects": req["subjects"], "rule": [
                    req["name"], *PROP_WORDS.get(req["name"], ("greater", "smaller")), True]}
            elif skill == "compare_detail":
                req = {"skill": "define", "subject": req["subjects"][0]}
            elif skill == "relative":
                req = {"skill": "property", "classes": req["classes"], "asked": req["asked"],
                       "subject": req["subject"], "others": []}
            elif skill == "relative_compare":  # the named thing lacks that measure
                req = {"skill": "property", "name": req["name"], "asked": req["name"],
                       "subject": req["subjects"][1], "others": []}
            else:
                req = {"skill": "clarify", "class": "rephrase"}
        skill = "plain" if skill.startswith("relative") else "define"
    if skill == "mention":
        subj = req["subject"]
        if req["texts"]:
            told(subj).update(req["texts"])
            text = render([{"text": t, "link": "opening" if n == 0 else "addition", "attach": False}
                           for n, t in enumerate(req["texts"])], subj, tone)
        else:  # the word was in the answer, but the topic says no more about it
            tags, slots = {"skill": "unknown", "class": "word"}, {"SUBJECT": subj["name"], "TOPIC": req["word"]}
            text = finish(choose(tags, slots, tone)[0], slots)
        STATE["last_class"] = None
    if skill == "judge":
        text = judge_text(req, tone)
        STATE["last_class"] = None
    if skill == "passage":
        subj = req["subject"]
        text = finish(random.choice(req["passage"]["texts"]), {"SUBJECT": subj["name"]})
        STATE["last_class"] = None
    if text is None:
        tags, slots = lookup(req)
        bare = req["skill"] == "unknown" and not req.get("framed")
        if bare and ONLINE["on"]:  # just a word, not a question: ask before looking it up
            STATE["offer"] = {"lookup": req["topic"]}
            slots = {"TOPIC": req["topic"]}
            asking = "neutral" if tone == "brief" else tone  # a question needs a full sentence
            return finish(choose({"skill": "unknown", "class": "ask_lookup"}, slots, asking)[0], slots)
        about = req.get("subject") or req.get("focal")
        if tags["skill"] == "unknown" and about:
            heard = clean(*tokens(raw))
            verdict = judged(about, " ".join(heard))
            if verdict:  # no number and nothing to rank against, but the topic has a view
                return judge_text({"subject": about, "entry": verdict[0], "ok": verdict[1],
                                   "yesno": bool(heard) and heard[0] in RULES["yesno_starters"]}, tone)
        if tags == {"skill": "unknown", "class": "detail"} and req.get("subject"):
            near = loose_passage(raw, req["subject"])  # no rule fits: is there a paragraph about this?
            if near:
                return finish(random.choice(near["texts"]), {"SUBJECT": req["subject"]["name"]})
        if tags["skill"] == "unknown" and ONLINE["on"]:  # a gap the network could fill: ask first
            pending = lookup_plan(req, raw)
            if pending:
                STATE["offer"] = {"lookup": pending}
                asking = "neutral" if tone == "brief" else tone  # a question needs a full sentence
                if req.get("subject"):
                    said = {"SUBJECT": req["subject"]["name"]}
                    return finish(choose({"skill": "unknown", "class": "ask_detail"}, said, asking)[0], said)
                said = {"TOPIC": req["topic"]}
                return finish(choose({"skill": "unknown", "class": "ask_lookup"}, said, asking)[0], said)
        if tags.get("skill") == "property" and req.get("subject"):
            holder = BY_NAME.get(slots.get("SUBJECT"), req["subject"])
            fact = holder.get("props", {}).get(slots.get("PROPERTY"), {})
            if fact.get("unit"):
                STATE["measure"] = (holder, slots["PROPERTY"])  # for 'and in miles'
            elif isinstance(fact.get("value"), str):
                named = named_thing(fact["value"])
                if named and named is not holder:
                    STATE["focus"] = named  # the answer named another known thing
        if req["skill"] == "yesno" and req.get("kind") in ("place", "category", "other") \
                and tags.get("skill") != "yesno" and req.get("subject"):
            near = loose_passage(raw, req["subject"])  # 'is denmark in the eu'
            if near:
                STATE["last_class"] = None
                return finish(random.choice(near["texts"]), {"SUBJECT": req["subject"]["name"]})
        skill = tags["skill"]
        STATE["last_class"] = {"where": "place", "who": "person", "why": "reason"}.get(
            skill, "death" if tags.get("class") == "death" else
            "date" if skill == "when" else tags.get("class"))  # what kind of fact was given
        subj = req.get("subject")
        ready = subj and tone != "brief" and worded_text(subj, tags, slots)
        if tags == {"skill": "unknown", "class": "detail"} and subj:
            near = loose_passage(raw, subj)  # no rule fits: is there a paragraph about this?
            if near:
                return finish(random.choice(near["texts"]), {"SUBJECT": subj["name"]})
        template = ready or choose(tags, slots, tone)[0]
        if not template:
            return "I found the facts but have no wording for that yet."
        text = finish(template, dict(slots, SUBJECT=subj["name"]) if ready else slots)
        if ready:
            told(subj).add(item_key({"text": ready}))
        if subj and skill in ("property", "define", "where", "when", "who"):
            told(subj).add(item_key({"tags": tags, "slots": slots}))
            text += extra_fact(subj, reg, fact_key(subj, tags, slots))
    if "[" in text:
        return "I found the facts but could not complete the sentence."
    if GUESS["subject"]:  # say so when a name was matched loosely
        name = GUESS["subject"]["name"]
        guess, _ = choose({"skill": "clarify", "class": "assumed"}, {"SUBJECT": name}, tone)
        return finish(guess, {"SUBJECT": name}) + " " + text
    if note:
        return note + text
    kind = reg["opener"]
    if first and skill in FACT_SKILLS and (kind == "sorry" or (kind == "request" and reg["has_request"])):
        opener = random.choice(TONE["openers"][kind][tone])
        if opener:
            text = opener + " " + text
    return text


def answer(raw, tone="auto", debug=False):
    """Split a message into separate questions, answer each, join the answers."""
    reg = read_tone(raw, None if tone == "auto" else tone)
    if isinstance(STATE["offer"], dict) and "name_for" in STATE["offer"]:
        paths, STATE["offer"] = STATE["offer"]["name_for"], None  # this message names the memory
        said = " ".join(t.lower() for t in tokens(raw)[0])
        name = re.sub(r"^(call it|name it|just|lets call it|let us call it|how about|maybe) ", "", said)
        if said in PLANS["triggers"]["cancel"] or not memorize(paths, name):
            return choose({"skill": "lookup", "class": "memorize_no"}, {}, reg["tone"])[0]
        shown = {"TOPIC": name}
        voice = "friendly" if reg["tone"] == "brief" else reg["tone"]  # a one-word name is not a curt mood
        return finish(choose({"skill": "lookup", "class": "memorize_done"}, shown, voice)[0], shown)
    starters = "|".join(RULES["split_before"])
    parts = re.split(rf"\?+|\b(?:and|also|then)\b(?=\s+(?:{starters})\b)", raw, flags=re.I)
    parts = [p.strip(" ,.;!") for p in parts if p and p.strip(" ,.;!")] or [raw]
    was_greeted = STATE["greeted"]
    text = " ".join(answer_one(p, reg, debug, i == 0) for i, p in enumerate(parts))
    low = [t.lower() for t in tokens(raw)[0]]
    if not was_greeted and not STATE["greeted"] and any(
            low[:len(g)] == g and len(low) > len(g) for g in GREETINGS):
        text = random.choice(TONE["greet_back"][reg["tone"]]) + " " + text  # say hello back, once
        STATE["greeted"] = True
    text = measures(text)
    if not STATE["keep_last"]:
        STATE["last_answer"] = text
    STATE["keep_last"] = False
    return text


TESTS = [
    # single facts
    "How big is the moon?", "How far is Earth from the Moon?", "Who invented the telephone?",
    "What is the capital of France?", "Which is bigger, Earth or Mars?",
    "Why does the moon have no atmosphere?", "How many planets are there?",
    # filler words, short forms, spelling slips
    "um, could you like tell me how big the moon is please?",
    "Hey! quick question - what's the moon made of?",
    "so who wrote just so stories lol", "whats the hieght of everest",
    # yes / no
    "Is the moon a planet?", "Is the Eiffel Tower in Paris?",
    "Did Leonardo da Vinci paint the Mona Lisa?", "Did Edison invent the telephone?",
    "Is the moon bigger than Mars?", "size of the moon", "is that bigger than earth",
    "Does the moon have water?", "is the moon big", "is mars red", "is the moon beautiful",
    # the grammar file at work: abbreviations, slips, word forms, same-meaning phrases
    "is the eifell tower tall", "e.g killamoj...", "wat is teh hieght of everest",
    "How big is the moon?", "and mars?", "what about jupiter",
    "does mars have moons", "does the moon have an atmosphere", "does the moon have oceans",
    "who is the inventor of the telephone", "what is the location of the Mona Lisa",
    "who is inventing the telephone", "how come mars is red",
    # geography.topic: worked out from coordinates and 'in' links, on entities of any topic
    "Where is the Mariana Trench?", "is that close to sweden", "china wall length",
    "how far is paris from london", "is sweden north of denmark",
    "which direction is tokyo from beijing", "is the eiffel tower in france",
    "is the eiffel tower in london", "is everest in nepal",
    # conversation-aware comparison
    "is the eiffel tower tall", "killamoj", "maybe everest",
    # tone, joined words, ranking, sums and more kinds of conversation
    "wheres france", "is it considered big compared to other eu countries", "how big is france",
    "chinawall length", "Could you please tell me how tall Mount Everest is?",
    "what is the tallest mountain", "is jupiter the biggest planet", "what is 12 x 3",
    "hey whats the capital of japan", "cool", "yes", "tell me a fun fact", "my name is Lucas",
    "what is my name", "are you a robot", "say that again", "lol", "thanks",
    # short reactions to an answer
    "how far is the moon", "damn", "wowww thats far", "really?", "coooool", "is that far",
    # planned answers
    "Tell me about the Moon", "tell me more", "more", "go on",
    "Tell me about Marie Curie", "Describe blue whales briefly",
    "What is the Sun, for a kid?", "Tell me everything about Mars",
    "Tell me about the Titanic", "Compare Earth and Mars",
    # worked-out answers
    "How much taller is Everest than Kilimanjaro?",
    "How big is Jupiter compared to Earth?",
    "How many times bigger is the Sun than Earth?",
    # tense comes from the facts
    "How long was the Titanic?", "What was World War II?",
    # things it does not know
    "How big is Saturn?", "Can you explain why the sky is blue?", "How heavy is the moon?",
    "pls", "Hello", "thanks a lot!", "hey, who are you?",
]


short_asks()  # needs the whole reading pipeline, so it runs last


def main():
    args = [a for a in sys.argv[1:] if a != "--offline"]
    if args and args[0] == "--test":
        random.seed(1)
        ONLINE["on"] = False
        for q in TESTS:
            print(f"Q: {q}")
            print(f"A: {answer(q, 'auto', debug=True)}\n")
        return
    STATE["log_misses"] = True
    if args:
        print(answer(" ".join(args)))
        return
    tone, debug = "auto", False
    print("Ask a question. /tone <name>, /unit metric|imperial, /online on|off, /model on|off, /debug, /quit")
    print("online lookups = " + ("on" if ONLINE["on"] else "off"))
    while True:
        try:
            raw = input("> ").strip()
        except EOFError:
            break
        if raw in ("/quit", "/exit"):
            break
        if raw.startswith("/tone"):
            choice = raw.split()[-1]
            tone = choice if choice in ("auto", "neutral", "friendly", "brief", "formal") else tone
            print(f"tone = {tone}")
        elif raw.startswith("/unit"):
            if raw.split()[-1].lower() in ("metric", "imperial"):
                UNIT_MODE["imperial"] = raw.split()[-1].lower() == "imperial"
            print("units = " + ("imperial" if UNIT_MODE["imperial"] else "metric"))
        elif raw.startswith("/online"):
            ONLINE["on"] = raw.split()[-1] != "off"
            print(f"online lookups = {'on' if ONLINE['on'] else 'off'}")
        elif raw.startswith("/model"):
            MODEL["on"] = raw.split()[-1] != "off"
            named = MODEL["command"][0]
            if MODEL["on"] and ("/" in named or "\\" in named) and not model_program():
                MODEL["on"] = False
                print(f"No model program at {os.path.join(HERE, named)}. See language/model.json.")
            print(f"wording model = {'on' if MODEL['on'] else 'off'}")
        elif raw == "/debug":
            debug = not debug
            print(f"debug = {debug}")
        elif raw:
            print(answer(raw, tone, debug))


if __name__ == "__main__":
    main()
