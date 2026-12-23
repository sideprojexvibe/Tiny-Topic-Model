# From training pairs to a model in the prototype

> **On hold.** The project is moving from this single wording model to two smaller ones: a reader that understands messy questions and a polisher that makes finished answers sound natural. Do not start these steps; this file will be replaced when the new tools are ready.

This is a fresh start: new plans, new pairs, a new and larger model. Nothing
from the first model is reused.

Run everything from the `topic_model` folder unless a step says otherwise. The
commands are written for Windows PowerShell and use `python`.

What the model is for: it words a short plan, such as "a height, then a date",
into one natural paragraph around placeholders like `[SUBJECT]` and
`[VALUE-a]`. It never sees a fact, so it is trained once and then serves every
`.knowledge` set. It does not read questions; that is the job of
`prototype.py` and the `language` folder.

Steps 1, 3, 7 and 8 use tools in this package and were tested with a stand-in
model. Steps 4 to 6 use llama2.c on your own machine. You ran them once
already with the small model; where a setting is from memory it says so.

## 1. Export the plans

```
python tools/export_plans.py
```

Writes `model/plans.jsonl`: about 2,500 plan shapes, with one filled-in example
each, in all four tones.

The plans come from the practice set in `tests/knowledge`, not from your own
topics. That set was built to hold every kind of sentence the device can be
asked to word, and each kind appears in at least 100 plans. Your Denmark topics
are not needed for this step and adding topics later does not change it.

## 2. Write the pairs with Claude Code

Open Claude Code in the `topic_model` folder and give it this:

```
Read model/WRITING_BRIEF.md and follow it exactly. Run commands with "python".
Start with the first 40 plans in model/plans.jsonl and stop. Show me 12 of the
paragraphs you wrote, three from each tone, and wait for my OK.
After my OK, continue in batches of 100 plans. After each batch run
"python tools/check_pairs.py" and fix what it rejects before going on.
Carry on until every plan has 4 good paragraphs.
```

It writes `model/pairs.jsonl`, about 10,000 paragraphs in the end.

The first 40 are the ones to read with care. The model will sound like these
paragraphs, so if the friendly ones are not how you want the device to talk,
say so then and have the brief corrected, not after thousands are written.

## 3. Check the pairs and build the training files

```
python tools/check_pairs.py
```

It prints how many pairs are good, how many were rejected (reasons are in
`model/pairs_rejected.jsonl`) and how many plans still have fewer than 3
paragraphs. It also writes:

- `model/train_data/data00.json`: plans held back for scoring;
- `model/train_data/data01.json` onwards: the training data;
- `model/vocab.txt`: every word the pairs use, which the prototype later uses
  to spot garbled output.

Repeat steps 2 and 3 until no plan is thin and nothing is rejected.

## 4. Tokenise in llama2.c

You already have `llama2.c` next to `topic_model`, with its packages installed.
Clear the old data first, or old and new get mixed:

```
cd ..\llama2.c
del data\TinyStories_all_data\*.json
rmdir /s /q data\tok1024
copy ..\topic_model\model\train_data\*.json data\TinyStories_all_data\
python tinystories.py train_vocab --vocab_size=1024
python tinystories.py pretokenize --vocab_size=1024
```

- If `rmdir` says the folder does not exist, carry on.
- When `train_vocab` asks whether to delete `data\tiny.txt`, answer `y`.
- Do not run the `download` stage; it fetches a dataset you are replacing.

If you ever set this up on a new machine: `git clone
https://github.com/karpathy/llama2.c` next to `topic_model`, then
`pip install numpy torch sentencepiece tqdm requests` (not the
`requirements.txt`, which pins versions too old for a new Python), then
`mkdir data\TinyStories_all_data`.

## 5. Train the 5M model

Type this on one line:

```
python train.py --vocab_source=custom --vocab_size=1024 --dim=256 --n_layers=6 --n_heads=8 --n_kv_heads=4 --max_seq_len=384 --batch_size=32 --dropout=0.1 --compile=False --eval_interval=250 --max_iters=4000 --device=cpu --dtype=float32
```

- About 5 million parameters by my arithmetic: roughly 20 MB while training and
  about 5 MB once stored as 8-bit numbers.
- Do not add `--init_from=resume` on the first run: the tokenizer and the model
  size are new, so it must start from nothing.
- With an NVIDIA card use `--device=cuda`; it is many times faster.
- `--dropout` is from memory. The settings and their names are listed at the
  top of `train.py`; check there if it is refused.
- Expect it to be several times slower per step than the small model was. On
  your CPU that may mean a few hours in total. I have not measured it.

Reading the log, as before:

- Every 250 steps it prints `train loss` and `val loss`. Both should fall.
- `val loss` is the one that matters: it is measured on plans the model has
  not practised on.
- Stop with Ctrl+C when `val loss` has stopped falling for two checks in a row,
  or starts to rise while `train loss` keeps falling. That is the model
  starting to memorise instead of learn.
- As I remember the script, a checkpoint is saved to `out\` each time `val loss` improves, so stopping
  late costs time but not quality. To continue a run you stopped, repeat the
  command with `--init_from=resume` added.

The small model reached a `val loss` of about 0.35. A larger model on more and
cleaner pairs should end lower, but the score in step 7 is the real test.

## 6. Build the runner and try one plan

```
python tokenizer.py --tokenizer-model=data/tok1024.model
build_msvc.bat
.\run.exe out\model.bin -z data\tok1024.bin -t 0.6 -n 256 -i "tone=friendly pron=it open=yes | a define/full: SUBJECT CATEGORY-a DETAIL-a =>"
```

It should print the plan followed by a sentence with `[SUBJECT]`,
`[CATEGORY-a]` and `[DETAIL-a]` in it. If there is no `out\model.bin`,
`export.py` makes one from `out\ckpt.pt` (see the llama2.c README).

## 7. Score the model

```
cd ..\topic_model
python tools/score_model.py
```

Runs the model on the held-back plans and writes `model/score_report.txt`: the
share of outputs that pass, why the others failed, and each passing output
filled with real values so you can read it.

The check is strict. An output passes only if every placeholder is there
exactly once, the wording fits the kind of fact (a death is not worded as a
birth), every word is a real word from the pairs, and nothing is repeated.

- Below about 85 percent: more training or more pairs for the kinds that fail
  most (the report lists them).
- A high score but dull or odd writing: the pairs are the cause. Improve the
  brief, have the weak tone rewritten, and retrain.

Read thirty of the passing outputs yourself. The score says they are correct;
only you can say whether they sound right.

## 8. Use it in the prototype

```
python prototype.py
> /model on
> /debug
> tell me about denmark
```

With `/debug` on, a line such as `[wording: model, template]` shows who wrote
each group of sentences. `template` means the model's output failed the check
twice and the templates stepped in, so a wrong sentence never reaches the user.

To make it the default, set `"on": true` in `language/model.json`. The command
the prototype runs is in that file too; it expects `llama2.c` next to
`topic_model`.

What the model words: answers of several sentences ("tell me about X", "more",
"is X big"). Where a topic file has written a sentence itself, that sentence is
used as it is and the model only joins it to its neighbours. Single facts,
comparisons, yes/no answers, small talk, reactions and the transitions into a
second fact are done by the `language` folder, not by the model.

## Testing the wiring before a model exists

Set `"command"` in `language/model.json` to
`["python", "tools/stand_in_model.py", "-i", "{prompt}"]`, then do step 8.
The stand-in writes dull sentences on purpose; it only proves the path works.
Put the real command back afterwards.

## When to do this again

Only when the list of sentence kinds changes, which means a change to the
`language` folder or the plan format in `prototype.py`. New topics and new
`.knowledge` sets never require it.
