# The .topic format

A `.topic` file holds one subject. The best ones are specific and deep: `kilimanjaro.topic` with its cones, routes, glaciers and people, not a few lines inside a general file. A specific topic adds to entities other files already have and links its own parts to them. It is plain text, read line by line, so even a very small program can read it without a parser library.

## Set folders

Topics that belong together can sit in a folder inside `knowledge/` whose name ends in `.knowledge`, such as `knowledge/denmark.knowledge/`. Every `.topic` file directly in `knowledge/` and directly inside each set folder is loaded, and they all merge as before. Folders inside set folders are not read. A set folder can be copied to or removed from a card as one unit. Inside a set folder every file's name starts with the set's name and an underscore (`denmark.knowledge/denmark_danish_landscape.topic`), so names stay unique across sets.

Things the device looks up online are not knowledge yet. Each lookup is written to its own file in `lookups/`, beside the `knowledge/` folder, and is used for the rest of that conversation. If the user agrees to memorize it and gives a name, the file moves to `knowledge/<name>.knowledge/<name>_<id>.topic`.

## Follow-on sentences

`more KEY:` inside an entity holds sentences written to follow the answer to one fact, separated by ` | `. `KEY` is the key of that fact's `worded` line. When the device adds a second sentence to a one-fact answer, it uses one of these first, as written. Without them it picks one of the entity's `say:` sentences and joins it on in one of the ways listed under `extra_ways` in `language/tone.json`.

## Marked measurements

Any sentence the device says may hold a measurement in braces: `{5895 m}`, `{43000 km2}`, `{17 °C}`. It is printed in metric or imperial, as chosen with `/unit` or `units:` in `language/i.am`. The units are listed in `language/units.json`. Unmarked numbers are printed exactly as written.

## Shape

```
# a comment
topic: geography
version: 1
about: Places on Earth, where they are and how they relate
uses: geo in

[kinds]
mountain: mountains

[entity mount_everest]
name: Mount Everest
alias: mount everest | everest
kind: mountain
geo: 27.99 86.93
in: nepal | china
is: a mountain | has the highest summit above sea level
fact height: height | 8849 | m | approx
say: [SUBJECT] was first climbed in 1953 by Edmund Hillary and Tenzing Norgay.
```

- `[section]` lines start a block. `key: value` lines fill it. ` | ` separates the parts of a value.
- Lines starting with `#` are comments.

## Sections

| Section | Holds |
|---|---|
| header lines | `topic`, `version`, `about`, `uses` (the fields this topic's skills work on), `main` (the id the topic is about) and `links` (ids it uses from other files) |
| `[kinds]` | Singular and plural of each kind of thing, e.g. `town: towns`. Add ` \| on` when things are located on it and not in it: `mountain: mountains \| on` gives "Uhuru Peak is on Kibo" |
| `[verbs]` | Verbs the topic's facts need, e.g. `climb, climbed: climbed \| was first climbed`. The forms a user may type, the class, then the wording. With this line, `date climbed:` and `agent climbed:` answer "when was X first climbed" and "who first climbed X" |
| `[entity id]` | One thing the topic knows about |
| `[triggers]` | Phrases that call one of this topic's recipes: `climbing, how do i climb, trek: climbing`. They apply when the sentence names something from this topic, or names nothing (then the topic's `main` is meant) |
| `[recipe NAME]` | This topic's own order of sentences. `[recipe about]` replaces the general "tell me about" order for this topic's things; any other name is called by a trigger. One `step:` line per sentence group (see below) |
| `[passage id]` | A paragraph written ahead of time for a question no single fact answers ("what should I pack", "when is the best time to go"). `ask:` lists lower-case phrasings of the question, `text:` is the paragraph (several `text:` lines are alternatives), `of:` names the entity it is about |
| `[list id]` | A named list: `name`, `alias`, `items`, and `of` (the id it belongs to, so "what are the routes on kilimanjaro" finds it and a short alias such as `routes` only fits that subject). `some: yes` marks a list of examples: it is worded with "include" and never counted) |
| `[words]` | Words that call on this topic's skills, e.g. `near: close to \| near` |
| `[scale]` | How the topic judges vague words, e.g. `close: 0 500` (km) |

## Entity lines

| Line | Meaning | Example |
|---|---|---|
| `name:` | Display name, with its article if it needs one | `the Moon` |
| `alias:` | Lower-case names people type | `the moon \| moon` |
| `misspelled:` | Wrong spellings of the name that are more than a typing slip, lower-case. Heard like an alias, never shown | `orhus \| ohus \| arhoos` |
| `kind:` | What sort of thing it is | `planet` |
| `num:` | `sg` or `pl` | `pl` |
| `tense:` | `past` when it no longer exists | `past` |
| `pronoun:` | Used after the first sentence; default it / they | `she` |
| `mood:` | `serious` for wars, disasters and the like, so replies stay sober | `serious` |
| `is:` | Category, then what it does | `a planet \| orbits the Sun` |
| `known:` | For people: what they are known for | `the theory of relativity` |
| `fact NAME:` | class, value, unit, `approx` or `exact`, optional `to=Other`. `height` is how tall a thing is; `elevation` is how high a place lies above sea level | `height \| 8849 \| m \| approx` |
| `date CLASS:` | A date with its preposition. The class is one the language files know (birth, death, built...) or one from a `[verbs]` section | `on 4 July 1934` |
| `place CLASS:` | A place with its preposition | `in Warsaw` |
| `agent CLASS:` | Who made, found or wrote it | `Alexander Graham Bell` |
| `why KEYWORDS:` | What is explained, then the reason | `looks red \| its surface is rich in iron oxide` |
| `say:` | A sentence written ahead of time, starting with `[SUBJECT] `; `say analogy child:` for a child-level comparison | |
| `worded KEY:` | This exact fact, already put into one or more full sentences (` \| ` between alternatives), each starting with `[SUBJECT] `. KEY names the line it words: `is`, a fact name (`height`), `date climbed`, `agent climbed`, `place location`, `why hard`. The device says these as written; the templates and the small model only word facts that have no `worded` line | `[SUBJECT] rises 5,895 m above sea level.` |
| `ask KEY:` | Other ways a user may ask for that fact, lower-case | `how high does it go \| height of the summit` |
| `judge WORDS / WORDS:` | The topic's own verdict for "is it big", "is it expensive". Words before the slash are true of the thing, words after it are not (the slash is optional); then full sentences starting with `[SUBJECT] `, ` \| ` between alternatives. The device puts yes or no in front | `judge small, tiny / big, large: [SUBJECT] is small as countries go, about {43094 km2}.` |
| `react CLASS:` | This thing's own replies to a reaction (surprise, approve, doubt, laugh, sad...) | `It surprises most people that there is ice so close to the equator.` |
| `geo:` | Latitude and longitude | `48.858 2.294` |
| `in:` | The id of what contains it; several allowed | `paris` |
| `compare:` | The id of a familiar thing to measure against | `earth` |

## How topics mix

1. **Merging.** The same `[entity id]` may appear in several files, and the lines are combined. `geography.topic` adds `geo` and `in` to the Eiffel Tower, which `culture.topic` owns.
2. **Skills follow fields, not files.** Any entity with `geo` can be used for distance, near/far and direction. Any entity with `in` can be used for "is X in Y". Any two entities with the same numeric fact and unit can be compared.
3. **A topic carries its own wording.** The model that writes a topic file is large and knows what each fact means, so it words the facts itself (`worded`), lists how people ask (`ask`), and writes whole paragraphs for open questions (`[passage]`). The small model on the device then mostly joins ready sentences, which it does reliably.

4. **A topic brings its own words and scales.** `geography.topic` says which words mean distance and what counts as close or far. The operators themselves (great-circle distance, compass bearing, following `in` links) live in the firmware.

5. **A topic brings its own verbs.** A `[verbs]` section adds question rules and wording for that topic's facts, so a new subject does not need a change in the language files.

## Making topic files

A set is planned first and written one file at a time:

1. `knowledge/WRITE_A_PLAN.md` says how to write the set's plan, `<set>_plan.md`. Check it with `python tools/check_plan.py`.
2. `knowledge/WRITE_A_TOPIC.md` says how to write one file from its block in the plan.
3. `python tools/check_topic.py` checks a file, `python tools/check_overlap.py` checks the files against each other, and `python tools/check_plan.py <plan> --ask N` asks the device the questions the plan set for file N.

`topic_trainer/` is the place for the desktop app that will do these steps by itself.

## Recipe steps

```
[recipe climbing]
step: say ropes | opening
step: say days, attempted | addition
step: why hard | cause
step: prop duration_take length | addition | max=2
```

Each line is what to say, then how it links to the sentence before (`opening`, `same`, `addition`, `time`, `cause`), then options.

| Step | Says |
|---|---|
| `define` | What the thing is |
| `say WORDS` | The `say:` sentences that contain one of the words. Without words: all of them |
| `analogy` | The `say analogy` sentence |
| `prop CLASSES` | Facts of these classes. Options: `max=2`, `ratio` (add the comparison with its `compare:` thing) |
| `why WORDS` | The `why` line with one of these keywords |
| `born`, `where`, `when`, `agent` | Birth, places, dates, who did it |

Still to come: state a topic keeps between turns (for a quiz, say).
