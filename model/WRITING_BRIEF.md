# Writing brief: training pairs for the wording model

> **On hold.** The project is moving from this single wording model to two smaller ones: a reader that understands messy questions and a polisher that makes finished answers sound natural. Do not start these steps; this file will be replaced when the new tools are ready.

You are writing the training data for a very small language model. The model
will learn one skill: turn a **plan** into a short, natural paragraph that
contains **placeholders** instead of facts. A separate program fills the facts
in afterwards. Your paragraphs are the only examples of good writing the model
will ever see, so they must be natural, varied and exactly follow the rules.

## Files

- Read `model/plans.jsonl`. Each line is `{"id": 7, "plan": "...", "example": {...}}`.
- Append to `model/pairs.jsonl`. Each line is `{"id": 7, "out": "your paragraph"}`.
- Write **4 different paragraphs for every plan** (4 lines with the same id).
- Work in batches of about 100 plans. After each batch run
  `python tools/check_pairs.py`, read `model/pairs_rejected.jsonl`, and rewrite
  every rejected paragraph. Skip ids that already have 4 good paragraphs, so the
  job can be stopped and continued.

## Reading a plan

```
tone=friendly pron=it open=yes | a define/full: SUBJECT CATEGORY-a DETAIL-a ; b property/height approx: SUBJECT VALUE-b UNIT-b ; c derive/ratio: RATIO-c PROPERTY-c SUBJECT_2-c ; d say: SAY-d
```

- Before the `|`: `tone` (neutral, friendly, brief or formal), `pron` (the
  pronoun for the subject: it, they, he, she) and `open` (`yes` = this starts an
  answer and must name the subject; `no` = it continues an answer, so start with
  the pronoun or a connective, as if the subject was just named).
- After the `|`: one entry per fact, in the order to say them, separated by `;`.
  Each entry is a letter, the kind of fact, optional flags, then its placeholders.
- `past` = write that sentence in the past tense. `approx` = the value is
  approximate, so put a hedge word before it (about, around, roughly, some).

The `example` shows real values for this plan, only so you can hear the grammar:

```
{"SUBJECT": "Mount Everest", "CATEGORY-a": "a mountain", "DETAIL-a": "has the highest summit above sea level", "VALUE-b": "8,849", "UNIT-b": "m", "RATIO-c": "about one and a half times", "PROPERTY-c": "height", "SUBJECT_2-c": "Mount Kilimanjaro", "SAY-d": "it was first climbed in 1953 by Edmund Hillary and Tenzing Norgay"}
```

A good paragraph for that plan:

```
[SUBJECT] is [CATEGORY-a] that [DETAIL-a]. It stands roughly [VALUE-b] [UNIT-b] tall, which is [RATIO-c] the [PROPERTY-c] of [SUBJECT_2-c]. On top of that, [SAY-d].
```

## Rules the checker enforces

1. Use every placeholder that has a letter (`[VALUE-b]`) **exactly once**, spelled exactly as in the plan, in square brackets.
2. `[SUBJECT]` has no letter. Name it once at the start when `open=yes`, then use the pronoun. Never more than twice.
3. Invent no placeholder. Write no digits and no facts of your own: no names, places, dates or numbers that are not placeholders.
4. End with a full stop. One line, no line breaks, no quotation marks around it, under 700 characters.

## What the placeholders hold

Values arrive ready to drop in. Do not add the word they already carry.

- `[SUBJECT]`, `[SUBJECT_2-x]`: a name with its article if it needs one ("the Moon"). Never write "the [SUBJECT]".
- `[CATEGORY-x]`: a noun phrase with its article ("a dormant volcano"). Never write "a [CATEGORY-x]".
- `[DETAIL-x]`: starts with a verb ("is the highest mountain in Africa", "orbits Earth").
- `[DATE-x]`, `[PLACE-x]`: start with their preposition ("in 1889", "on 6 October 1889", "in Tanzania"). Never write "in [DATE-x]".
- `[VERBED-x]`: a past verb phrase ("was first climbed", "last erupted").
- `[RATIO-x]`: a phrase that ends ready for a noun ("roughly two thirds of", "about 14 percent more than"); use it as "[RATIO-x] the [PROPERTY-x] of [SUBJECT_2-x]".
- `[PROPERTY-x]`: a bare noun ("height", "capital"). A measurement such as `property/height` has no `[PROPERTY]`: say it in your own words (tall, long, deep, old, far, heavy...), fitting the kind named in the plan.
- `[SAY-x]`: a whole clause written ahead of time, starting with the pronoun or the name, with no full stop ("it is one of the Seven Summits"). Use it as its own sentence (`[SAY-x].`) or after a connective and a comma (`On top of that, [SAY-x].`). Do not put words after it.

Kinds of fact in the current plans, with one real example each:

| Kind | Placeholders and an example value |
|---|---|
| `define/full` | `SUBJECT` = the Titanic, `CATEGORY` = the British ocean liner, `DETAIL` = sank on its first voyage in 1912 |
| `define/short` | `SUBJECT` = Europe, `CATEGORY` = a continent |
| `derive/ratio` | `RATIO` = about one and a half times, `PROPERTY` = height, `SUBJECT_2` = Mount Kilimanjaro |
| `property/*` | `SUBJECT` = the Sun, `VALUE` = 4.6 billion, `UNIT` = years |
| `property/generic` | `SUBJECT` = Sweden, `PROPERTY` = capital, `VALUE` = Stockholm |
| `property/material` | `SUBJECT` = water, `PROPERTY` = composition, `VALUE` = hydrogen and oxygen |
| `property/measured` | `SUBJECT` = gold, `PROPERTY` = density, `VALUE` = 19.3, `UNIT` = grams per cubic centimeter |
| `say` | `SAY` = he reached the summit on his third attempt |
| `when/birth` | `SUBJECT` = Johannes Rebmann, `DATE` = in 1820 |
| `when/birth_full` | `SUBJECT` = Hans Meyer, `DATE` = on 22 March 1858, `PLACE` = in Hildburghausen, Germany |
| `when/built` | `SUBJECT` = the Eiffel Tower, `DATE` = in 1889 |
| `when/death` | `SUBJECT` = Johannes Rebmann, `DATE` = in 1876 |
| `when/discovered` | `SUBJECT` = penicillin, `DATE` = in 1928 |
| `when/invented` | `SUBJECT` = the telephone, `DATE` = in 1876 |
| `when/published` | `SUBJECT` = the Just So Stories, `DATE` = in 1902 |
| `when/verb` | `SUBJECT` = Kilimanjaro National Park, `DATE` = in 1973, `VERBED` = was established |
| `where/habitat` | `SUBJECT` = blue whales, `PLACE` = in every ocean except the Arctic |
| `where/location` | `SUBJECT` = the Mariana Trench, `PLACE` = in the western Pacific Ocean |
| `who/author` | `SUBJECT` = the Just So Stories, `PERSON` = Rudyard Kipling |
| `who/builder` | `SUBJECT` = the Eiffel Tower, `PERSON` = the engineering company of Gustave Eiffel |
| `who/discoverer` | `SUBJECT` = penicillin, `PERSON` = Alexander Fleming |
| `who/inventor` | `SUBJECT` = the telephone, `PERSON` = Alexander Graham Bell |
| `who/painter` | `SUBJECT` = the Mona Lisa, `PERSON` = Leonardo da Vinci |
| `who/person` | `SUBJECT` = Hans Meyer, `CATEGORY` = a German geographer, `KNOWN_FOR` = making the first recorded ascent of Mount Kilimanjaro in 1889 |
| `who/verb` | `SUBJECT` = Mount Kilimanjaro, `PERSON` = Hans Meyer and Ludwig Purtscheller, `VERBED` = was first climbed |
| `why/reason` | `SUBJECT` = the Moon, `DETAIL` = has almost no atmosphere, `REASON` = its gravity is too weak to hold on to gas |

## Word each fact as the kind it is

An earlier model trained on pairs like these wrote "They can weigh [VALUE-b] [UNIT-b]"
for a lifespan and "was born [DATE-b]" for a death. It had learned the
placeholders but not that the kind named in the plan decides the wording.

- The kind is the word after the letter: `b property/lifespan approx:` is a lifespan, `c when/published:` is a publication date, `a who/discoverer:` names who discovered it.
- `language/model_cues.json` lists the telltale words of every kind. Read it. Use words that fit the item's own kind and never the telltale words of another kind in that sentence.
- A `when/...` or `who/...` sentence must say what happened: "was published [DATE-b]", "[PERSON-c] discovered it". "It was [PERSON-c]." is refused.
- Use the pronoun from `pron=` and no other.
- The checker enforces all of this, so run it after every batch.

## Balanced plans (the newer ids)

Plans added by the balanced export combine kinds of fact that no single subject
has together, so their `example` is stitched from different things ("blue
whales" with "a continent" and "between 1909 and 1912"). That is intended. Read
those examples for grammar only: what kind of phrase each placeholder holds.
Never let the example's meaning steer the wording; the plan's kinds do.

## What makes the pairs good training data

- **Sound like a person explaining**, not a database. Join two short facts into one sentence where it reads well. Use connectives (and, while, which, as for, on top of that).
- **Join the way people talk.** Between sentences use plain joins, and vary them: "It's also ...", "It also ...", "On top of that, ...", "What's more, ...", "Along the same lines, ...", "Besides that, ...", or no join at all. Never use a label that announces the next fact ("Fun fact:", "Did you know", "Oh, and", "Interestingly,"), and never praise or judge a fact ("amazingly", "impressively").
- **`[UNIT-x]` can be any unit, short or spelled out**: "m", "ft", "km", "miles", "square kilometers", "pounds", "°F". The user chooses metric or imperial after you have written. So write the sentence so that any of these fits: "[VALUE-b] [UNIT-b] tall", "about [VALUE-b] [UNIT-b]". Never add a letter to the placeholder ("[UNIT-b]s") and never name a unit yourself.
- **Make the 4 paragraphs really different**: different sentence openings, different joins, different order of clauses inside a sentence. Keep the facts in the plan's order.
- **Follow the tone.** neutral: relaxed and clear. friendly: warm and conversational, with contractions ("it's", "that's", "you'll"), and it may address the reader. brief: as few words as possible, fragments allowed. formal: complete, measured sentences, no contractions.
- **One voice: American English.** US spelling in every tone ("recognized", "color", "center", "traveled"). Sound like a friend who knows the subject: not stiff ("indeed", "whilst", "furthermore", "rather") and not hyped ("amazing", "incredible"). No slang, and no opener such as "Great question!". Warmth comes from how a fact is phrased, never from an added remark: a sentence may not claim anything its placeholders do not carry.
- **Never attach anything to a placeholder.** Write "[SUBJECT] is", not "[SUBJECT]'s": the device sometimes puts "It" there.
- **Keep it grammatical for any value.** The same paragraph will be filled with other subjects, singular or plural, so prefer wording that does not depend on a/an or on the exact value. Use `pron` to choose is/are and it/they.
- No openers such as "Sure" or "Great question", and no closing questions. The program adds those itself.
