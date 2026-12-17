# Exercise demos

Looping key-pose demos (2–4 stills per exercise) drawn by code from form rules, so every still is
measured and must pass its checks before it ships. The rules for each exercise live in the project doc
`lock-in-mode/exercise-form-cards.md` and in the specs below.

## Status (2026-12-12)
135 of the 257 seed exercises have a demo; every one passes all its checks (5,566 checks in total).
- Batch 1: 33 bodyweight home moves (29 side view + side lunge, archer push-up, shoulder taps, bicycle crunch)
- Batch 2a: 19 standing and seated dumbbell arm/shoulder moves
- Batch 2b: 11 lying, inclined and rowing dumbbell moves
- Batch 2c: 9 dumbbell leg moves
- Batch 3: 9 pull-up bar and hanging moves + spider curl + goblet squat (wall-mounted bar, band and towels drawn as rods)
- Batch 4a: 14 standing home moves with no gym kit (calf raises, wall sit, hinges; water bottles, a backpack and shopping bags as loads)
- Batch 4b: 14 floor and side moves (wide, pike, feet-elevated pike and wall handstand push-ups; superman and face-down raises; bird dog; side planks; Russian twist)
- Batch 4c: 9 table, chair and sliding moves (table rows, bench dip, triceps extension on a table, sliding leg curls, assisted Nordic curl, assisted sissy squat)
- Batch 4d: 15 warm-up and cool-down moves (mobility drills and held stretches)
Next in the plan: the remaining no-equipment moves (27 conditioning), then resistance bands (33) and gym machines and barbells (62).

## Layout
```
art/exercise-demos/
  engine/        the drawing engine and every exercise spec (rules + checks)
    model.py, draw.py, batch1.py, run.py      2D side-view engine + batch 1
    model3d.py, rig.py, zdraw.py, draw3d.py   3D IK rig (hard joint limits) + depth-buffer renderer
    front.py, rigx.py                          shared 3D checks; side lunge, archer push-up, shoulder taps, bicycle crunch
    b2a.py, b2b.py, b2c.py                     dumbbell batches 2a / 2b / 2c
    b3.py                                      pull-up bar and hanging batch 3 (+ spider curl)
    b4a.py                                     standing home moves, batch 4a
    b4b.py                                     floor and side moves, batch 4b
    b4c.py                                     table, chair and sliding moves, batch 4c
    b4d.py                                     warm-up and cool-down, batch 4d
    paths.py                                   output folder (out/ by default, or DEMO_OUT)
    tile.py, tile2.py, handzoom.py, diag.py    review helpers (contact strips, hand close-ups, part overlap finder)
  export_app.py  copies finished demos into the app (600 px WebP frames at QUALITY 75 + manifest + generated frames.ts);
                 all 257 = 5.4 MB, and demos.test.ts fails the build over 6 MB
  one_side.json  demos drawn on one side only on purpose; the app says "One side shown · switch sides"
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
python b2a.py   python b2b.py   python b2c.py   python b3.py   python b4a.py   python b4b.py   python b4c.py   python b4d.py      # each takes slugs too
cd ../../.. && python art/exercise-demos/export_app.py
```
Each run prints `passed/total` per exercise and writes `out/<batch>/<slug>/` (GIF + result.json).
`export_app.py` only exports exercises that pass every check.

**One-side demos.** When a new demo shows one side only (a side plank, a single-leg move, a stretch),
add its slug to `one_side.json` before exporting. The export marks it `one_side` in manifest.json and
`oneSide` in frames.ts, and the app shows "One side shown · switch sides" under it (no app code
change). `mobile/src/features/demos/demos.test.ts` checks that the list, the manifest and frames.ts
agree, and the export stops if the list names a slug that is not in the seed.

## Rules that every new exercise must keep
Shared checks run on every still: joints inside their hard ranges, planted hands/feet don't slide or turn,
bone lengths hold, nothing through the floor or props (torso included), clothes cover the body, back flat
unless the move curls, head neutral (unless the app's own cue says otherwise), no body part through another,
toes forward, balance over the feet. Read the "rules learned" sections of the form-cards doc before adding a
batch: every mistake found so far is now a numbered check.
