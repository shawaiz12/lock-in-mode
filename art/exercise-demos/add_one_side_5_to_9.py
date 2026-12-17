"""Adds the one-side demos from batches 5a to 9b to art/exercise-demos/one_side.json.
Run once from the repo root, before export_app.py:   python3 art/exercise-demos/add_one_side_5_to_9.py
Safe to run twice (slugs already in the file are skipped). Keeps the file's existing shape (a list of slugs, or an
object holding that list)."""
import json, os, sys

NEW = ["shadow-boxing", "band-external-rotation", "band-concentration-curl", "band-split-squat", "band-kickback",
       "band-leg-extension", "band-pallof-press", "barbell-lunge", "bayesian-cable-curl", "cable-lateral-raise",
       "cable-kickback", "cable-woodchop", "single-leg-leg-press", "smith-machine-split-squat"]

path = os.path.join("art", "exercise-demos", "one_side.json")
if not os.path.exists(path):
    sys.exit(f"{path} not found: run this from the repo root")
data = json.load(open(path))

if isinstance(data, list):
    target = data
elif isinstance(data, dict):
    lists = [k for k, v in data.items() if isinstance(v, list)]
    if len(lists) == 1:
        target = data[lists[0]]
    elif all(isinstance(v, bool) for v in data.values()):
        target = None
    else:
        sys.exit("one_side.json has a shape this script doesn't know; add the slugs by hand: " + ", ".join(NEW))
else:
    sys.exit("one_side.json has a shape this script doesn't know; add the slugs by hand: " + ", ".join(NEW))

added = []
for s in NEW:
    if target is None:
        if s not in data:
            data[s] = True; added.append(s)
    elif s not in target:
        target.append(s); added.append(s)

with open(path, "w") as f:
    json.dump(data, f, indent=2)
    f.write("\n")
total = len(data) if target is None else len(target)
print(f"added {len(added)} slugs; one_side.json now lists {total}")
