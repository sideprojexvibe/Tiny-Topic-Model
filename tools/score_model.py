"""Step 6. Score the trained model on the plans it never saw.

    python3 tools/score_model.py            the held-back plans (model/val_plans.jsonl)
    python3 tools/score_model.py --all      every plan
    python3 tools/score_model.py --limit 50

Runs the model program from language/model.json on each plan, checks the
output with the same checker the prototype uses, and writes the pass rate and
filled-in samples to model/score_report.txt.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import prototype as p  # noqa: E402

args = sys.argv[1:]
name = "plans.jsonl" if "--all" in args else "val_plans.jsonl"
limit = int(args[args.index("--limit") + 1]) if "--limit" in args else None
with open(os.path.join(HERE, "model", name), encoding="utf-8") as f:
    rows = [json.loads(line) for line in f][:limit]

passed, lines, reasons = 0, [], {}
for n, row in enumerate(rows, 1):
    text = p.run_model(row["plan"])
    if text is None:
        sys.exit(f"The model program did not run. Check 'command' in language/model.json:\n  {p.MODEL['command']}")
    problems = p.check_wording(row["plan"], text)
    passed += not problems
    for why in problems:
        key = why.split("]")[-1].strip() if why.startswith("[") else why
        reasons[key] = reasons.get(key, 0) + 1
    lines.append(f"PLAN   {row['plan']}\nMODEL  {text}\n" + (
        f"FILLED {p.finish(text, row['example'])}\n" if not problems else f"FAILED {'; '.join(problems)}\n"))
    if n % 25 == 0:
        print(f"  {n}/{len(rows)} ...")

rate = 100 * passed / max(1, len(rows))
summary = f"{passed} of {len(rows)} outputs passed the check ({rate:.1f}%)."
report = os.path.join(HERE, "model", "score_report.txt")
with open(report, "w", encoding="utf-8") as f:
    f.write(summary + "\n\nWhy outputs failed:\n")
    for why, count in sorted(reasons.items(), key=lambda kv: -kv[1]):
        f.write(f"  {count:5d}  {why}\n")
    f.write("\n" + "\n".join(lines))
print(summary)
print(f"Samples and reasons: {report}")
