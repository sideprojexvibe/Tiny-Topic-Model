# Writing a strong .topic file

Use this when asked to make or extend a `.topic` knowledge file for the Topic Model
project (an offline device that answers only from these files).

The device cannot think, look things up or correct you. Every line you write is
repeated to a user as fact, and a tiny model only joins the lines into sentences.
So the quality of the device is the quality of this file: true, specific, deep,
and written so each line stands on its own.

## Before writing

1. Read `knowledge/TOPIC_FORMAT.md` (the format) and `knowledge/example/kilimanjaro.topic` (an example of every kind of line; it is not loaded by the device).
2. List what already exists: every `[entity id]` and its `name:` in the other `.topic` files. You will link to these ids and must not define the same thing twice. If the subject already has an entity in another file, reuse that id and add only new lines to it; leave out `name`, `kind` and `is`.
3. Decide where the facts come from, in this order:
   - a source the user gave (book, article, notes): use only what it states;
   - web search, if you have it: check dates, numbers and names against it;
   - your own knowledge: only what you are sure of.
   Say which one you used in a `#` comment at the top of the file.

4. Topics that belong together live in a set folder whose name ends in `.knowledge`, such as `knowledge/denmark.knowledge/`. The device loads every `.topic` file directly in `knowledge/` and inside each set folder (one level deep, no folders inside folders). **Inside a set folder every topic file's name starts with the set's name and an underscore:** `knowledge/denmark.knowledge/denmark_danish_landscape.topic`, `denmark_zealand.topic`, and `denmark_denmark.topic` for the file about the country itself. That keeps two sets apart when both have, say, a `landscape` file. The checker refuses a file that is named otherwise. The set folder has a plan, `<set>_plan.md`, written as `knowledge/WRITE_A_PLAN.md` describes. Read all of it, then work from your file's block: define every entity under `owns:` with exactly those ids, link to the ids under `uses:` and never define them again, stay inside `scope:` and hand over what `leave:` names, write the lists it asks for, look up everything under `check:` before you write it, and give the ids under `serious:` the line `mood: serious`. You may add entities inside your scope that no other block owns; add each to your block in the plan in the same form. Save your file under the name the block gives. Your file is done when the device answers every question in the block well: `python tools/check_plan.py knowledge/<set>.knowledge/<set>_plan.md --ask N` asks them all and prints the answers.

## What a strong topic looks like

- **One subject, covered in depth.** `kilimanjaro.topic`, not a paragraph inside a general file.
- **Many entities, not one fat one.** Break the subject into its parts, places, people, events, objects, records and terms, each as its own `[entity]`, linked to the main one with `in:`. A user asks "what is Kibo" as often as "tell me about Kilimanjaro". Aim for 20 to 80 entities for a rich subject.
- **The first file of a set is the one people ask the most of.** It answers every first question about the subject in a sentence or a short paragraph (what, where, how big, how many people, capital, language, money, what it is known for, the usual mix-ups), even when a later file tells the full story. It is one of the longer files of the set, not the shortest.
- **Depth per entity.** The main entity: 25 to 60 `say:` lines. Important parts: 8 to 20. Minor ones: 3 to 6. Fewer is fine when that is all that is true. Never pad.
- **Every kind of line, not only `say:`.** Numbers as `fact` lines (so the device can compare and rank), dates and people as `date` / `agent` lines (so "when" and "who" work), reasons as `why` lines (so "why" works), `geo:` for places (so distance works), `compare:` for a familiar yardstick.
- **Ways to ask.** Generous `alias:` lines, `[list]` blocks for natural groups, `[triggers]` and `[recipe]` blocks for the questions people really ask about this subject ("how do I climb it", "is it dangerous", "what should I pack").

## Order of work

1. **Plan the entities.** Write the list first: id, name, kind, one line on what it covers. Check each against the existing ids.
2. **Write the sections** in this order: header, `[kinds]`, `[verbs]`, `[triggers]` and `[recipe ...]`, the main entity, the other entities, `[list ...]` blocks, `[passage ...]` blocks.
   When you try questions by hand, start the device with `python prototype.py --offline`. Without that flag it looks unknown things up on the internet and saves them in `knowledge/learned.topic`, which then mixes into your results. If that file appears, delete it.
3. **Check:** `python tools/check_topic.py knowledge/NAME.topic` (or `knowledge/SET.knowledge/NAME.topic`). Fix every problem it prints and run it again until it says "No problems found." Then run `python tools/check_overlap.py` and fix anything it reports about your file: things defined twice, facts that disagree with another file, repeated sentences, phrases two passages answer.
4. **Ask it questions:** first the plan's own, `python tools/check_plan.py knowledge/SET.knowledge/SET_plan.md --ask N`, which asks the block's questions and then its follow-ups. Every follow-up must get a real answer; "not in my notes" or the plain definition means a `judge` line, an `ask` phrase or a passage is missing. Then `python prototype.py --offline`, and try what a user would ask: what is, tell me about, more, who, when, where, why, how tall/long/far, is X bigger than Y, the list questions, each trigger phrase, each `ask:` phrase and each passage question. Fix what reads badly.
5. **Report** to the user: size, number of entities, where the facts came from, and anything you left out because you were unsure.

## Header

```
# Where the facts come from, and anything a reader should know.
topic: kilimanjaro
version: 1
about: One sentence on what the file covers
main: mount_kilimanjaro
links: tanzania | africa | mount_everest
uses: geo in
```

`main` is the id the topic is about. `links` are ids used from other files.

## Rules for each line

- **ids:** lower-case letters, digits, underscores. `kind:` is one lower-case word, and every kind needs a `[kinds]` line unless `knowledge/base.topic` already has it (`cone: cones | on`; add `| on` when things sit on it, not in it).
- **`name:`** as it appears inside a sentence, with "the" if it needs one: `the Barranco Wall`, `Kibo`.
- **`alias:`** lower-case, every name and short name a user might type, including without "the". Never give an alias another entity already has.
- **`misspelled:` for names people cannot spell.** The device already reads typing slips by itself, in names and in every word you listen for: a letter dropped, doubled or swapped, a wrong vowel, the key next door ("copenhagan", "jutlnd", "kilomateres"). The longer the word, the more slips it forgives, so a long name such as Kilimanjaro needs no help ("killamanjero" is read). Never list slips. List only what the slip-reader cannot reach, which is mostly a **short or odd name written the way it sounds**:
  ```
  name: Aarhus
  alias: aarhus | arhus
  misspelled: orhus | ohus | arhoos | orhoos
  ```
  - Give 2 to 5 for a name that an English speaker has heard but never seen written, above all when it is short or its first letter is unsure (Aarhus, Ærø, Uhuru, Thy). Give none for plain names (Denmark, Jutland, the North Sea).
  - Lower-case, ` | ` between them. The checker rejects an entry that is only a slip of a real name, since the device reads that anyway.
  - Never a real word, and never the name or misspelling of another thing. Another language's real name for the thing ("københavn", "jylland") is an `alias:`, not a misspelling.
  - These are only listened for. The device never shows one in an answer.
- **How the device hears names and phrases.** `alias:`, `ask` lines, passage `ask:` lines and trigger phrases are all compared in one plain form: lower case, `ø` as `o`, `æ` as `ae`, `å` as `aa`, accents dropped, hyphens as spaces, and no possessive `'s`. What the user types is read the same way. So write each name once in its real spelling (`ærø`, `møns klint`, `swallow-tailed flag`, `denmark's flag`); you do not need a second spelling without the Danish letters. Add `aero`-style spellings only where people commonly type something else (`aeroe`, `moen`).
- **Write phrases the way people type them.** The device drops filler words from a question before it compares ("so", "really", "like", "kind of", "can you", "please") and ignores small words ("a", "the", "any", "some", "real", "ever"). It now does the same to your `ask` phrases, so write them naturally ("why is denmark so mild", "can you swim in denmark", "what is denmark like", "does denmark have any lakes"). Do not write phrases in a stripped form.
- **Long aliases are fine.** A name given in part still wakes its entity ("china wall" for the Great Wall of China), but only when one of the typed words belongs to that entity's names alone. Words many names share ("national", "danish", "denmark") never wake anything by themselves, so "national bird of denmark" is a safe alias.
- **Passage phrases that end with the subject** ("can i pay in euros in denmark") are also heard without it ("can i pay in euros"). You only need to write the full form.
- **Follow-up words.** People pick a word out of an answer and ask about it: "what islands", "which routes", "what referendum". The device then looks for a `[list]` of the subject with that word as a short alias (`of: denmark`, `alias: islands | danish islands`), and failing that for other sentences of the subject that use the word. So for every plural noun in your sentences that has a natural answer (islands, cities, routes, coins), write a `[list]` with `of:` and the bare noun as an alias, and make sure a notable single thing ("the referendum", "the legend") has at least one more sentence that uses the word. A list may be `of:` an entity another file owns.
- **Lists that are only examples.** A `[list]` is counted when someone asks "how many", so a list that names only some of a larger set must say so with `some: yes`. The device then says "include" and never counts it: `[list danish_islands]`, `of: denmark`, `some: yes`, `alias: danish islands | islands of denmark | islands`. Put the real number in a fact with an `ask` line ("how many islands").
- **List names.** A list name of two or more words ("danish islands", "largest islands") is heard anywhere. A one-word name ("islands") is heard only when its owner is named or was just being discussed, so give every list both.
- **The best of a list.** After a list people ask "which is the biggest". Give the owner a fact for each natural superlative, with a two-word `ask` line made of the superlative and the singular noun: `fact largest island: generic | Zealand`, `ask largest island: largest island | biggest island`. The device connects "which is the biggest" to it by itself.
- **Questions that name nothing.** A multi-word `ask` phrase is also heard when the conversation is about something else in the set, as long as the question has no other telling word: "how long is the coastline" finds Denmark's coastline fact while the talk is about the Kattegat. So write `ask` phrases as whole questions people type ("how long is the coastline"), not only as keywords.
- **Two things in one question.** A question that names two entities gets a passage only if one of that passage's `ask:` phrases names both ("difference between denmark and the kingdom of denmark"). Otherwise the device compares the two itself.
- **`is:`** the category with its article, then ` | ` and what it does, starting with a verb: `a volcanic cone | is the highest of the three cones of Mount Kilimanjaro`. The device builds "X is A that B" and "X, A, B" from it, so both parts must read well in both.
- **`fact NAME: class | number | unit | approx`** Numbers plain, without commas. Classes: size, height (how tall a thing is), elevation (how high a place lies above sea level), length, depth, width, weight, distance, age, speed, temperature, duration_take, duration_last, lifespan, population, price, area. For text use `fact NAME: generic | text`. Name the fact after its class (`fact height:`); use `fact diameter: size | ...` for round things.
- **`date CLASS:`** starts with its preposition: `in 1889`, `on 6 October 1889`, `between 1909 and 1912`, `about 360,000 years ago`. **`place location:`** likewise: `in Tanzania`, `on the southern rim of Kibo`.
- **Classes for `date` and `agent`.** Ready ones for dates: birth, death, created, founded, discovered, invented, built, published, released, started, ended. For agents: inventor, discoverer, author, builder, creator, designer, founder, painter, composer, director. Anything else needs a `[verbs]` line, and then the same class serves both: `date climbed:` and `agent climbed:`.
- **`[verbs]`:** `climb, climbed, summited: climbed | was first climbed`. The forms a user may type, the class, the past-tense wording. Start the wording with "was" when something was done to the subject; leave "was" out when the subject did it (`erupt, erupted: erupted | last erupted`).
- **`why KEYWORDS: what is explained | the reason`** Keywords are the words a "why" question would contain. Both parts must fit "X <what is explained> because <the reason>": `why snow, ice: has ice near the equator | its summit is so high that the air there stays below freezing`.
- **`in:`** the id of what contains it. **`compare:`** one familiar thing of the same sort with the same kind of number. **`geo:`** latitude longitude, only when sure.
- **`tense: past`** for things and people that no longer exist. **`pronoun: he`** or `she` for people. **`mood: serious`** for wars, disasters, deaths and other grave subjects.

## Rules for `say:` sentences

These are the lines the device speaks most, so they matter most.

- Start with `[SUBJECT] ` and nothing else in brackets. The device swaps `[SUBJECT]` for the name or for "It" / "They" / "He" / "She", so the sentence must read well with either.
- One fact per sentence, complete on its own. The device may say any one of them alone, in any order, so never write "also", "as mentioned" or "this is why", and never rely on the sentence before.
- Plain words, under about 25 words. Write for someone hearing it once.
- Say something specific. "[SUBJECT] is very interesting" is noise. "[SUBJECT] is the only route with sleeping huts instead of tents" is knowledge.
- No fact twice. If a number is a `fact` line, do not repeat it as a `say:` line.
- No time words that go stale: not "recently", "currently" or "last year". Give the year.
- Put uncertainty in the sentence, briefly: "is said to have", "is usually given as".
- One `say analogy child:` line for the main entity: a comparison a child would understand.

## Carry the wording: `worded`, `ask`, `more`, `judge`, `react` and passages

The device finds facts and joins ready sentences. It does not know what a fact
means, what is big for a country, or what a person would want to hear next.
You know all of that. So do the thinking and the wording here, in the file:
whatever the device should be able to say well, it must find written here.

- **`worded KEY:` for every fact, date, person, place and reason, and for `is`.** Two or three alternatives, separated by ` | `, each a full sentence starting with `[SUBJECT] ` with the value written into it:
  ```
  fact height: height | 5895 | m | approx
  worded height: [SUBJECT] rises 5,895 m above sea level. | [SUBJECT] stands 5,895 m tall at its highest point, Uhuru Peak.
  date climbed: on 6 October 1889
  worded date climbed: [SUBJECT] was first climbed on 6 October 1889.
  worded is: [SUBJECT] is a dormant volcano in Tanzania and the highest mountain in Africa.
  ```
  KEY is the fact's name, or `date CLASS`, `agent CLASS`, `place CLASS`, `why FIRSTKEYWORD`, or `is`. Keep the plain `fact` / `date` line too: the device needs the bare value to compare, rank and check claims. The `say:` rules apply to these sentences as well.
- **`ask KEY:`** the other ways people ask for that fact, lower-case: `ask height: how high does it go | height of the summit`, `ask why hard: dangerous | how hard | is it safe`. Write the telling words only, without the subject's name, since the user may say the name or "it". Give one for every fact people are likely to ask about in their own words.
- **`more KEY:` lines: what to say next.** After a one-fact answer the device sometimes adds a second sentence. Left to itself it can only pick another sentence about the same thing and join it on ("It is also ..."), which is correct but often beside the point. A `more` line gives it a sentence written to follow that very fact, so the answer reads like one thought:
  ```
  worded area: [SUBJECT] covers about {43000 km2}.
  more area: That is a little bigger than Switzerland. | It is the smallest of the three Scandinavian countries. | You can drive across it in about four hours.
  ```
  - `KEY` is the same key as the `worded` line: a fact name, `is`, `date built`, `place location`, `why hard`.
  - Each sentence is about what was just said: a comparison, a consequence, what it means in practice, or the next thing a curious person would ask. It must be true by itself and must not repeat the answer.
  - Let each one find its own way in: "That is ...", "So ...", "For comparison, ...", "It is ...", "Only ...". Start them differently from each other, and never with a label such as "Fun fact:", "By the way" or "Oh, and".
  - Do not start with `[SUBJECT]`; the answer has just named it.
  - Write **3 to 5** for every fact of the file's main entity, and **2 to 3** for the facts of other notable entities. A fact nobody would follow up on needs none.
- **`judge` lines: your answer to "is it big?".** People judge things: is it big, old, cold, safe, expensive, hard, crowded, famous, worth it. A number does not answer that, and the device cannot judge, because it does not know what is big for a country or cold for a sea. You do. So write the verdict here, and the device says it with a yes or a no in front:
  ```
  judge small, tiny, little / big, large, huge: [SUBJECT] is small as countries go, about {43094 km2}, roughly twice the size of New Jersey. | [SUBJECT] is one of the smaller countries in Europe, and you can drive across it in about four hours. | [SUBJECT] is small on the map, though its {7314 km} of coastline is longer than you would guess.
  judge expensive, pricey, costly / cheap, affordable: [SUBJECT] is one of the more expensive countries in Europe, and a simple restaurant meal costs more than most visitors expect. | [SUBJECT] is pricey for eating out, though its museums, parks and beaches are often free.
  judge flat, low / hilly, mountainous: [SUBJECT] is very flat, and its highest natural point is only {170.86 m} above the sea.
  ```
  - Before the slash: the words that are **true** of the thing. After the slash: the words that are **not**. "is denmark big" then gets "No, Denmark is small as countries go ..." and "is denmark small" gets "Yep, Denmark is small as countries go ...". Leave the slash out when there is no natural opposite (`judge safe:`).
  - Words are lower-case and separated by commas. A phrase is fine: `worth visiting, worth a trip`, `good for kids`, `easy to reach / hard to reach`. Give every everyday word for the same judgement, since the user picks the word.
  - Each sentence starts with `[SUBJECT] `, makes the judgement in its first words, and then backs it with **one thing the reader can picture**: a number, a comparison with something familiar to an American or British reader, or what it means in practice. Every sentence on the line must fit a "yes" to the words before the slash, so do not put a "well, not really" sentence on the same line; when the honest answer is "in between", say so in every sentence and put only the in-between words before the slash (`judge mild, cool / hot, tropical, freezing:`).
  - Write **3** sentences on the judgements people ask most, 2 on the rest, each with a different thing to picture.
  - The file's main entity gets **8 to 12** `judge` lines: its size, and every other quality people ask about a thing of its kind. Every other entity that someone could call big, old, deep, long, high, far, busy, safe, hard or famous gets **2 to 4**. A thing with a number has at least a `judge` line for that number: a hill with a height has `judge low, small / high, tall:`.
  - A judgement is a claim like any other. If it would not survive a fact check ("the safest country in the world"), tone it down until it would.
- **`react` lines, and plenty of them.** These are the device's replies when the user reacts to an answer, and it avoids repeating one it used recently, so variety here is what keeps a long chat fresh.
  - On the file's main entity: **8** replies to `react surprise:` ("wow", "really?") and **8** to `react approve:` ("nice", "cool").
  - On every entity that has a surprising fact: **5** of each.
  - On the main entity also two or three each for `react doubt:` ("are you sure"), `react agree:`, `react disagree:`, `react bored:`, `react sad:` and `react confused:`, where a fitting true reply exists.
  - Each reply is short, true, and about this very thing. Each one says something different: do not write eight rewordings of one remark. A reply may end with a pointer to something else in the file ("Ask me about the three cones.").
- **Passages** for every question a curious person would ask that no single fact answers: how to prepare, what to bring, when to go, is it worth it, what is it like, how it compares, common mistakes, a short history, how it works. Write 10 to 40 for a rich subject:
  ```
  [passage best_time]
  of: mount_kilimanjaro
  ask: best time to climb | when should i go | when to go | best month | best season
  text: Most people climb in the two dry seasons: January to early March, and June to October. ...
  ```
  `ask:` holds every phrasing you can think of, lower-case. `text:` is one paragraph of 40 to 120 words, complete on its own, in a warm, plain voice; add a second `text:` line as an alternative wording when the question is a common one. A passage may give advice and explanation, but every claim in it must be as true as a fact line.

### Follow-ups: most of a conversation

After the first answer people stop naming the thing. They type "is it big",
"whats its shape", "is it expensive", "can you swim there", "is that a lot".
The plan block lists these under `followups:`. Every one of them needs a line
of yours behind it, and so does every other follow-up you can think of:

- a judging question ("is it big", "is it safe") needs a `judge` line;
- a question about one fact ("how many live there", "whats the currency") needs the `fact` with its `worded` line, and an `ask` line when people word it differently;
- a describing question ("whats its shape", "what does it look like", "whats it like") needs a passage, with those phrasings under `ask:`;
- "is that a lot", "is that normal" after a number needs a `more` line on that fact that says so ("That is about the population of Wisconsin.") and a `judge` line (`judge crowded, a lot of people / empty:`).

Write `ask:` phrases with the thing's name in them ("is denmark safe"); the
device also hears them with "it" or "there" in its place. Then test the way a
person chats: ask what the thing is, and follow with ten short questions.

Two things decide what the device says to "how big is it":

- **The first measurement you list is the one that means "big".** Of a thing's own measurements (`fact area:`, `fact height:`, `fact length:`), the device uses the one that comes first in the entity. List the area first for a country or a lake, the height first for a mountain, the length first for a river.
- **A fact is named after what it measures.** `fact area: area | ...` is the thing's own area. The length of a part gets the part's name: `fact coastline: length | 7314 | km`, never `fact length:` on the country. A fact with a name of its own always needs a `worded` line, because the device cannot guess how to say it.

This is where a long file comes from honestly: many entities, each fact worded
two or three ways, and many passages. It is still done when you run out of true
things to say.

## Voice

Every sentence the device says should sound like the same person: a friend who knows the subject.

- **American English.** US spelling ("color", "center", "traveled", "kilometers") and everyday American wording. Proper names keep their official spelling (Møllehøj, Der er et yndigt land).
- **Friendly and relaxed.** Not stiff ("indeed", "whilst", "rather", "furthermore", "one may") and not hyped ("amazing", "incredible", "truly remarkable"). No slang, because the same sentence is used in every tone.
- **A little chatty, never padded.** A sentence may carry a small human touch that is itself true ("so it's a little bigger than Switzerland"). It may not open with praise for the question or add a remark that says nothing.
- **Contractions are welcome** in `text:`, `react` and `say:` lines ("it's", "that's", "you'll", "isn't"). Keep `worded` lines for bare facts plainer.
- **Nothing may be attached to `[SUBJECT]`.** Write "[SUBJECT] is", never "[SUBJECT]'s": the device sometimes says "It" in that place. `[SUBJECT]` is always followed by a space.
- **Serious subjects stay sober.** An entity with `mood: serious` has no jokes, no chattiness and no cheerful reactions in any of its lines.
- **Tone never adds a claim.** Every rule under Truth still applies. Warmth comes from how a fact is phrased, not from something extra.

## Measurements

Facts are stored in metric. The user can switch what is shown with `/unit metric` or `/unit imperial`, so the device has to recognize every measurement in a sentence. Mark each one with braces, as a plain number, a space, and the unit's short name:

```
worded height: [SUBJECT] rises {5895 m} above sea level.
say: [SUBJECT] lies about {330 km} south of the equator.
text: July averages about {17 °C}, and about {760 mm} of rain falls in a year.
```

The device then prints "5,895 m" or "19,340 ft", "330 km" or "205 miles".

- Units: `mm`, `cm`, `m`, `km`, `m2`, `km2`, `ha`, `g`, `kg`, `tonnes`, `l`, `km/h`, `m/s`, `°C`. The full list is in `language/units.json`.
- Write the number without thousands separators (`{43000 km2}`); the device adds them. Write it as exactly as you mean it: `{170.86 m}` stays exact, `{43000 km2}` is treated as a round figure.
- Words such as "about", "up to" and "nearly" go outside the braces. A range is two marks: "between {16 km} and {32 km}".
- Do not mark a difference in temperature ("one degree warmer"), a year, a count, money, or a number that is part of a name ("the 1,000-krone note").
- `fact` lines stay as they are: `fact height: height | 5895 | m | approx`.

## Lists, triggers and recipes

```
[list kilimanjaro_routes]
name: main routes on Mount Kilimanjaro
of: mount_kilimanjaro
alias: routes on kilimanjaro | kilimanjaro routes | climbing routes | routes
items: Marangu | Machame | Lemosho | Rongai

[triggers]
climbing, how to climb, how do i climb, can i climb, trek, hike: climbing

[recipe climbing]
step: say ropes | opening
step: say days, attempted | addition
step: why hard | cause
```

- A list needs `of:` so its short alias only fits its own subject.
- Trigger phrases must be specific. Do not use a bare verb that also appears in ordinary questions ("climb" would hijack "who first climbed it"). Prefer two- and three-word phrases.
- A recipe step picks lines that exist: `say WORDS` selects the `say:` sentences containing one of the words, so write those sentences first and choose the words from them.

## Truth

- Leave out anything you are not sure of. A missing fact makes the device say "I don't have that"; a wrong one makes it lie with confidence.
- Never invent a number, date, name or place to fill a gap.
- Where sources disagree, give the figure most often cited and mark it `approx`.
- Size is not a goal. A file is done when you have nothing true and new to add. Megabytes of real content come from a real source text, never from stretching.
