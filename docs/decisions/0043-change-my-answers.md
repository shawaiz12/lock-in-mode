# 0043 – Change my answers

**Date:** 2026-12-10
**Status:** Accepted (before the buddy wardrobe, now 0044; new program styles 0045)

## Context
After onboarding nobody could change their goal, days, time, where they train or what to
train around. The server already rebuilt the plan when answers changed (ADR 0017: a plan
nobody has started is rebuilt in place; otherwise the block ends with
`answers_changed` and a fresh one starts, with the funnel's `plan_started` reason
`answers_changed`, ADR 0025), but the app only used that for the split choices on Home and
the "go easy on your knees" offer after a workout. "Change my answers" in Settings was on
the later list since ADR 0036.

Retention view (his rule, said before building): people's goals and weeks change, and a
plan built for answers that are no longer true is a common reason to stop. What to get
right: say plainly what a rebuild does before it happens, keep everything they've earned,
and never let an answer edit undo the level the plan earned for them.

Checked in the code first:
- The **level** is set from training history at onboarding and after that only by moving
  up (ADR 0022: "Ready for more?" → `profiles.level`). The app kept its own copy of the
  profile and never reloaded it after moving up, so any answers saved from that copy
  (the split choice, the knees offer) quietly sent the **old level back**, and the plan
  was rebuilt one level down.
- The buddy's stage-1 body comes from the goal (ADR 0038: chubby for fat loss, else
  lean), so a changed goal would have changed the buddy's shape.
- `prefers_bro_split` and `shoulder_day` are asked on Home only when they apply; they stay
  there.

## Decisions (his picks, 2026-12-10)
1. **What can change: everything the onboarding asks except training history** (goal,
   where + home kit + quiet workouts, days, time, what to train around). The level stays
   automatic.
2. **When: right away.** Saving rebuilds the plan at once (the server's existing rule).
   One sheet asks first: "Your plan is rebuilt for these answers, starting now. Your
   streak, XP, bests and buddy stay, and the weights and reps you've earned carry over to
   the same exercises." True for both kinds of rebuild; saved targets belong to the
   exercise (ADR 0019), so the same exercise keeps its numbers.
3. **The buddy keeps the body they started with.** New column `profiles.buddy_path`
   (`lean` / `chubby`, nullable, no backfill): empty means "follows the goal", as before.
   It's set once, when the goal changes to one with the other body **after the first
   trained workout**; before workout 1 there's no buddy yet to keep, so the body still
   follows the goal. Once kept, kept (back to the first goal too). Stages 2 and 3 look
   the same on both paths (`bodyFor`), so it shows at stage 1, during a long-break drop
   and in the stage-2 celebration, which starts from the stage-1 body.
4. **The screen: a list, tap one to edit.** Settings → "Your plan" → "Change my answers"
   (value: "Build muscle · 3 days"). Each answer is a row; tapping opens the onboarding's
   own question in a sheet (single choices are done in one tap; home kit and sore areas
   have "Done"; Cancel keeps the answer). Changed rows say "· changed"; a changed goal
   shows its echo, as in onboarding. "Save changes" → the sheet → saved → Home.

## How it's built
### Server
- **`level_is_automatic` (409):** `PUT /me/profile` on an existing profile with a
  different `level` is refused and nothing changes. The first save (onboarding) sets it
  as before. docs/errors.md has the entry.
- `buddy_path` is set in `services/profile.py` before the goal is overwritten
  (`training/buddy.py` `path_to_keep`, `start_path`; `services/week.py` `has_trained`
  counts a finished workout with a set, the same rule as the stage). `GET /me/buddy`, the
  finish screen's moment and the export use it. `training/buddy.py` `build` and `moment`
  now take the path, not the goal.
- The one test that changed the level through the answers (intervals: "a new level
  starts at its own timing") now moves up the way moving up does it.
- **Migration:** one nullable column; autogenerate finds it all
  (`op.add_column('profiles', sa.Column('buddy_path', sa.Enum('lean', 'chubby',
  name='buddypath', native_enum=False, length=30), nullable=True))`). Old code ignores it.

### App
- `state/profile.ts` `saveProfileChanges(changes)`: **reads the profile fresh** from the
  server, puts only the changes on top, and saves. Used by this screen, the split choice
  on Home and the knees offer, so the level and every answer not being changed are always
  sent as they are now. "Yes, move up" also reloads the profile.
- `features/answers/edit.ts` (pure): the editable steps, row titles and values, what
  changed, what to send (never the level), the rebuild line.
- `ui/answers.tsx` `AnswerChoices`: one question's choices, now shared by onboarding and
  the edit sheet, so both ask exactly the same way.
- `app/change-my-answers.tsx`: reads the answers fresh when it opens (another phone may
  have changed them). **Not while a workout on this phone is unfinished or waiting to
  send** ("Finish today's workout first, and let it send"): a rebuild ends the plan its
  sets belong to. Not offline ("Connect to change your answers"). If the level moved up
  on another phone after it opened: "Your level moved up on another phone…", and the
  answers load again. After saving: the plan, workouts and everything under /me reload,
  and the app goes back to Home.
- Works the same in the web app (ADR 0042).

## Not done
- Retaking the safety check from Settings (the server supports it, ADR 0012).
- Changing the split choices from this screen (they stay on Home, shown only when they
  apply).
- A limit on how often answers change: there's nothing to farm (a rebuild earns no XP and
  no block-complete), and the sheet asks every time.

## Checks
Backend: test_profile (the level refused, nothing changed; a moved-up level accepted),
test_buddy (the kept body on GET /me/buddy and the finish screen, back and forth between
goals, before workout 1 it follows the goal, in the export), training/test_buddy (which
body is kept, the starting body). App: edit.test.ts, state/profile.test.ts (read fresh,
the server's level, changes from the fresh copy), answers.test.tsx (the whole flow through
the real screens: a one-tap change, Done / Cancel / Undo, the goal's echo, an unsent
workout blocks it, offline, the level moved up elsewhere).
