# 0055 – This week is different

**Date:** 2026-12-28
**Status:** Accepted

## Context
A tester's week didn't fit the app. He was away for a wedding, had 3 days instead of 5, and
trained push, pull and legs on his own, because the only way to say "3 this week" was
Settings → Change my answers → Days. That changes the answer for good and starts a new block,
which is far too much for one trip.

The retention notes say why this matters more than it looks: people quit in the week that
doesn't fit, not in the one that does ("make the first action easy", Source 1), a feature that
feels like losing control hurts (Source 5), and nothing here may shame anyone (principle 4).

The same round of feedback asked for workouts people can edit and for more tracking. Those are
the next two stages (0056 tracking, 0057 editing). This one also fixes the Settings icon.

## Decisions

### 1. Build a week that fits, then the normal plan again (his choice)
"How many workouts this week?" → 1 to 6 → what they'd be, the best one first → one tap.
Answers, block, progress and every later week stay as they are.
- ❌ "Pick which of this week's workouts to do": simple, but it leaves muscles untrained.
- ❌ Both: one more choice on a screen that should take ten seconds.

### 2. What each number becomes (`training/fit.py`)
| Workouts | Recommended | Also |
|---|---|---|
| Some done already, and what's left fits | **What's left** (the areas not trained yet) | the rows below |
| 1 | full body | |
| 2 | full body twice | upper/lower |
| 3 | push pull legs (his pick) | full body |
| 4 to 6 | the split the app gives for those days | the other splits allowed for them |

- Two workouts are full body first: if one falls through, the other still trained everything.
- Push pull legs only where the rules already allow it (pulling kit, 30+ minutes, not for
  strength). Days not trained yet go first: legs before a second push.
- **Beginners, low intensity, sessions of 20 minutes or less, and goals whose week has one
  right shape** (lose fat, stamina, stay active) get one option: the week the app would build
  for that many days. So every safety rule still holds, and a test walks every combination.

### 3. Only what still fits
One workout a day at most, 6 a week, counted from today on their own calendar. Trained on
Sunday, or 6 done: the screen is about next week, and says so.

### 4. Free
It's how someone stays through a bad week, not an extra. "Nothing that keeps you training is
Pro" (ADR 0041, 0047).

### 5. The ring asks for the changed number
3 of 3 closes the ring that week. The streak rule is untouched (2 workouts keep a week), and
the screen says so when someone picks one. The XP safety cap (days + 1) goes up with a week
changed to more, and never down.

### 6. Nothing expires
A workout of the changed week that isn't done waits in the queue, like any other (ADR 0017),
and the normal plan follows it. The normal week can come back until a changed workout is
started; after that the week can still be changed again.

### 7. How it's stored: set aside, not deleted
- The waiting workouts of that week become `replaced_by_fit` and are numbered from 1000 up. The
  new ones take their place, so every list, count and rule that walks the queue keeps working,
  and undo is exact.
- `planned_workouts.fitted` says what the week was changed to, so a "this hurts" swap or a new
  rung can rebuild it. `planned_workouts.built_as` remembers where a moved workout was
  generated: without it, a rebuild after a short week would put week 1's workouts into week 2.
- ❌ A separate plan for the week: two current plans would break "one current plan per user".
- ❌ Saving "days this week" on the profile: the profile is what the plan is built from, so it
  would start a new block, which is the problem being solved.
- The strength test, if still waiting in that week, moves into the changed one. The recovery
  week stays light. A focus block's extra sets apply to it too.

### 8. The Settings icon is a real cog
Eight loose rays around a circle read as a sun, and testers took it for a brightness button.

## API
- `GET /me/this-week`: done, planned, usual days, `can_undo`, and for each number that still
  fits, its options with session titles and minutes.
- `PUT /me/this-week {workouts, split?}` → the plan. 409 `week_doesnt_fit`,
  `session_in_progress`.
- `DELETE /me/this-week` → the plan. 409 `week_started`.
- `PlanRead.fitted_week`; `WeekRead.planned` is the changed number.
- Event `week_fitted {workouts, split, done}`: which weeks people really have.

## Consequences
- ✅ A trip costs one tap, and nobody has to touch their answers.
- ✅ Reading it takes about 0.1 s with every option built for real, so the minutes are true.
- ❌ Changing an answer (days, split, shoulders) in a changed week starts from the normal week
  again: the change is lost, and can be made again.
- ❌ The queue doesn't know dates. Two push pull legs days can still be done back to back with a
  leftover from the week before; the screen only says what is fine on days in a row.
- Later: "how about 3 this week?" offered by itself when Thursday comes with nothing done.

## .NET equivalent
A soft-replace in EF Core: the old rows get a status instead of a `Remove()`, the new ones are
inserted in the same transaction, and `ExecuteUpdateAsync` renumbers the rest in two passes.
