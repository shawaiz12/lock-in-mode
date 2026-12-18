# 0049 · Deeper split days, triceps and biceps apart, day lengths, no push-ups as gym lifts

Date: 2026-12-18 · Status: accepted; depth amended by 0050 (by goal and level) · Fixes 0047 (build your own split) after his phone test ·
Builds on 0014 (templates), 0016 (exercise picker), 0022 (safety limits), 0048 (skill tracks)

## Context
He built chest + arms, back + arms, legs, shoulders + arms and found three problems:
1. **Too few moves.** An area got about 2 moves a day, so a chest day felt like half a
   chest day. He wants 4-5 moves for a big muscle and 2-3 for arms, at least 3 sets each.
2. **"Arms" was one area.** He couldn't put triceps with chest and biceps with back.
3. **Push-ups and pull-ups as main lifts at the gym.** At the gym they belong in warm-ups,
   finishers and skill-track practice.

## Retention check (told him before building)
- Beginners: 5 moves × 3-4 sets is 15-20 hard sets for one muscle in a workout, about
  double the KB's beginner range of 6-10 a week; new lifters get the worst soreness and early
  soreness is a top reason people quit. Recommended: 2 sets in block 1. **His call: the same
  sets as everyone, beginners lift lighter** (they already keep 3 reps in the tank).
- Long days: a deep day can run 60-75 minutes, past the time many pick. Recommended (his
  pick): show each day's length in the builder and offer the time that keeps it whole.
- Kept as a safety rule, not a training preference: people with a "yes" on the safety check
  (ADR 0022) stay at 2 sets a move.

## Decision
1. **Six areas:** legs, chest, back, shoulders, triceps, biceps (`SplitArea`). A split saved
   with "arms" before this still loads: `split.from_saved` reads it as triceps and biceps
   (no migration: the days are JSON text).
2. **Depth by how many big areas share the day** (`split.depth`, every level the same):

   | Big areas on the day | Each big area | Triceps / biceps |
   |---|---|---|
   | 1 (or none) | 5 | 3 |
   | 2 | 3 | 2 |
   | 3 or more | 2 | 2 |

   E.g. chest + triceps 5 + 3; shoulders + triceps + biceps 5 + 3 + 3; chest + shoulders +
   triceps 3 + 3 + 2; an upper day 2 each. Legs days also get calves, every day ends with
   core, both if time.
3. **Sets** (`Slot.sets`, used by `sessions._numbers`): 4 on a big area's first move, 3 on
   every other move (calves and core too), every level. Low-intensity users: 2.
4. **An area on more than one day** gets about 1.5 days' worth a week (`REPEAT_SHARE`),
   shared out, at least 2 a day; its first move (flat press, pulldown, squat) every day, the
   rest rotate so every head comes up in the week.
5. **Where:** their own split, and the push/pull/legs days of PPL and UL+PPL and every bro
   split day (`routine._deepen`, `split.DEEP_ROUTINES`). PPL shoulders follow their shoulder
   day (`split.deep_areas`). Full body and upper/lower keep their templates.
6. **Time:** the plan still never runs past their minutes. When it must cut, it drops the
   last moves round-robin (each area keeps its first longest) and never cuts a move below 3
   sets on these days (`_fit` `set_floor`). `Workout.left_out` counts what was cut.
   `training/day_length.py` builds the first week at no limit (each day's full length) and
   at their time (cut or not), and finds the shortest time choice that keeps every day whole.
   - API: `POST /me/split/check` week days carry `minutes` + `cut`, the check `cut`,
     `fits_in`, `minutes_per_session`; `GET /me/split` options carry `longest_minutes`,
     `cut`, `fits_in`; `PUT /me/split` and `PUT /me/split/custom` take an optional
     `minutes_per_session` (left out = keep; null = no limit) that saves with the split.
   - App: "Mon · Chest and triceps · about 59 min"; when cut: "Some days need more than your
     45 minutes, so their last moves get cut. With 60-minute workouts, every day stays
     whole."; the sheet offers "Save with 60-minute workouts" first, then "Save and keep 45
     minutes". Ready-made options say "days up to about 62 min (you picked 45)".
7. **Gym lifts use kit** (`picker.GYM_WEIGHTED_ONLY`): at the gym, horizontal and vertical
   presses, vertical pulls and chest flies come from weighted exercises only. At home
   push-ups and pull-ups are still the lifts; HIIT intervals and skill tracks may use them.
8. **Picker:** a slot whose right picks are all used today takes its fallback movement
   (a beginner's third chest press becomes a third fly) instead of being skipped.
9. Day titles: all six areas "Whole body", the five upper ones "Upper body", any other five
   "Whole body, no back". The "once a week" tip reads "Legs, chest and back once a week".

## Known effects
- Focus blocks (0046) add sets only below the level's weekly top; on these deep days most
  focuses will say there's no room.
- Beginners can't pick PPL or bro (0047); they get deep days only through their own split.

## Tests
`tests/training/test_split.py` (depth by day crowding, sets, beginners same, low intensity
2, PPL and bro deep, shoulder day, short days never under 3 sets, saved "arms", gym lifts,
titles), `tests/api/test_split.py` (day lengths, saving with a new time, ready-made with a
new time, saved "arms"), mobile `features/split/words.test.ts` and `split.test.tsx`.
27/27 mutation checks caught.
