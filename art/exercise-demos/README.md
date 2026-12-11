# Exercise demos

Looping key-pose demos (2–4 stills per exercise) drawn by code from form rules, so every still is
measured and must pass its checks before it ships. The rules for each exercise live in the project doc
`lock-in-mode/exercise-form-cards.md` and in the specs below.

## Status (2026-12-11)
72 of the 257 seed exercises have a demo; every one passes all its checks (2,689 checks in total).
- Batch 1: 33 bodyweight home moves (29 side view + side lunge, archer push-up, shoulder taps, bicycle crunch)
- Batch 2a: 19 standing and seated dumbbell arm/shoulder moves
- Batch 2b: 11 lying, inclined and rowing dumbbell moves
- Batch 2c: 9 dumbbell leg moves
Next in the plan: pull-up bar and hanging (9), then resistance bands (34), then gym machines and barbells (68).

## Layout
```
art/exercise-demos/
  engine/        the drawing engine and every exercise spec (rules + checks)
    model.py, draw.py, batch1.py, run.py      2D side-view engine + batch 1
    model3d.py, rig.py, zdraw.py, draw3d.py   3D IK rig (hard joint limits) + depth-buffer renderer
    front.py, rigx.py                          shared 3D checks; side lunge, archer push-up, shoulder taps, bicycle crunch
    b2a.py, b2b.py, b2c.py                     dumbbell batches 2a / 2b / 2c
    paths.py                                   output folder (out/ by default, or DEMO_OUT)
    tile.py, tile2.py, handzoom.py, diag.py    review helpers (contact strips, hand close-ups, part overlap finder)
  export_app.py  copies finished demos into the app (WebP frames + manifest + generated frames.ts)
  out/           rendered demos: result.json (every check) + the 800 px GIF the export reads.
                 Committed (~7 MB) so either PC can export without re-rendering.
```

## Re-render and export
Needs Python 3.11+, numpy, scipy, Pillow, opencv-python-headless, PyYAML and `rsvg-convert`
(librsvg) for the 2D batch.
```
cd art/exercise-demos/engine
python run.py                 # batch 1 side view (or: python run.py push-up squat …)
python rigx.py side-lunge archer-push-up plank-shoulder-taps
python b2a.py   python b2b.py   python b2c.py      # each takes slugs too
cd ../../.. && python art/exercise-demos/export_app.py
```
Each run prints `passed/total` per exercise and writes `out/<batch>/<slug>/` (GIF + result.json).
`export_app.py` only exports exercises that pass every check.

## Rules that every new exercise must keep
Shared checks run on every still: joints inside their hard ranges, planted hands/feet don't slide or turn,
bone lengths hold, nothing through the floor or props (torso included), clothes cover the body, back flat
unless the move curls, head neutral (unless the app's own cue says otherwise), no body part through another,
toes forward, balance over the feet. Read the "rules learned" sections of the form-cards doc before adding a
batch: every mistake found so far is now a numbered check.
