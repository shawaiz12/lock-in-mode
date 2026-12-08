# 0041 – Lock In Pro and deeper progress

**Date:** 2026-12-08
**Status:** Accepted (the first Pro stage; the wardrobe is 0042, new program styles and
extra freezes 0043; buying comes with the Android build)

## Context
The free vs Pro split was decided on 2026-12-08 (build-progress.md, "Free vs Pro"):

- **Nothing that is free today becomes Pro**: workouts, plans, the player, offline,
  swaps, comebacks, the streak and its earned freezes, XP, the muscle map, the buddy.
- Pro adds: deeper progress, the buddy wardrobe, new program styles only (bro split and
  PPL stay free), extra streak freezes.
- $4.99 a month · $29.99 a year, a 14-day trial on the yearly plan only; founding members
  (the waitlist) get 50% off their first year.
- The first offer comes on workout 1's finish screen (skippable), then on tapping a Pro
  feature, after a finished block, and in Settings. Never before workout 1 (retention
  knowledge, Flag 7).
- Buying needs store billing, and store billing needs a development build (RevenueCat in
  Expo Go loads but never charges). So until the Android build, the buy button says
  "Coming at launch · Founding members get 50% off".

This stage builds Pro itself (who is Pro, the Pro screen, the placements) and the first
Pro feature, deeper progress.

The checks (retention-knowledge.md, the paywall source):
- Sell the outcome in the person's own numbers ("push-ups 8 → 14").
- Yearly first, one shorter plan, a plain trial timeline, "cancel anytime", no countdowns,
  no fake discounts, no trial toggles.
- A comparison of what you get works; promises must match what's built.
- Real progress is what keeps people training: the headline stays free for everyone.

## Decisions

### Who is Pro
1. **`pro_passes`**: one row per stretch of Pro (`source`: trial · store · founding ·
   promo, `starts_at`, `ends_at`). Someone is Pro while any pass is running. Only a promo
   may run with no end (a CHECK). Rows are kept as history: ending a promo early sets its
   `ends_at` to now (a pass that started that same moment is removed instead, because an
   end can't come before its start). CASCADE with the user, in "Download my data"
   (`pro_passes`), and in the account-deletion test.
2. **Only promos for now.** `python -m lock_in_mode_api.pro_grant <user id> --days N |
   --forever | --end` gives or ends one by hand (testers, creators, his own phone). The
   store's trial and subscriptions arrive with billing; `founding` is there for the
   founding year. Enum values are stored as text, so none of this needs a migration later.
3. **`ProUser`**, a dependency (403 `pro_required`), is the only way a route asks for Pro.
   A test walks every v1 route and fails if anything other than the Pro features below
   depends on it: "free stays free" is checked, not just promised.
4. **`GET /me/pro`**: `pro`, `source`, `ends_at`, the two plans (yearly first, with its
   trial days) and the founding discount, all from settings (`PRO_MONTHLY_PRICE_USD`,
   `PRO_YEARLY_PRICE_USD`, `PRO_TRIAL_DAYS`, and the waitlist's
   `WAITLIST_FOUNDING_DISCOUNT_PERCENT`, so the page and the app can't disagree). Prices
   are shown in US dollars with "at launch your store shows the price in your currency".

### Measuring before launch
5. **`POST /me/pro/interest {plan, placement}` → 204**: "Coming at launch" is a real
   button. A tap is a usage event (`pro_interest`), so launch day starts with a number:
   how many people wanted Pro, which plan, from where. Nothing else changes.
6. **`offer_pro`** on the finish result: true on the first trained workout of someone who
   isn't Pro, recorded as `pro_offered`. The funnel report shows both ("Pro offered
   (workout 1)", "Get Pro taps (before launch)"). Both events follow "Share usage data".

### Deeper progress (the first Pro feature)
7. **Free: the list.** `GET /me/history`: every exercise trained so far (main part and
   finishers of finished workouts), its first workout's top set and its best, most
   recently trained first. "Push-up · 8 → 14 reps" is real progress, so it stays free.
8. **Pro: one lift over time.** `GET /me/history/exercises/{id}`: a point per workout (the
   top set, sets, volume) and every new best as it happened. 404 `exercise_not_trained`.
9. **Pro: block trends.** `GET /me/history/blocks`: per block, workouts trained of
   planned, sets, reps, kg moved, hold seconds and new bests.
10. **The same rules as the finish screen.** `training/history.py` reuses
    `training/bests.py`: the same best of a workout, only against workouts finished
    *before* (workouts synced together don't count against each other), one per exercise
    per workout, weight first. `new_best_counts` gives each workout's count;
    `count_bests` (the Home tile) is now its sum. Tests check that the timeline equals
    what each finish screen showed, and that a block's bests equal the Home tile.
11. **One measure per lift**: weight if it was ever lifted with a weight, else reps, else
    hold seconds. A bodyweight day of a weighted lift isn't drawn as a zero.

### The app
12. **The Pro screen** (`/lock-in-pro?from=`): their own outcome first (the lift that
    grew most), what Pro adds (the wardrobe, program styles and a bigger freeze bank say
    "Coming soon"), Yearly (picked, "Save 49%": rounded down, never up) or Monthly, the
    trial step by step (Today → Day 14 → cancel before day 14 and pay nothing; no
    reminder is promised because nothing sends one yet), "No commitment, cancel anytime",
    "Free stays free…", and "Not now". Someone already Pro sees "You're Pro." and when
    it ends.
13. **The placements**: a "Lock In Pro" card at the end of workout 1's finish screen
    (below the real progress; "Lock In: done" skips it); a free tap on a lift; "See how
    this block compares ›" on a finished block (Home and the finish screen); Settings →
    "Pro and progress". Each passes its `placement`.
14. **"Your progress"** (`/progress`) opens from the "new bests" tile on Home and from
    Settings: every lift with first → best; Pro opens each lift's graph
    (`/progress/{id}`: new bests in gold, "Since your first workout: +7.5 kg", every best,
    every workout) and sets per block as bars. Free users get a faded, labelled
    "Example" graph, never one that looks like theirs.
15. **Route names must be longer than "plan".** Once the plan group unlocks, Expo Router
    opens its shortest route name first: a `pro` route made the app open on the Pro
    screen (the tests caught it). Hence `lock-in-pro`, and a comment in `_layout.tsx`.

## Consequences
- One migration: `pro_passes` (his autogenerate; down_revision `ca3baf56f39b`).
- New error codes: `pro_required` (403), `exercise_not_trained` (404), in docs/errors.md.
- To see Pro on his phone: `pro_grant` against the hosted database (the session pooler,
  like the backup), then reopen the app.
- When billing comes (the Android build): RevenueCat writes `store`/`trial` passes from
  its webhook, the button buys, the trial timeline adds the reminder before day 14 (a
  local notification), and Settings gets "Manage subscription".
- Next Pro stages add their routes to the `ProUser` test on purpose (0042 wardrobe, 0043
  program styles and the bigger freeze bank: earned freezes stay free, Pro only raises
  the cap, and the copy has no loss or fear in it).

.NET: `pro_passes` is like an entitlements table read by an authorization policy
(`[Authorize(Policy = "Pro")]` on just two endpoints), with a test that lists every
endpoint carrying the policy.
