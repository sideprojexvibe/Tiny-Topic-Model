# The language folder: templates, tags, plans and grammar

Three files work together:

| File | What it holds |
|---|---|
| `templates.jsonl` | One answer template per line |
| `modifiers.json` | Openers, hedges and source phrases the device adds around a template |
| `../tools/build_templates.py` | The script that produced both files. Add frames to it and run `python3 tools/build_templates.py language` |

## A template line

```json
{"in": "skill=property class=size tone=friendly num=sg approx=yes | SUBJECT PROPERTY VALUE UNIT", "out": "[SUBJECT] comes in at about [VALUE] [UNIT] in [PROPERTY]."}
```

- Left of `|` are the tags the device matches on.
- Right of `|` are the slots that template may use.
- `out` is the sentence. Words in `[BRACKETS]` are slots the device fills.

To answer, the device collects every line whose `in` matches exactly and picks one at random.

## Tags

| Tag | Values | Meaning |
|---|---|---|
| `skill` | property, define, who, when, where, compare, yesno, why, list, count, howto, combo, unknown, clarify, source, smalltalk | The kind of answer |
| `class` | depends on the skill, e.g. size, weight, author, birth | The sub-type that changes the wording |
| `tone` | neutral, friendly, brief, formal | The voice |
| `num` | sg, pl | Whether SUBJECT is singular or plural |
| `tense` | pres, past | For people: living or not |
| `approx` | yes, no | yes adds "about", "roughly" and similar before the value |
| `answer` | yes, no | For yesno |
| `queued` | yes, no | For unknown: whether the topic was logged for lookup |

Only the tags that matter for a skill appear on its lines.

## Slots and what must be stored in them

The grammar only works if the knowledge files store each slot in this form.

| Slot | Store it as | Example |
|---|---|---|
| SUBJECT, SUBJECT_2 | With its article if it needs one, lower case unless a proper name | `the Moon`, `blue whales` |
| PROPERTY | Lower-case noun | `diameter` |
| VALUE, VALUE_2 | The value, formatted by the device | `3,474` |
| UNIT | Unit as it should be read | `km` |
| CATEGORY | Noun phrase with article (plural form for plural subjects) | `a natural satellite` |
| DETAIL | Verb phrase that agrees with SUBJECT | `orbits Earth` |
| KNOWN_FOR | Noun or -ing phrase | `the theory of relativity` |
| PERSON | Name | `Marie Curie` |
| DATE | With its preposition | `in 1969`, `on 20 July 1969` |
| PLACE | With its preposition | `in France`, `on the Moon` |
| COMPARATIVE | Comparative adjective | `larger`, `more massive` |
| REASON | Full clause, lower case, no full stop | `its gravity is too weak` |
| TOPIC | Plural noun phrase without "the" | `planets of the Solar System` |
| LIST | Items already joined | `Mercury, Venus and Earth` |
| GOAL | Base verb phrase | `boil an egg` |
| STEP_1..3 | Instruction, lower case | `fill a pan with water` |
| SOURCE | Name of the source | `the uploaded astronomy book` |
| NAME | The device's name | |

## Modifiers

`modifiers.json` holds short phrases the device can put around a template, in this order:

`opener` + (`hedge_prefix` or `source_prefix`) + template + `source_closer`

- **Openers** ("Good question!") are complete sentences. An empty string means no opener.
- **Hedge prefixes** ("As far as I know,") are used when confidence is low.
- **Source prefixes and closers** name where the fact came from.
- Each table lists the skills it applies to.

A prefix marked `joins_sentence` runs into the template, so lower the template's first letter unless it starts with a slot or the word "I".

## What the device does after filling slots

1. Capitalise the first letter of every sentence.
2. Change "a" to "an" before a vowel sound.
3. Reject the answer if it contains a digit that did not come from a slot, or an unfilled slot. Fall back to a plain neutral template.

## Limits

- Coverage is uneven: property questions have many phrasings, while why, list and yes/no answers have few.
- Many combinations differ only in the hedge word ("about", "roughly", "around").
- Answers longer than two facts are not covered.
- English only.

## Plans, pre-written fragments and tense (prototype version 4)

Two more files join the set:

| File | What it holds |
|---|---|
| `plans.json` | Recipes for multi-sentence answers, prompt hints for length and audience, connectives, ratio wording |
| `fillers.json`, `questions.json`, `tense.json` | Prompt rules: what to drop, how questions are recognised, and the verb table for re-tensing |

**Plans.** "Tell me about X" follows the `about` recipe: each step fetches one kind of content, in order. The first sentence names the subject, later ones use its pronoun. "More" continues with the steps that were left.

**Extra fields a topic entity can carry** (see `../knowledge/TOPIC_FORMAT.md`):

| Field | Meaning | Example |
|---|---|---|
| `tense` | The subject no longer exists, so answers use past tense | `"past"` |
| `present` | Facts of a past subject that are still true today | `["location"]` |
| `pronoun` | Used after the first sentence; defaults to it / they | `"she"` |
| `compare_to` | A familiar subject to measure this one against | `"Earth"` |
| `units` | Sentences written ahead of time by the desktop converter | see below |

A unit is `{"kind": "extra" or "analogy", "text": "[SUBJECT] ...", "audience": "child"}`. Start the text with `[SUBJECT]` when the subject is the doer, so a pronoun can replace it. Units are written in their final tense and are never re-tensed.

**Tense.** The knowledge side decides the tense and passes it along. The language side re-tenses the chosen template with `past_forms` in `tense.json`. Slot content is never changed.

**Worked-out answers.** Differences and ratios are calculated from two stored values with the same unit, then worded with the `derive` templates.

## The grammar file (prototype version 5)

`grammar.json` is the language side's own knowledge. It knows nothing about topics.

| Section | What it does | Example |
|---|---|---|
| `abbreviations` | Expanded before anything else | e.g. → for example |
| `misspellings` | Listed slips of short grammar words, which are too alike for automatic repair | wat → what, teh → the |
| word classes | Small words ignored when a claim is checked | of, the, does |
| `negations` | Turn a matching stored sentence into a "no" | "has almost no atmosphere" |
| `irregular`, `endings`, `base_verbs` | Treat word forms as one word | orbits, orbited, orbiting → orbit |
| `synonyms` | Swap a phrase for the wording the rules know | "who is the inventor of" → "who invented" |
| `closest` | How near a misspelled name must be | killamoj → Kilimanjaro |

**Typing slips** (`spelling.json`, `words.txt`). A typed word the device does not know is compared with every word it listens for: the rule words in this folder, the unit names, and all that the loaded topics listen for (names, fact names, `ask` phrases, list names, `judge` words). The closest wins if it is close enough for the length of the word and no other word is as close; otherwise the word stays as typed, because a wrong repair is worse than none. Usual slips cost less than odd ones: a dropped letter, two letters swapped, a doubled letter, a wrong vowel, the next key over, a letter that sounds the same. Words under five letters are repaired only when the letters are right but out of order ("hgih") or doubled. Three things are never touched: a word the device knows, a word the loaded topics use in their own sentences, and a word in `words.txt`, a list of correctly spelled English words and place names. That list is what keeps "paris" from becoming "parks". It ships small; replace it with a full dictionary and set `word_list_complete` to true for bolder repairs. When a name was repaired and a consonant changed, the answer says "I take that to mean ...". Measure all of this with `python tools/check_spelling.py`.

**Closest names.** Strict matching compares letters and works everywhere. Loose matching compares consonant outlines (klmj against klmnjr) and is used only where a name is expected. A loose match is announced: "I take that to mean Mount Kilimanjaro."

**Follow-ups.** A question that says "it", "its", "they" or "there", or names nothing ("whats the currency"), is first heard with the name of the last subject put back ("is it safe" as "is denmark safe"), so a topic's `ask` phrases and passages answer it too. "and in square miles", "what is that in feet" and "how many miles is that" give the last measurement again in the unit asked, whichever system is switched on; the unit names are in `units.json`. When an answer names another known thing ("the highest point is Møllehøj"), "how high is that" is about that thing. After "is it big" a bare name is taken as the thing to compare with.

**Verdicts.** "Is it big", "is it expensive", "how hard is it" are answered from the topic's own `judge` lines when it has them, with a yes or no in front. Without one, the device gives the fact that the topic lists first among the thing's own measurements, and a comparison when it has one. It no longer says "it depends". After any fact question, "and Mars?" or "what about Jupiter" repeats that question for the new subject. The cue words are in `followup_cue` in `questions.json`.

**Claims.** A yes/no question that matches no fact is checked against the sentences stored for the subject, in any word form. "Does Mars have moons" finds "has two small moons, Phobos and Deimos".

## Reaction replies (`reactions.json`)

Replies to short reactions such as "wow", "damn", "nice", "really?", "lol", "huh", "true", "i disagree", "thats sad" and "boring". The words that count as each reaction are listed under `reactions` in `fillers.json`.

A reply is picked in this order:

1. `loss`: the last fact was a death date.
2. `serious`: the subject has `mood: serious` in its topic file, or its kind is in `serious_kinds`. No jokes, no cheerful add-ons.
3. `by_fact`: by the kind of fact just given (distance, height, elevation, age, date, place, person, reason...).
4. `by_kind`: by the kind of thing (planet, mountain, country, animal...).
5. `general`: by tone (neutral, friendly, brief, formal).

`specific_rate` sets how often steps 3 and 4 are used when they have a reply. The last `remember` replies are not reused. To add replies, add sentences to any list; to cover a new kind from a new topic, add a block under `by_kind` with the kind's name. Replies must not claim anything the facts might not support.


## units.json and the voice files

- `units.json`: how measurements are shown. Facts are stored in metric; `/unit metric` or `/unit imperial` (or `units:` in `i.am`) picks what is printed. Each unit has its metric wording, its imperial unit and factor, and the other spellings of the same unit, so facts from different sources still compare. A measurement inside a topic sentence is converted only when it is marked, as in `{5895 m}`.
- `i.am` ships with `personality: friendly`, which answers plain questions in the friendly tone and adds a related fact more often. The personalities are listed in `persona.json`: friendly, interesting, engaging, calm, serious, formal, curious, talkative, quiet, blunt.
- When the device does not know something and is online, it asks before looking it up (`unknown/ask_lookup`, `unknown/ask_detail`), and only when the lookup could work: an unknown thing, a measurement Wikidata carries, or a comparison with a thing it does not know. When a lookup finds nothing it says so and points to Topic Trainer (`unknown/not_found`). After a lookup that worked it asks whether to memorize it (`lookup/memorize_ask`), then for a name (`lookup/memorize_name`). Each lookup is its own file in `lookups/`, beside `knowledge/`; memorizing moves it to `knowledge/<name>.knowledge/<name>_<id>.topic`. Lookups that are not memorized are forgotten when the program ends.
