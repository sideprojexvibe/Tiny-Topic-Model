# How to plan a set of topics

A set is a folder such as `knowledge/denmark.knowledge/` holding many `.topic`
files about one subject. The plan is the one file every writer of that set
reads first: `knowledge/<set>.knowledge/<set>_plan.md`.

The plan matters more than any single topic file. Each topic is written in its
own session by a writer who sees only the guides, the plan and the files that
already exist. Whatever the plan leaves vague, forty writers will each decide
differently, and the set will overlap, contradict itself and leave holes. A
good plan makes every file's job so clear that the writer only has to do it
well.

Read `knowledge/WRITE_A_TOPIC.md` and `knowledge/TOPIC_FORMAT.md` before you
plan, so you know what a topic file can hold. A full block for a first file is
shown under "The hub block, in full" below.

## What a plan decides

1. **Who the set is for** and what they will ask.
2. **How the subject is cut into files**, and in what order they are written.
3. **Who owns what.** Every thing that gets its own entity is owned by exactly one file. This is the heart of the plan.
4. **Where each file stops**, and which file takes over.
5. **What each file must be able to answer**, both when asked in full ("how big is zealand") and as a follow-up ("is it big"). These questions are that file's test.
6. **What must be checked** before it is written, and what must be handled soberly.

## Order of work

1. **Survey the subject.** List everything a curious person might ask about it, as real typed questions, before you think about files. Aim for a few hundred. Group them. The groups are your first draft of the files.
2. **Cut it into files.** One file is one thing a person would call a topic: a place, a period, a field, a person, an institution. A file should be able to hold 15 to 40 entities and 20 to 40 passages without padding. If a group has fewer than 8 good questions it is part of another file; if it has more than 40 it is two files.
3. **Order the files.** Owners first. The file about the subject as a whole is number 1. Things that many later files will mention (the land, the main places, the main people) come early, so later files can link to them.
4. **Give out the entities.** Go through your question list and name every thing that needs its own entity. Give each to the file where a reader would look for it. When two files have a claim, decide by a rule and write the rule in the set's rules ("a person belongs to the file for what they are known for, not the town they came from").
5. **Write each block** in the format below.
6. **Check it:** `python tools/check_plan.py knowledge/<set>.knowledge/<set>_plan.md` until it says "No problems found."
7. **Read it as a writer would.** Pick three blocks at random. For each, ask: could I write this file tomorrow without asking anyone anything? If not, the block is not finished.

## The format

The plan is a text file the checker can read, so keep to these line shapes.

### The top

```
# Plan: denmark

set: denmark
about: One sentence on what the set covers and from what angle.
reader: Who will ask, and how much they know.
files: 40
```

- `set:` is the folder name without `.knowledge`: lower-case letters, digits and underscores.
- `files:` is the number of blocks.

### Rules for this set

A short list under `## Rules for this set`: the decisions that apply to every
file. Typical ones:

- which neighbouring subjects are named in text only, because another set should own them;
- how names in another language are written;
- the rule that settles who owns a thing when two files could;
- what kind of figure must be checked on the web.

Put a line of three dashes after the rules, then the blocks.

### One block per file

```
## 3. denmark_zealand.topic
title: Zealand outside Copenhagen
scope: What the file covers, as a list of the things a reader will find in it.
leave: what belongs elsewhere -> 10; another thing -> 14; a third -> 2.
main: zealand
owns:
- zealand | island | size, people, how it is divided, how it is linked to the rest
- north_zealand | region | the royal and beach country north of Copenhagen
- helsingor | city | the town at the narrowest point of the Øresund
uses: denmark, oresund, great_belt
lists: towns on Zealand (some); parts of Zealand
questions:
- what is zealand
- how big is zealand
- is copenhagen on zealand
followups:
- is it big
- how many people live there
- whats it like
- is it worth visiting
check: area and population of Zealand; populations of the towns
serious: none
```

Line by line:

- **`## N. file_name.topic`** The number is the writing order: 1, 2, 3 with no gaps. The file name is the set's name, an underscore, and a short name of the subject: `denmark_zealand.topic`. Do not repeat the set's name inside the short name (`denmark_landscape`, not `denmark_danish_landscape`).
- **`title:`** What a person would call this topic.
- **`scope:`** One or two sentences naming what is inside. Name things, not qualities: "the parts of the island, its towns other than Copenhagen and Roskilde, Stevns" tells the writer more than "everything about Zealand".
- **`leave:`** The things a writer will be tempted to include that belong to another file, each followed by `-> ` and that file's number. This line prevents most overlap, so spend time on it. Ask of every neighbouring file: what would both of us want?
- **`main:`** The id of the entity the file is about. It must be one of the ids the file owns.
- **`owns:`** One line per entity: `- id | kind | what it covers`.
  - `id`: lower-case letters, digits and underscores, with letters such as ø, æ, å written plainly (`mons_klint`). It is permanent: other files link to it.
  - `kind`: one word for what sort of thing it is (city, island, person, event, law, dish). Use the same word for the same sort of thing across the set.
  - `what it covers`: a few words, so two writers cannot both think a fact is theirs.
  - List every entity you can foresee. A writer may add more inside the scope, as long as no other block owns them, and adds them to the plan in the same form.
- **`uses:`** The ids from earlier files that this file should link to or add lines under, separated by commas, or `none`. Only ids owned by a file with a lower number are allowed; that is what "owners first" means in practice.
- **`lists:`** The lists a reader will expect, separated by semicolons. Write `(some)` after a list that can only hold examples of a larger group.
- **`questions:`** At least 8, better 10 to 20, real questions for this file, written the way people type: lower case, no question mark, casual ("whats the highest point in denmark", "does it snow in denmark"). Each is asked on its own, with nothing said before it, so each names what it is about. Include the obvious ones, the common mix-ups, a yes/no question, a "why" and a comparison. The file is done when the device answers every one of them well.
- **`followups:`** At least 8, and at least 15 for file 1: the short questions people type *after* the first answer, when the thing is already on the table. They never name it; they say it, its, they, there or that: "is it big", "whats its shape", "is it expensive", "how do you get there", "is it worth visiting", "whats it like in winter", "is that a lot". These are most of a real conversation, and they are where a file fails if nobody planned for them. Cover the judging questions (is it big, old, cold, safe, expensive, crowded, hard, famous, worth it), the describing ones (what does it look like, whats its shape, whats it like), the practical ones (can you swim there, how long does it take), and the "is that a lot / is that normal" kind for its main numbers. The writer must give every one of them an answer, and they are tested with `--ask` like the questions.
- **`check:`** The facts in this file that change or that sources disagree on, which the writer must look up before writing: populations, records, prices, who holds an office, anything "largest" or "first".
- **`serious:`** The ids in this file about death, war, disaster or injustice, separated by commas, or `none`. The writer gives these `mood: serious`, and the device then keeps a sober voice for them.

### The hub block, in full

File 1 of a set about Denmark. Note how much it owns, that its questions are
the first things anyone asks, and that the follow-ups never name the country:

```
## 1. denmark_basics.topic
title: Denmark, the basics
scope: The country as a whole: what and where it is, size, people, capital, language, money, flag, national symbols, the Kingdom of Denmark and its three parts, the neighbours, memberships, practical basics, the national days.
leave: coasts, islands, hills, waters and climate -> 2; regions and towns -> 3 to 14; monarchs -> 16; history beyond a short overview -> 15, 17 to 21; how the EU opt-outs work -> 21; parliament and government -> 22.
main: denmark
owns:
- denmark | country | the country itself: size, population, capital, language, currency, borders, codes, memberships with years
- kingdom_of_denmark | kingdom | the realm of three parts, self-rule dates, what stays with Copenhagen
- dannebrog | flag | design, proportions, the 1219 legend, age, daily use, flag rules
- splitflag | flag | the swallow-tailed state flag and who may fly it
- battle_of_lyndanisse | event | the 1219 battle in Estonia tied to the flag legend
- valdemars_day | holiday | 15 June, the flag's day
- constitution_day | holiday | 5 June, the nearest thing to a national day
- der_er_et_yndigt_land | anthem | the civil national anthem
- kong_christian | anthem | the royal anthem and why there are two
- danish_coat_of_arms | symbol | three lions and nine hearts
- mute_swan | animal | the national bird
- beech | plant | the national tree, by custom
- marguerite_daisy | plant | the national flower, by custom
- danish_krone | currency | history, code, the peg to the euro, the 2000 vote
- ore | coin | the hundredth of a krone
- danish_coins | coin | the coins in use
- danish_banknotes | banknote | the notes in use and the withdrawn ones
- danmarks_nationalbank | bank | the central bank
- danes | people | who they are, the name
- scandinavia | region | kept short: the three countries
- nordic_countries | region | kept short: the five countries and three territories
uses: none
lists: parts of the Kingdom; neighbours; national symbols; largest cities (some); coins; banknotes; Scandinavian countries; Nordic countries
questions:
- whats denmark
- where is denmark
- how big is denmark
- is denmark bigger than sweden
- how many people live in denmark
- what is the capital of denmark
- what language do they speak in denmark
- what money do they use in denmark
- why does denmark not use the euro
- can i pay in euros in denmark
- what does the danish flag look like
- is the danish flag the oldest in the world
- is greenland part of denmark
- what is the difference between denmark and the kingdom of denmark
- is danish the same as dutch
- is denmark in scandinavia
- is denmark in the eu
- what is denmark known for
- does denmark have a national day
- what is the national bird of denmark
followups:
- is it big
- is it small
- how big is that in square miles
- whats its shape
- what does it look like
- is it flat
- is it cold
- is it expensive
- is it safe
- is it rich
- is it crowded
- is it old
- is it worth visiting
- whats it like to live there
- what do they speak there
- do they speak english
- whats it known for
- is that a lot
- how far is it from london
- is it part of germany
check: population and the quarter it is from; area; the krone's central rate; which banknotes are valid; flag rules now in force; the reigning monarch
serious: none
```

### After the blocks

Anything that did not fit goes under `## Later`: files worth adding one day,
open questions for the owner of the set.

## What makes a plan good

- **Every question a reader might ask has a home.** Go back to your survey list and tick each question against a block. A question with no home means a missing file or a too-narrow scope.
- **No question has two homes.** If two blocks could both answer it, one of their `leave:` lines is missing something.
- **The hub file is first, and it is the file people ask the most of.** Almost every conversation starts there ("whats denmark") and stays there for a while ("is it big", "whats the capital", "what do they speak", "is it expensive", "whats it known for"). So file 1 answers every first question a newcomer has, in a sentence or a short paragraph each, and the later files go deep. It owns the subject itself and the handful of things that explain it at a glance, at least 12 ids. A short answer in the hub and a full treatment in a later file is not overlap: the hub holds the one-line fact ("the capital is Copenhagen", "it joined the EU in 1973"), the later file owns the entity and its story. Use `leave:` for the detail, never to forbid the one-line answer.
- **Depth is counted in things and questions, not in files.** A full set about a country has roughly 600 to 1,000 owned ids and as many questions, cut into 35 to 60 files of 15 to 30 ids each. Fewer, fuller files are as good as many thin ones. A file that owns fewer than 8 things is part of a neighbor.
- **Scopes are cut where readers cut them**, not where an encyclopedia would. People ask about "food", not "agriculture and gastronomy".
- **Hard subjects are planned on purpose.** Wars, crimes, disasters and living people's troubles get their entities named in `owns:` and listed in `serious:`, so no writer treats them lightly by accident.
- **Nothing is owned twice, and nothing important is owned by no one.** The checker finds the first; only you can find the second.
- **It is honest about what it leaves out.** A set does not have to be complete. Say in `about:` what angle it takes, and put the rest under `## Later`.

## How the plan is used afterwards

- A writer makes file N from block N: defines the entities under `owns:`, links to those under `uses:`, writes the lists, checks the facts under `check:`, and tests the file with the block's questions:
  `python tools/check_plan.py knowledge/<set>.knowledge/<set>_plan.md --ask N`
- When a writer adds an entity the plan did not foresee, they add its line to their block, so later writers see it.
- When a later file needs something an earlier file should have owned, the writer says so in their report instead of defining it twice. The owner of the set then decides which block gets it.
- The plan is never finished while the set is being written. It is the one place where the set is held together, so keep it true.
