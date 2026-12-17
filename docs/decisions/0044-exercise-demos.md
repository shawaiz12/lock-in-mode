# 0044 – Exercise demos in the workout player

**Date:** 2026-12-11
**Status:** Accepted (the buddy wardrobe moves to 0045, new program styles to 0046)

## Context
The player told people what to do in words only: the exercise name, the target, and a
"How to do it" sheet (steps, cues, the common mistake) behind More. Someone who has never
done a Bulgarian split squat has to guess the shape of it from text.

The demos were made in their own chat (project doc `lock-in-mode/exercise-demos-handoff.md`):
a realistic-proportions figure (not the chibi buddy), drawn by code from written form rules,
2–4 key poses per exercise playing in a loop. Every still is measured against its rules
(joint ranges, planted hands and feet, back flat unless the move curls, nothing through the
floor …) and only demos that pass every check are exported. Rules per exercise:
`lock-in-mode/exercise-form-cards.md`.

Status at this ADR: **72 of the 257 exercises** have a demo (2,689 checks, all passing):
33 bodyweight, 19 dumbbell arms and shoulders, 11 dumbbell lying / incline / rows, 9 dumbbell
legs. The other 185 come in later batches (pull-up bar and hanging next, then bands, then
gym machines and barbells).

Checked in the code first:
- The API already sends `slug` on every planned exercise (`ExerciseRef`), and slugs never
  change once released (ADR 0009), so the app looks a demo up by slug. No API change.
- `ExerciseDetail.demo_url` (ADR 0010) exists but is empty for every exercise. It stays as
  it is: these demos are bundled with the app, not fetched (below).
- The player shows one station at a time; the set's numbers and the main action must stay
  in thumb reach (`lock-in-mode/ui-knowledge.md`, workout player).

## Decisions (his picks, 2026-12-11)
1. **Where: the workout player step only.** A swapped-in exercise lands on the same step,
   so swaps are covered. The card sits **below the set's numbers and above the list of sets**,
   so the numbers stay where they were.
2. **Size: a full-width card that loops by itself; tap to pause / play.** "Paused · tap to
   play" shows while paused.
3. **Exercises without a demo yet: a cream card of the same size, "Demonstration coming
   soon".** Retention flag said before choosing: with 72% of the library still waiting, a
   placeholder shows on most steps of a gym workout and can make the app look unfinished.
   His pick stands. To turn the empty card into a next step, it reads "Tap for the steps"
   and opens the existing "How to do it" sheet (UI knowledge: every empty state has a next
   step). Each new batch of demos replaces cards with no app change.
4. **What goes into Git: what the export needs.** That turned out to be all of
   `art/exercise-demos/out/` (`result.json` with every check + the 800 px GIF the export
   shrinks to 600 px WebP frames), about 7 MB, committed so either PC can export without
   re-rendering.

Chosen without a question (said in the decision round):
- **Cream card in both modes:** the frames have a cream (#FFE9BD) background; on black it
  reads as a lit panel, like the buddy's cream sticker border (ADR 0038).
- **Reduce Motion: the first pose, still**, no loop and nothing to pause. **Held positions
  (plank, knee plank, long-lever plank) are always a still.**
- **The archer push-up says "One side shown · switch sides"** (drawn on one side on
  purpose); side lunge and shoulder taps show both sides in their loop. *(Widened
  2026-12-14, see "Update: batches 3 to 4d" at the end.)*

## How it works
- `art/exercise-demos/` is the master copy (like `art/character/`): `engine/` draws and
  checks every exercise; `export_app.py` writes the app's files and is the only way they
  change:
  - `mobile/assets/exercise-demos/<slug>/<n>.webp`: each demo's distinct poses, 600×465.
  - `mobile/assets/exercise-demos/manifest.json`: per demo its frames, the loop
    (`[{frame, ms}]`), checks passed/total and batch; `coming_soon` = every other slug in
    library order. The export now also writes `batch` and no date, so running it twice on
    the same renders gives the same bytes.
  - `mobile/src/features/demos/frames.ts` (**generated, never edited by hand**): `DEMOS`
    with static `require()`s (Metro can only bundle paths it can see), `demoFor(slug)`,
    `DEMO_ASPECT`, `DEMO_BACKGROUND`.
- `features/demos/play.ts` (pure): `demoView(slug)` → loop / hold / coming soon,
  `nextStep`, `frameAt`, `sideLine`, the words.
- `ui/demo.tsx` `DemoCard`: every frame is drawn, stacked, and only the current one is
  visible (swapping the picture would make the phone decode it on the swap and flash). One
  `setTimeout` per step with that step's own time; the player gives it `key={slug}` so a
  new exercise starts its loop from the top. .NET/Unity: an Animator stepping through
  sprite keyframes, each held for its own time.
- **Offline:** the frames are part of the app, so demos work with no signal (ADR 0033).
  On the web app they're in the offline precache too (~2.7 MB more on first install).
- App size: ~2.7 MB of frames today. Every batch adds more; if the whole library ends up
  much bigger than ~10 MB, move them to downloads (the empty `demo_url` field is the place).

## Checks
- `features/demos/demos.test.ts`: every demo is for a library exercise; demos +
  `coming_soon` = the whole library, each once, in library order; frames.ts and the manifest
  agree (paths, loop); every frame file exists at 600×465; every loop step shows a real
  frame for 100–3000 ms and every frame is used; only demos with every check passed ship.
- `features/demos/play.test.ts`: the loop wraps; loop / hold / coming soon; switch sides.
- `ui/demo.test.tsx` (time faked): the push-up steps through 600 / 300 / 600 / 300 ms and
  starts over; a tap pauses where it is and plays on; the plank and Reduce Motion stay
  still with no loop timer; "coming soon" opens the steps; switch sides; the timer stops
  when the card goes.
- `player.test.tsx`: the real player shows the push-up's demo, then on the rest before the
  bench (no demo yet) "Demonstration coming soon", which opens its how-to.

## Not done
- Demos in the workout preview list or the "How to do it" sheet (not picked this time).
- The other 185 exercises (later batches; each is: render → export → commit).
- The buddy demonstrating moves (the demo figure is deliberately not the chibi buddy).

## Update: batches 3 to 4d (2026-12-14)
- 63 more demos (batch 3: pull-up bar and hanging; 4a: standing home moves; 4b: floor and
  side moves; 4c: table, chair and sliding moves; 4d: warm-ups and held stretches). Now
  **135 of 257 have a demo, 122 show "Demonstration coming soon"**, 5,566 checks, all pass.
  Held stretches loop start pose → a 2.2–2.5 s hold frame.
- **"Switch sides" is data now (his picks, all recommended):** 21 of the new demos are drawn
  on one side only, like the archer push-up. All 22 get the same line, "One side shown ·
  switch sides". The list lives with the demo data in `art/exercise-demos/one_side.json`;
  `export_app.py` writes `one_side` into manifest.json and `oneSide: true` into frames.ts,
  and `features/demos/play.ts` `sideLine()` reads `demoFor(slug)?.oneSide`. The hard-coded
  set in play.ts is gone, so a future one-side demo needs a line in the JSON and a re-export,
  no app code change.
- Tests: `demos.test.ts` checks one_side.json (no duplicates, every slug in the library) =
  the manifest's `one_side` demos = frames.ts's `oneSide` demos; `play.test.ts` and
  `ui/demo.test.tsx` cover a side plank, a single-leg hinge and a stretch. Mutation checks
  caught: list changed without re-exporting, `oneSide` hand-removed from frames.ts, the app
  ignoring the flag, the manifest losing a `one_side`, a two-sided demo marked one side; the
  export stops on a slug that isn't in the seed.

## Update: the full library and smaller frames (2026-12-17)
- Batches 5a to 9b (no-equipment conditioning, bands, barbells, cables, machines, dip bars,
  cardio machines, battle ropes, sled, kettlebell) were merged as PR #2 (main `030a9eb`).
  **All 257 exercises have a demo, 0 show "Demonstration coming soon"**, 12,255 checks, all
  pass; 36 demos are one side (14 new ones in `one_side.json`). The "coming soon" card stays
  for exercises added later; three tests that used the barbell bench press as the "no demo
  yet" example now use a made-up slug.
- **Frame size (his pick, recommended):** the 725 frames were 8.3 MB at WebP quality 88
  (`du` showed 11 MB because each small file takes a whole 4 KB disk block; the app download
  carries the 8.3 MB). Measured on all 725 frames: quality 75 = 5.4 MB, quality 65 = 4.9 MB
  (faint smudges on the black outlines), 480 px at quality 75 = 4.1 MB (softer: the card is
  shown about twice 600 px wide on a modern phone), lossless = 24 MB. **Picked 600 px at
  quality 75** (`QUALITY` in `export_app.py`): no visible change on a side-by-side check,
  35% smaller, and the demos stay bundled, so they work with no signal. Moving the frames to
  downloads (`demo_url`) was not picked: it needs hosting, a cache and a "not downloaded
  yet" state mid-workout, for an app-size saving of only 5.4 MB.
- Re-running the export gives the same bytes; manifest.json and frames.ts did not change
  (only the pictures did).
- Guard: `demos.test.ts` "the bundled frames stay inside their size budget" fails over
  6,000,000 bytes (headroom for about 30 more demos). Mutation check: the old quality-88
  frames fail it (8,263,262 bytes).
