# Tiny Topic Model

**A tiny, offline question-answering system where the knowledge lives in files, not in the model.**

A large language model writes the knowledge ahead of time, as plain `.topic` files.
A rule-based engine reads your question, finds the facts and builds the answer
from sentences those files already hold. Two very small models help at the
edges: a **reader** for messy questions and a **polisher** for natural wording.
Neither ever sees a fact, so they are trained once and work with any subject
you add.

It needs no internet, no account and no cloud to answer. This repository is the
backend: the engine, the file formats, the language rules and the tools, in
plain Python and tested on a PC. Hardware that runs it is a separate project
(Topic Module).

This is the tiny version, kept light enough for very small hardware: two models
of about 2 MB and a few megabytes of working memory. **Topic Model**, a larger
version aimed at laptops and desktops, continues from this code in its own
repository. The `.topic` and `.knowledge` formats are the same in both.

![How an answer is made](docs/how-an-answer-is-made.svg)

---

## Contents

- [Why it works this way](#why-it-works-this-way)
- [Try it](#try-it)
- [The three parts](#the-three-parts)
- [Knowledge: sets, plans and topic files](#knowledge-sets-plans-and-topic-files)
- [The two tiny models](#the-two-tiny-models)
- [Looking things up](#looking-things-up)
- [Project layout](#project-layout)
- [Status](#status)
- [Credits](#credits)

---

## Why it works this way

A normal language model stores its knowledge inside its weights. To know more, it
has to get bigger, and a small one makes things up. Tiny Topic Model splits the job:

| | A normal small LLM | Tiny Topic Model |
|---|---|---|
| Where facts live | Inside the weights | In readable `.topic` files |
| Adding a subject | Retrain or fine-tune | Drop in a `.knowledge` folder |
| Wrong answer | Hard to trace, hard to fix | Open the file, fix the line |
| Making things up | Common | Cannot: every fact comes from a file |
| Size of the models | Grows with knowledge | Stays the same (two models of about 2 MB each) |
| Needs to run | A GPU or a phone | Very little: files and two tiny models, offline |

The cost is honest: it answers what its topics cover. A question nobody wrote
for gets "that one's not in my notes yet", not a guess.

## Try it

Needs Python 3. Nothing else to install.

```bash
git clone <this repository> topic_model
cd topic_model
python prototype.py --test      # runs the built-in list of 210 questions
```

The `knowledge/` folder ships with only the general words, so to chat, point the
prototype at the sample topics:

```bash
# macOS / Linux
TOPIC_MODEL_KNOWLEDGE=tests/knowledge python prototype.py --offline

# Windows PowerShell
$env:TOPIC_MODEL_KNOWLEDGE="tests/knowledge"; python prototype.py --offline
```

A real session with the sample topics, with no model running:

```text
> whats kilimanjaro
Mount Kilimanjaro is the highest mountain in Africa, a dormant volcano that stands alone in northern Tanzania.
> how tall is it
Mount Kilimanjaro rises 5,895 m above sea level. It is high enough to keep ice on top, even this close to the equator.
> wow
It surprises a lot of people that it is a volcano, with a crater at the top.
> is it taller than everest
Not quite! Mount Kilimanjaro is shorter than Mount Everest.
> /unit imperial
units = imperial
> how tall was it again
Mount Kilimanjaro rises 19,340 ft above sea level.
```

### Chat commands

| Command | Effect |
|---|---|
| `/unit metric` · `/unit imperial` | How measurements are shown. Facts are always stored in metric |
| `/tone auto` | Read the mood of each message (default). `neutral`, `friendly`, `brief` or `formal` fixes it |
| `/online on` · `/online off` | Allow or stop asking Wikidata for facts the topics lack |
| `/debug` | Show how a message was cleaned, understood and planned |
| `/quit` | Leave |

Start with `--offline` to keep lookups off from the first message.

## The three parts

The system has three parts: knowledge and language rules are plain files, and
the two models are small enough to sit in memory.

![Where everything lives](docs/where-everything-lives.svg)

| Part | Job | Knows any facts? |
|---|---|---|
| **`knowledge/`** | Facts, finished sentences, question phrasings, follow-on lines, reactions, longer passages | Yes, all of them |
| **`language/`** | Reads questions (typos, slang, follow-ups, "it"), picks the tone, holds templates and the device's own wording | No |
| **The models** | The reader helps with questions the rules cannot place; the polisher smooths the finished answer | No |

Because the topic files already contain hand-quality sentences, the models are
polish, not a crutch. The prototype answers well with no model at all.

## Knowledge: sets, plans and topic files

Knowledge comes in **sets**: a folder such as `knowledge/denmark.knowledge/`
holding many `.topic` files and one plan.

![How a knowledge set is made](docs/making-a-knowledge-set.svg)

**The plan** (`<set>_plan.md`) decides, for every file: its scope, what it must
leave to other files, which entities it owns (each owned by exactly one file),
which earlier ones it links to, the lists readers will expect, the facts to
check on the web, which subjects need a sober voice, and the real questions the
finished file must answer. See [`knowledge/WRITE_A_PLAN.md`](knowledge/WRITE_A_PLAN.md).

**A topic file** is plain text. A small part of one:

```ini
[entity mount_kilimanjaro]
name: Mount Kilimanjaro
alias: mount kilimanjaro | kilimanjaro | kili
kind: mountain
fact height: height | 5895 | m | approx
date climbed: on 6 October 1889
why hard, difficult, tough, dangerous: is hard to climb | the air at the summit holds only about half the oxygen found at sea level
worded height: [SUBJECT] rises {5895 m} above sea level.
more height: That makes it the highest point in Africa. | Most of that height can be walked, with no ropes needed.
ask height: how high does it go | how high is the summit
judge high, tall, big / small, low: [SUBJECT] is very high, the highest mountain in Africa. | [SUBJECT] is huge, rising almost {5000 m} from the plains around it.
react surprise: It surprises most people that there is ice so close to the equator.
```

| Line | Used for |
|---|---|
| `fact`, `date`, `agent`, `place`, `why` | Facts the engine can compare, rank and reason with |
| `worded` | A finished sentence for a fact, written by the big model |
| `more` | Sentences that naturally follow that fact |
| `ask` | The ways people phrase a question about it |
| `judge` | The topic's own verdict for "is it big?", "is it hard?": words that are true of the thing, a slash, the opposites, then the answers |
| `react` | Replies to "wow", "nice", "really?" about this very thing |
| `{5895 m}` | A marked measurement, converted by `/unit` |
| `[passage]`, `[list]`, `[recipe]` | Longer answers, lists and multi-step answers |

The full format is in [`knowledge/TOPIC_FORMAT.md`](knowledge/TOPIC_FORMAT.md),
and the writing guide every author follows is
[`knowledge/WRITE_A_TOPIC.md`](knowledge/WRITE_A_TOPIC.md). The finished example
is [`knowledge/example/kilimanjaro.topic`](knowledge/example/kilimanjaro.topic).

Sets are portable: zip `denmark.knowledge`, share it, and it works on any copy
of the device without retraining anything.

## The two tiny models

Both are small Llama-style transformers trained with
[llama2.c](https://github.com/karpathy/llama2.c), the code behind the
TinyStories models. Both work on text with the facts taken out.

![The two tiny models](docs/the-two-models.svg)

| | Reader | Polisher |
|---|---|---|
| Job | Turn a messy message into a request the engine understands | Make a finished answer sound natural |
| Sees | The message and what the conversation is about | The answer with names and facts replaced by placeholders |
| Can it invent a fact? | No. The engine rejects anything that is not in the files | No. Every placeholder must come back, and no new content words are allowed |
| When it fails | The rules decide, as they do without it | The original answer is used |
| Planned size | about 2M parameters, about 2 MB | about 2M parameters, about 2 MB |

Both are in development. The repository still holds the tools and steps for an
earlier single "writer" model (`model/`, `/model on`), which scored about 60%
and is being replaced by these two.

## Looking things up

When it is online, the device can fill a gap from Wikidata. It always asks
first, and nothing becomes knowledge unless you say so.

![Looking things up](docs/looking-things-up.svg)

- Each lookup is its own file in `lookups/` until you decide.
- Only the name of the thing asked about is sent, nothing else.
- When nothing is found: "Sorry, I couldn't find that. You can always teach me new stuff in Topic Trainer."

## Project layout

```text
topic_model/
├── prototype.py            the whole engine (standard library only)
├── knowledge/              everything it knows
│   ├── base.topic          general words and kinds, always loaded
│   ├── <set>.knowledge/    one folder per set: <set>_plan.md and <set>_<name>.topic files
│   ├── example/            a finished example topic, not loaded
│   ├── WRITE_A_PLAN.md     how to plan a set
│   ├── WRITE_A_TOPIC.md    how to write one file
│   └── TOPIC_FORMAT.md     every line type
├── language/               how it reads and speaks: questions, typing slips, tone, templates, units, persona
├── model/                  steps and briefs for training the models
├── tools/                  checkers and model tools
├── tests/                  sample topics and the 210 test questions
├── docs/                   images for this README
├── topic_trainer/          Topic Trainer, the desktop app that builds a set from one subject
└── lookups/                created when needed: things looked up but not yet memorized
```

| Tool | What it does |
|---|---|
| `tools/check_plan.py` | Checks a set's plan; with `--ask N`, asks the device file N's questions and follow-ups and lists the ones that got no real answer |
| `tools/check_spelling.py` | Misspells every word the engine listens for and reports how many slips are read, missed or misread |
| `tools/check_topic.py` | Checks one topic file: format, voice, unmarked units, depth |
| `tools/check_overlap.py` | Finds two files defining the same thing or disagreeing on a fact |
| `tools/build_templates.py` | Rebuilds `language/templates.jsonl` |
| `tools/export_plans.py`, `check_pairs.py`, `score_model.py`, `stand_in_model.py` | Tools of the earlier writer model, to be replaced by the reader and polisher tools |

## Status

This is a working prototype, not a finished product.

- [x] Question reading: typing slips, slang, follow-ups, pronouns, "wow"-style reactions
- [x] Topic and plan formats, writing guides, and checkers
- [x] Friendly American English voice, four tones, `/unit metric|imperial`
- [x] Ask-before-lookup, memorize into a named `.knowledge` set
- [x] Follow-ups heard with the name put back, unit follow-ups ("and in miles"), the topic's own verdicts (`judge` lines)
- [x] 210-question regression suite, and a typing-slip test (`tools/check_spelling.py`)
- [ ] Denmark, the first full set (in progress, written with Topic Trainer)
- [ ] Reader model: understands messy questions (design done, tools next)
- [ ] Polisher model: natural wording for finished answers (design done)
- [ ] **Topic Trainer**: a cross-platform desktop app that plans and writes a whole `.knowledge` set from one subject (in development)

English only, for now.

## Credits

- [llama2.c](https://github.com/karpathy/llama2.c) by Andrej Karpathy, used to train and run the two tiny models.
- [Wikidata](https://www.wikidata.org), for online lookups.
- Topic files and training pairs are written with large language models and checked by the tools in this repository.
