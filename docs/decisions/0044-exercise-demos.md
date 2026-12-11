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
  purpose); side lunge and shoulder taps show both sides in their loop.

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
