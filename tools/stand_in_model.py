"""A stand-in for the model program, to test the wiring before a model exists.

It takes the same arguments as llama2.c's run program, reads the plan after -i,
and prints a plain paragraph that uses every placeholder once. The wording is
deliberately dull. Point 'command' in language/model.json at it:
    ["python3", "tools/stand_in_model.py", "-i", "{prompt}"]
"""
import re
import sys

prompt = sys.argv[sys.argv.index("-i") + 1]
body = prompt.split(" | ", 1)[1].rsplit(" =>", 1)[0]
sentences = []
for part in body.split(" ; "):
    kind, _, names = part.partition(": ")
    slots = [f"[{n}]" for n in names.split()]
    if kind.endswith("say"):
        sentences.append(f"{slots[0]}.")
    else:
        sentences.append("Here " + " goes with ".join(slots) + ".")
print(prompt + " " + " ".join(sentences))
