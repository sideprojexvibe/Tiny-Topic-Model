"""Measure how well typing slips are read.

    python tools/check_spelling.py            every word the device listens for
    python tools/check_spelling.py --show 40  also print 40 slips it did not read
    python tools/check_spelling.py kilomateres copenhagan   try words by hand
    python tools/check_spelling.py --real FOLDER   take the real words from text
                                                   in another folder or file

It misspells every word the device listens for (language rules, unit names and
everything the loaded topics listen for) in the ways people do: a letter
dropped, doubled, swapped with its neighbor, hit one key to the side, a wrong
vowel, and for long words two of these at once. Then it reads each slip the
way a question is read and counts:

  read      the slip came out as the word that was meant
  missed    the slip was left as typed (the device will not understand it)
  wrong     the slip was turned into a different word (the dangerous kind)

The second part feeds it correctly spelled words it does NOT listen for, and
counts how many it changes anyway. That number should stay at or near zero.
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.environ.setdefault("TOPIC_MODEL_OFFLINE", "1")

ROWS = ["qwertyuiop", "asdfghjkl", "zxcvbnm"]
NEAR = {c: (row[max(0, i - 1):i] + row[i + 1:i + 2]) for row in ROWS for i, c in enumerate(row)}
VOWELS = "aeiou"

# Correct words a device set about one subject is unlikely to listen for. A
# slip-reader must leave these alone: they are names and ordinary words, not
# typos. Words the loaded topics do listen for are skipped when testing.
REAL = """
ireland iceland finland poland holland england scotland wales france spain italy greece turkey
russia china japan india brazil canada mexico texas florida alaska hawaii london paris berlin
madrid vienna prague dublin lisbon athens moscow tokyo peking sydney boston chicago dallas
table chair window garden kitchen bottle pocket jacket ticket market basket button bridge
planet rocket engine museum castle palace temple church forest desert island valley river
winter summer spring autumn monday friday sunday morning evening tonight weekend holiday
doctor teacher farmer driver singer writer painter soldier sailor banker lawyer captain
apple orange banana cherry lemon potato tomato carrot onion butter cheese bread sugar pepper
horse sheep rabbit tiger eagle whale shark snake spider monkey donkey turkey salmon
happy angry tired hungry thirsty sleepy quiet noisy clean dirty simple narrow gentle clever
running walking talking reading writing cooking singing dancing playing working sleeping
because although between through against without around behind beside beneath toward
computer keyboard internet website password message picture camera battery charger printer
football baseball tennis hockey cricket cycling sailing skiing fishing hunting camping
million billion hundred thousand dozen couple several plenty enough almost nearly rather
plant coast price house mouse light night right sight water paper money party story glass
grass class cloud clock block black brown green white start stare store stone state stage
space spice slice sleep sweet sweat great treat train brain grain drain plain plane place
peace piece phone photo point paint print pride prize proud round sound south north mouth
month worth world would could should shall shell smell spell small smile while whole whose
heart earth death breath bread dream cream steam stream street strong string spring
restaurant university government television basketball strawberry chocolate newspaper
apartment hospital elephant tomorrow yesterday different important beautiful dangerous
wonderful september november december california australia argentina indonesia netherlands
switzerland philippines washington manchester barcelona amsterdam stockholm helsinki reykjavik
""".split()


def slips(word, rng):
    """The ways people mistype one word: (kind, slip) pairs, no duplicates."""
    out, n = [], len(word)
    spots = list(range(1, n))  # the first letter is seldom the one that goes wrong
    for i in rng.sample(spots, min(3, len(spots))):
        out.append(("dropped", word[:i] + word[i + 1:]))
    for i in rng.sample(range(n - 1), min(3, n - 1)):
        if word[i] != word[i + 1]:
            out.append(("swapped", word[:i] + word[i + 1] + word[i] + word[i + 2:]))
    for i in rng.sample(spots, min(2, len(spots))):
        out.append(("doubled", word[:i] + word[i] + word[i:]))
    for i in rng.sample(spots, min(3, len(spots))):
        if NEAR.get(word[i]):
            out.append(("wrong key", word[:i] + rng.choice(NEAR[word[i]]) + word[i + 1:]))
    vowels = [i for i in spots if word[i] in VOWELS]
    for i in rng.sample(vowels, min(2, len(vowels))):
        out.append(("wrong vowel", word[:i] + rng.choice([v for v in VOWELS if v != word[i]]) + word[i + 1:]))
    if n >= 9:  # long words get two slips at once: 'kilomateres'
        for _ in range(3):
            a = rng.choice([s for _, s in out])
            more = [s for _, s in slips_once(a, rng)]
            if more:
                out.append(("two slips", rng.choice(more)))
    seen, kept = {word}, []
    for kind, s in out:
        if s not in seen and s.isalpha():
            seen.add(s)
            kept.append((kind, s))
    return kept


def slips_once(word, rng):
    n = len(word)
    i = rng.randrange(1, n)
    j = rng.randrange(1, n - 1) if n > 2 else 1
    return [("dropped", word[:i] + word[i + 1:]),
            ("swapped", word[:j] + word[j + 1] + word[j] + word[j + 2:]),
            ("doubled", word[:i] + word[i] + word[i:])]


def main(args):
    import prototype as p

    def read(word):
        return " ".join(t.lower() for t in p.clean(*p.tokens(word)))

    if args and not args[0].startswith("--"):
        for w in args:
            print(f"{w}  ->  {read(w) or '(dropped as a filler)'}")
        return 0
    show = int(args[args.index("--show") + 1]) if "--show" in args else 0
    listen = p.listening() if hasattr(p, "listening") else set(p.KNOWN) | set(p.HEARD)
    words = sorted(w for w in listen if len(w) >= 4 and w.isalpha() and read(w) == w)
    rng = random.Random(7)
    tally, by_kind, missed, wrong = {"read": 0, "missed": 0, "wrong": 0}, {}, [], []
    for w in words:
        for kind, slip in slips(w, rng):
            if slip in listen or p.lem(slip) in listen:
                continue  # the slip is itself a word the device knows: nothing to test
            got = read(slip)
            result = "read" if got == w or p.lem(got) == p.lem(w) else "missed" if got == slip else "wrong"
            tally[result] += 1
            row = by_kind.setdefault(kind, {"read": 0, "missed": 0, "wrong": 0})
            row[result] += 1
            if result == "missed":
                missed.append(f"{slip} (meant {w})")
            elif result == "wrong":
                wrong.append(f"{slip} (meant {w}) became {got or '(nothing)'}")
    total = sum(tally.values()) or 1
    print(f"{len(words)} words the device listens for, {total} slips tried.\n")
    print(f"  {'kind of slip':<14}{'read':>8}{'missed':>8}{'wrong':>8}")
    for kind, row in by_kind.items():
        n = sum(row.values())
        print(f"  {kind:<14}{row['read'] / n:>8.0%}{row['missed'] / n:>8.0%}{row['wrong'] / n:>8.0%}")
    print(f"  {'all':<14}{tally['read'] / total:>8.0%}{tally['missed'] / total:>8.0%}{tally['wrong'] / total:>8.0%}\n")
    source = "its own list of everyday words and place names"
    pool = REAL
    if "--real" in args:  # correctly spelled text from somewhere else, e.g. another knowledge folder
        import re
        where = args[args.index("--real") + 1]
        files = [os.path.join(d, n) for d, _, names in os.walk(where) for n in names] if os.path.isdir(where) else [where]
        pool = sorted({w for f in files if f.endswith((".topic", ".txt", ".md"))
                       for w in re.findall(r"[a-z]{4,}", open(f, encoding="utf-8").read().lower())})
        source = where
    real = [w for w in dict.fromkeys(pool) if w not in listen and p.lem(w) not in listen]
    print(f"Real words taken from {source}.")
    changed = [(w, read(w)) for w in real if read(w) != w]
    print(f"Real words it does not listen for: {len(real)} tried, {len(changed)} changed.")
    for w, got in changed:
        print(f"  changed, {w} became {got or '(nothing)'}")
    if show:
        print(f"\nSome slips turned into another word ({len(wrong)} in all):")
        for line in rng.sample(wrong, min(show, len(wrong))):
            print("  " + line)
        print(f"\nSome slips it did not read ({len(missed)} in all):")
        for line in rng.sample(missed, min(show, len(missed))):
            print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
