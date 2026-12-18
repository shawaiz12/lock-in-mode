# 0048 · Skill tracks (Lock In Pro)

Date: 2026-12-18 · Status: accepted · Builds on 0017 (blocks, the moved test), 0018 (the
strength test), 0019 (progression), 0041 (Pro), 0046/0047 (program styles)

## Context
The third program style. A skill track is a ladder of exercises from the library toward one
move people want ("my first pull-up"). The ladders already exist with demos. A clear next step
and visible progress toward a named goal is one of the strongest retention patterns
(goal-gradient); the risk is making workouts longer than people chose, or a track that
replaces the plan they rely on.

## Decision (his picks)
1. **Tracks:** first pull-up, first push-up, handstand push-up (pistol squat not picked;
   muscle-up later: no muscle-up exercise in the library yet).
2. **Inside the plan** (recommended): the current step's practice sets start the workouts that
   already train that movement. The plan is otherwise unchanged.
3. **Earned with reps** (recommended): the step's target on both sets in 2 workouts → the
   next step opens, with a buddy moment; bigger at the goal.
4. **Up to two tracks at once** (his pick over one).

Claude's guardrails, told before building: never past the minutes they chose (when a workout
can't fit both tracks, it does one and the tracks take turns); the handstand push-up is
closed to a shoulder limit and low intensity (it loads the shoulders overhead).

## The tracks (`training/tracks.py`, pure)
| Track | Movement | Steps (target on each of 2 sets) |
|---|---|---|
| First pull-up | vertical pull | dead hang 30 s → negative pull-up 5 → band-assisted pull-up 6 (home with a band) / assisted pull-up machine 8 (gym) → chin-up 5 → pull-up 5 |
| First push-up | horizontal push | wall push-up 15 → incline push-up 12 → knee push-up 12 → push-up 8 |
| Handstand push-up | vertical push | pike push-up 10 → feet-up pike push-up 8 → wall handstand push-up 5 |

- Steps they can't do with their kit are skipped (no band at home: negative → chin-up). A track
  is closed (`why_not`, plain words) when its last step isn't possible ("Needs a pull-up
  bar."), and the handstand track for beginners ("Opens up once you move past beginner."), a
  shoulder limit and low intensity.
- Practice item: 2 sets, "up to the target" (reps half the target to the target, or the hold
  time), 90 s rest, 1 rep in reserve, `PlannedExercise.track` set.
- A hit = both sets at the target in one finished workout. 2 hits since the step started → the
  next step (or the track is done, and it stops running).

## Inside the plan (`sessions._with_tracks`)
- Only in strength workouts that have the track's movement; never in circuits; never on the
  strength test (a moved test never takes a track set: `_mark_tests` skips them, and rebuilds
  strip them from a test workout); the recovery week practises lighter (1 set).
- First in the main block; the lift after them keeps its warm-up practice sets.
- Never past the minutes: a track that doesn't fit takes the place of the last moves (the "if
  time" ones first), **at most 2 moves a workout, never the first three**; if it still doesn't
  fit, it waits for another workout. With two tracks the order turns each strength workout, so
  when only one fits they take turns. A focus (0046) never adds to track sets.
- Built in only while Pro (`plans.tracks_for_build`), with the step they're on now: starting,
  stopping and earning a step rebuild the workouts still to do (`rebuild_pending`); workouts
  already started keep their rows.

## Storage
- `skill_tracks` (PK user_id + track; step slug, active, started_at, step_started_at,
  done_at; CASCADE, in "Download my data", in the account-deletion test).
- `planned_exercises.skill_track` (nullable): which rows are a track's sets.
- `step_started_at` is the database's clock (a workout's start, or now() when started), never
  the app's: hits count workouts started since then.
- Migration (his, autogenerate): `create_table skill_tracks` + `add_column
  planned_exercises.skill_track`.

## API
- `GET /me/tracks` (free): each track's steps (name, reps/seconds, sets), `why_not`, `active`,
  `step`, `step_number`, `hits` of `hits_needed`, `done_at`; `pro`, `max_active` (2).
- `PUT /me/tracks/{track} {step | null}` (**Pro**, in `test_only_what_pro_adds_needs_pro`):
  start or go on, from a step or where they were (finished: start again from the first);
  409 `track_not_available`, 409 `too_many_tracks`. Event `track_started`.
- `DELETE /me/tracks/{track}` (free): stop; the step is kept.
- `SessionResult.tracks`: `[{track, step_from, step_to | null, step_number, steps, done}]`.
  Event `track_stepped`. `PlannedExerciseRead.skill_track`.

## App
- `/skill-tracks` (Settings → Your plan → "Skill tracks"; Home's card): a card per track with
  its steps and targets, where they are ("Step 2 of 4 · Incline push-up · 1 of 2 workouts at
  12 reps"), Start → "Start from" (their step or any step) → "Start this track", "Stop this
  track", "Two tracks are running. Stop one to start this one.", `why_not` lines. Free: "See
  Lock In Pro ›".
- Home: a "Skill tracks" card only while one runs.
- Player: "Push-up track · aim for 12 reps on both sets" on a track's sets (the demo card works
  as for any exercise).
- Finish screen: a card per moment ("Step 4 of 4 unlocked" · "Push-up is next: 2 × 8 reps."; done:
  "First push-up: done" · "Push-up, 8 reps twice. That's the move. It's yours."). The buddy:
  a step earned = fist pump; a finished track = the level-up jump (a new stage or comeback
  still wins).
- Pro screen FEATURES: "Skill tracks" ready; nothing says "Coming soon" any more.
- Whole-app tests now mock `getTracks` by default (Home's card asks on every load).

## Checks
Backend `tests/training/test_tracks.py` (who can start which, kit skips, hits, next/last
step, practice items, only workouts with the movement, never the test, recovery lighter,
never past the minutes, turns, both with time, not in circuits, focus never adds, lift keeps
its practice, at most 2 moves replaced) and `tests/api/test_tracks.py` (free look, Pro start,
stop free, sets in the workouts to do, two at most, closed tracks and steps, earning and
finishing with events, falling short, the finish moment, stopping keeps the step, Pro ending,
a moved test). Mobile: `features/tracks/words.test.ts`, `src/tracks.test.tsx`, finish-screen
moments in `src/week.test.tsx`. Mutation checks: 25 of 25 caught.

## Not done
- Muscle-up and pistol squat tracks; changing a step's target; a track's history graph.
