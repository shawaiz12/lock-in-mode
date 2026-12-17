# 0046 · Focus blocks and the Pro freeze bank (Lock In Pro)

Date: 2026-12-17 · Status: accepted · Builds on 0014–0017 (the plan generator and blocks),
0034 (the weekly streak and freezes), 0041 (Lock In Pro)

## Context
The free vs Pro split (2026-12-08) puts **new program styles** and **extra streak freezes**
in Pro, with two rules: nothing free today becomes Pro (bro split and push pull legs stay
free), and freezes are earned, never bought, with no loss or fear in the words.

Program styles come in three stages: focus blocks (this one), then change or build your own
split (0047), then skill tracks and build-your-own finishers.

What the code already had: plans are 5-week blocks (4 build-up weeks + 1 recovery week)
built by a pure generator (`training/sessions.py` `build_block`) from movement-slot
templates; a block is rebuilt from the same inputs when rungs or swaps change
(`rebuild_pending`). The streak isn't stored: `training/week.py` replays the trained
workouts every time and works out freezes on the way (1 per 4 kept weeks, max 2).

## Decision (Shawaiz's picks, all recommended)
1. **A focus block = the same routine plus extra hard sets for one area.** Six focuses: arms
   (biceps + triceps), shoulders, chest, back, glutes, legs (quads + hamstrings). Balanced
   (no focus) stays the usual plan for everyone.
2. **Picked at the start of a block only.** From "Block complete" on Home ("Pick a focus for
   block 3 ›", a Pro placement already) and Settings → Your plan → "Focus block". The pick
   is saved for the NEXT blocks; the block in progress keeps its sets (no rebuild mid-block).
   It stays picked block after block until changed.
3. **Free users see every choice** with what it adds to their own plan and a "Pro" tag
   (try-on style, like the wardrobe). Picking one shows one plain line ("Focus blocks are part
   of Lock In Pro. You can look at every choice for free.") and "See Lock In Pro ›". No
   missing-out words.
4. **The bigger freeze bank: Pro holds 4** (free stays 2). Earning is unchanged (1 per 4
   kept weeks, used by themselves). If Pro ends with more than 2 held, they are **kept until
   used**; earning starts again once fewer than 2 are left.

## The focus rules (`training/focus.py`, pure)
The builder builds the block as always; each build-up week then gets the focus's extra sets:

- **How many:** up to 6 a week; 4 for beginners and low-intensity users. One set at a time,
  round by round over the sessions that already train the focus, never more than 3 in one
  session. Only on exercises whose primary muscle is the focus. Exercises never change:
  same routine, same slots, same picks, every head still trained.
- **Weekly volume (KB section 3, "Weekly volume by level"):** a set counts 1 for its primary
  muscle and 0.5 for each secondary one. The focus muscle stays at or under the top of its
  level's range (beginner 10, some experience 14, experienced 18); a muscle that only helps
  (triceps on a bench press) stays under the KB's hard ceiling of 20. Low-intensity and
  stay-active users keep their gentle range (6): their limits come first.
- **Sets per exercise (KB):** at most 3 for beginners and gentle users, 4 for some
  experience, 5 for experienced.
- **Time (KB section 9):** a session never runs past the minutes they chose. With no room, one
  set moves from the lowest-priority exercise of another muscle that has more than 2 sets,
  so the session takes the same time. Otherwise that session adds nothing.
- **Never:** the recovery week (it stays the same lighter week), circuits (rounds are shared),
  the strength test's open sets.

The plan stores its focus (`plans.focus`), fixed when the block is built: the profile's
`focus` if the user is Pro at that moment. Rebuilds (`rebuild_pending`) use the plan's own
focus, so a swap or a new rung never adds or drops the extra sets, even if Pro ended since.
`profiles.focus` is not a plan answer (`PlanAnswers`), so changing it never makes the plan
"out of date".

**What each choice adds is worked out, not promised.** `GET /me/focus` builds the user's next
block balanced and with each focus (exactly as `POST /plans` would) and reports the fewest
extra sets of the four build-up weeks. Under 2 a week, a focus is `fits: false`: the app lists
it under "No room in your plan right now" and `PUT` refuses it (409 `focus_doesnt_fit`).
This is honest about the KB caps: on upper/lower for "some experience", back and shoulders
already sit at the top of their weekly range (rows and presses count for them too), so those
focuses don't fit there, while arms adds 6 and legs 5. Stamina circuits fit none.

## The freeze bank (`training/week.py`)
`summarize` takes `pro_in_week(monday)`: Pro at the END of that week (Sunday midnight on the
user's calendar; for the week in progress, now). The cap a freeze is earned under is the cap
in force that week, and earning is `held + 1 if held < cap` (never `min(cap, held + 1)`, which
would take freezes away). So: earn 4 as Pro → Pro ends → still 4 → missed weeks use them →
at 1 left, earning starts again up to 2. Every pass counts for the weeks it covered, ended
ones too (`services/week.py` `pro_in_week` reads all `pro_passes`). `GET /me/week` gains
`freeze_cap` (2 or 4, now).

## API
- `GET /me/focus` (free): `{focus (saved, null = balanced), current (this block's), pro,
  choices: [{focus, muscles, extra_sets, fits}]}`. 404 `profile_not_found` before onboarding.
- `PUT /me/focus {focus | null}` (**Pro**: added to `test_only_what_pro_adds_needs_pro` on
  purpose). 403 `pro_required`; 409 `focus_doesnt_fit`. Event `focus_picked {focus}` on change.
- `PlanRead.focus`; `WeekRead.freeze_cap`. Export carries `profiles.focus` and `plans.focus`.
- Migration (his, autogenerate): `add_column` `plans.focus` and `profiles.focus`.

## App
- `/focus-block?from=` (route name longer than "plan", see 0041): intro, "A focus starts with
  your next block. This block keeps its sets.", "This block: Arms focus." when there is one,
  Balanced + the fitting choices ("+6 sets a week · Biceps and triceps", "· Pro" when free),
  then the no-room ones as one muted line. Pro: "Use it for block 3" (disabled until changed
  and offline). Free with a focus picked: the locked line + "See Lock In Pro ›" (placement
  from `from`: block_complete or settings).
- Home: "Your plan · block 2 · 5 weeks · Arms focus"; on block complete, under "See how this
  block compares ›": "Pick a focus for block 3 ›" / "Block 3’s focus: Arms ›" (online only).
- Settings → Your plan → "Focus block" (Balanced / Arms; Balanced without Pro).
- `freezeLine` says any count ("4 freezes ready…"; it said "2" for anything above 1).
- Pro screen FEATURES: "Focus blocks" and "A bigger freeze bank" ready; one "Coming soon"
  left: "More program styles" (skill tracks and your own split).

## Retention check
- Autonomy over the plan helps adherence; the cap keeps it from becoming junk volume or
  soreness that makes people quit. Every muscle is still trained; the recovery week stays.
- Mid-block changes were left out on purpose: a block is a promise ("sets stay flat within a
  block", ADR 0019), and rebuilding it would reset what they're progressing on.
- Showing "No room" instead of hiding a choice is honest and explains why (their plan already
  trains it near the maximum). Offered later: a focus that adds a focus exercise (a new slot)
  for plans where sets alone have no room.
- Freezes: Pro only raises the cap; nothing is ever taken away; no loss or fear words (a test
  guards the Pro words).

## Checks
Backend: `tests/training/test_focus.py` (worked examples + a sweep of 4 goals × 3 levels × gym
and home × 2–5 days × 3 lengths per focus: weekly volume, sets per exercise, time, recovery
week, same exercises, donors never below 2), freeze-bank cases in
`tests/training/test_week_and_bests.py`, `tests/api/test_focus.py` (picker, Pro only, next
block only, rebuild keeps the focus, Pro ending, no-room 409, balanced, freeze cap, Pro at the
end of each week). Mobile: `features/focus/words.test.ts`, `src/focus.test.tsx` (real screens:
block complete free and Pro, Settings, offline, a bank of 4 on Home). Mutation checks: 25 of
25 caught.

## Not done
- Skill tracks, build-your-own finishers, change/build your own split (0047).
- A focus exercise (new slot) when sets alone don't fit.
- No Playwright look this stage (standard `Choice` rows and `TextButton`s).
