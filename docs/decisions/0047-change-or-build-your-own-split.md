# 0047 · Change your split, or build your own (Lock In Pro)

Date: 2026-12-18 · Status: accepted · Builds on 0014 (routine), 0017 (blocks), 0022 (beginner
cap), 0043 (change my answers), 0046 (program styles)

## Context
Shawaiz's idea (2026-12-17): let users change their split ("upper/lower on 4 days → chest ·
back · legs · shoulders + arms"). Until now the routine came only from the answers
(`training/routine.py`), with one opt-in (the bro split on Home).

Retention check (done before building): autonomy over the plan helps people stick with it,
and "I don't like my plan" is a churn moment, not a paywall moment. But free-form splits risk
skipped muscles, no recovery and too many hard days for beginners (soreness, injury, quitting),
and break the "every head trained" rule. Hence ready-made switches stay free and inside the
rules, and their own split is a guided builder with a plan check.

## Decision (his picks, all recommended)
1. **Switching to another ready-made split is free**, only between splits the rules allow for
   their goal, days, time, kit and level.
2. **Building your own split is Pro** (a new program style). Per day they pick areas; the app
   still picks the exercises, sets and progression.
3. **The plan check blocks only three things:** a muscle group missing from the week; the same
   muscle hard on back-to-back days; more hard days than their cap. Everything else is a tip
   ("Chest once a week: twice usually grows faster"). No shame words.
4. **Beginners may build too**, with the beginner cap (3 hard days, ADR 0022) and a tip that
   full body usually works best at their level.

## Ready-made switches (`routine.split_options`, free)
- Only for build muscle and strength, some experience or more, no low-intensity flag, 4–6
  days, sessions over 20 minutes. Everyone else's week has one right shape (beginners and
  low intensity: 3 hard days of full body; short sessions; 2–3 days; goals that set the week:
  lose fat, stamina, stay active) and the screen says so.
- Options: full body (3 hard days + easy days), upper/lower (4: U L U L; 5: U L FB U L; 6:
  U L ×3), upper/lower + push pull legs (5 days, PPL allowed), push pull legs (6 days, PPL
  allowed: pulling kit, 30+ minutes, not the strength goal), bro split (`bro_split_available`).
- `profiles.split` (RoutineKind, null = ours). `choose_routine` uses it when it is still one of
  their options; otherwise (they changed days, moved level…) ours, silently, and it waits.
- Picking bro split sets `prefers_bro_split` (and anything else clears it), so Home's old
  bro-split pair and the new screen never disagree. Home's pair now shows only while the week
  is upper/lower+PPL or bro split, and an answer saved there clears `split`.

## Their own split (`training/split.py`, Pro)
- A day = areas: legs, chest, back, shoulders, arms (or an easy day: a walk). As many days as
  they train. Each area brings its slots (every head: legs = squat, hinge, single-leg, leg curl,
  bridge, calves; chest = flat, incline, low fly; back = vertical pull, mid-back row, lower and
  upper traps, lower back; shoulders = press, lateral raise, rear delt; arms = both biceps and
  both triceps heads), done big-first with arms last (triceps after chest, biceps after back).
  Core is added at the end of each day if there is time.
- **Weekly, not daily:** an area on N days gets a share each day (chest twice: 2 moves a day,
  all 3 chest heads across the week), so volume stays about one full day of that area a week.
- **Short sessions:** slots drop round-robin across areas (`keep`), so each area keeps its
  first move longest; the usual time fit (KB section 9) applies.
- The days are laid out with the same layout rules as every routine (`lay_out_week`); the app
  may move days, and the builder shows the week it would lay out.
- Stored as `profiles.custom_split` (areas per day) and `profiles.split = custom`. Used when a
  block is built **while Pro** and the saved days are for the days they train now and pass the
  check (`choose_routine(..., own_split=)`). A block built with it keeps it (rebuilds use
  `plan.routine_kind == custom`), even after Pro ends; the next block is then ours/their
  ready-made pick, and their own split waits for Pro.
- Workouts are `SessionKind.custom`, titled by their areas ("Chest, shoulders and arms").
- Saving starts a new block now, like changing an answer (ADR 0043).

`PlanAnswers` carries `split` and `custom_split`, written to `generated_from` **only when
set**, so every plan built before stays equal to its answers (a test guards it).

## API
- `GET /me/split` (free): current routine, `split`, `options` (each with its week of session
  kinds), `can_build`, `custom`, `start_from` (their own split if it fits, else this week as
  areas), `custom_fits`, `days_per_week`, `pro`.
- `PUT /me/split {split | null}` (free): 409 `split_not_available` outside `options` (incl.
  `custom`). Finishes an open workout, then a new block. Event `split_changed`.
- `POST /me/split/check {days}` (free): `ok`, `problems` (missing_area · back_to_back ·
  too_many_hard_days · wrong_days · goal_sets_the_week), `tips`, `week` (weekday + title).
- `PUT /me/split/custom {days}` (**Pro**, added to `test_only_what_pro_adds_needs_pro`): 409
  `split_check_failed` with the first problem as detail; else saved, new block, event.
- Migration (his, autogenerate): `add_column` `profiles.split` and `profiles.custom_split`.

## App
- Home: "Change my split ›" under the routine name (build muscle and strength only).
  Settings → Your plan → "Your split" (this block's routine).
- `/my-split`: "This block: …", Ready-made (Let the app choose (recommended) + options with
  their week "Upper · Lower · Full body · Upper · Lower"), Your own split ("Build your own",
  "Saved · 4 training days" / "Saved for 5 days · you train 4 now", "· Pro" when free).
  "Switch split" → one sheet ("Switch to Upper / lower?", what stays) → new block → Home.
- `/build-my-split`: a card per day with area chips + "Easy day", starting from `start_from`;
  the server check runs on every tap: "✋ …" for problems, "Your week" (Mon · Chest, back and
  arms…), "Tip: …". Pro: "Save my split" (only when the check passes and something changed)
  → one sheet → new block. Free: same screen + "See Lock In Pro ›". Blocked while a workout
  is waiting to send, and offline.
- Pro screen FEATURES: "Your own split" ready; "Skill tracks" is the one "Coming soon".

## Checks
Backend 1273 + new: `tests/training/test_split.py` (options, picks, fallbacks, own split needs
Pro, titles, muscles apart, every head, shares, short days, the three blocks, beginners, tips,
whole block), `tests/api/test_split.py` (screen, free switch = new block, not on offer, bro
sync both ways, check, Pro only, Pro ending + swaps still applied, days changing, old plans
stay current). A random sweep of 1,500 own splits across goals, levels, kit, days and minutes
(passing ones build every block and every focus) and every ready-made option. Mobile:
`features/split/words.test.ts`, `src/split.test.tsx`. Mutation checks: 24 of 24 caught.
Playwright 390×844 light (free) + dark (Pro) of both screens.

## Known limits
- A 20-minute day with 2+ areas can run up to ~20 s over its main-block time: the first three
  moves are never dropped (KB section 9), as for every routine.
- Lose fat, stamina and stay active have no switches or builder (their goal sets the week).
- Not done: changing which weekdays they train; skill tracks; build-your-own finishers.
