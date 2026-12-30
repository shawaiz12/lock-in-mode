# Error codes

Every error from the Lock In Mode API is an [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)
problem document, sent as `Content-Type: application/problem+json`
([ADR 0007](decisions/0007-error-format-problem-details.md)):

```json
{
  "type": "https://github.com/shawaiz12/lock-in-mode/blob/main/docs/errors.md#provider_account_in_use",
  "title": "Account already in use",
  "status": 409,
  "detail": "This Google account already belongs to another user",
  "code": "provider_account_in_use"
}
```

**Clients branch on `code`.** `title` and `detail` are for people and may change.
`detail` is left out when it would only repeat `title`.

| Code | Status | Meaning | What the app should do |
|---|---|---|---|
| [`invalid_move_code`](#invalid_move_code) | 400 | A move code that's unknown, used, expired, or whose account is gone | Make a new code on the other phone |
| [`not_authenticated`](#not_authenticated) | 401 | No access token sent | Sign in (or start as guest) |
| [`invalid_access_token`](#invalid_access_token) | 401 | Access token expired, invalid, or its user is gone or waiting to be deleted | Refresh once, then retry |
| [`invalid_refresh_token`](#invalid_refresh_token) | 401 | Refresh token unknown, expired, revoked or reused | Sign in again |
| [`invalid_id_token`](#invalid_id_token) | 401 | Google/Apple token didn't verify (or wrong nonce) | Restart the Google/Apple sign-in |
| [`invalid_webhook`](#invalid_webhook) | 401 | Something other than RevenueCat called our webhook | Never sent to the app |
| [`pro_required`](#pro_required) | 403 | This is part of Lock In Pro and the user is on the free plan | Open the Pro screen |
| [`not_found`](#not_found) | 404 | No such endpoint or resource | Bug in the app |
| [`profile_not_found`](#profile_not_found) | 404 | The user hasn't finished onboarding | Show onboarding |
| [`account_not_found`](#account_not_found) | 404 | No account belongs to this Google account (the website's delete page) | Say so; nothing was deleted |
| [`plan_not_found`](#plan_not_found) | 404 | The user has no plan yet | Call `POST /plans` (after the safety screen) |
| [`block_complete`](#block_complete) | 404 | Every workout of the block is done or skipped | Show "Block complete!", then `POST /plans` |
| [`exercise_not_trained`](#exercise_not_trained) | 404 | A lift's history for an exercise with no logged sets | Go back to the progress list |
| [`session_not_found`](#session_not_found) | 404 | No workout in progress, or no such session | Show the home screen |
| [`waitlist_entry_not_found`](#waitlist_entry_not_found) | 404 | No one on the waitlist has this link code or private key | The page forgets what it saved and shows the join form |
| [`method_not_allowed`](#method_not_allowed) | 405 | Wrong HTTP method | Bug in the app |
| [`provider_account_in_use`](#provider_account_in_use) | 409 | That Google/Apple account belongs to another user | Warn that guest progress stays behind; if confirmed, call `/auth/{provider}` |
| [`provider_already_linked`](#provider_already_linked) | 409 | A different account of that provider is already linked | Don't offer linking again |
| [`safety_screen_required`](#safety_screen_required) | 409 | No plan before the safety screen | Show the safety screen |
| [`plan_in_progress`](#plan_in_progress) | 409 | The current block still has workouts to do | Show the next workout instead |
| [`level_up_not_offered`](#level_up_not_offered) | 409 | "Ready for more?" was answered, but no move up is on offer now | Refresh the plan |
| [`focus_doesnt_fit`](#focus_doesnt_fit) | 409 | A focus that adds fewer than 2 sets a week to their plan | Refresh the focus picker |
| [`split_not_available`](#split_not_available) | 409 | A ready-made split that isn't one of their options | Refresh the split screen |
| [`week_doesnt_fit`](#week_doesnt_fit) | 409 | More workouts than still fit this week, or not one of its options | Refresh the "this week" screen |
| [`week_started`](#week_started) | 409 | Going back to the normal week after a workout of the changed one started | Offer to change it again |
| [`split_check_failed`](#split_check_failed) | 409 | Their own split fails the plan check | Show the detail; fix the days |
| [`track_not_available`](#track_not_available) | 409 | A skill track their kit, limits or level don't allow | Refresh the tracks screen |
| [`finisher_not_available`](#finisher_not_available) | 409 | A finisher day not in their week, or a move they can't pick there | Refresh the finishers screen |
| [`too_many_tracks`](#too_many_tracks) | 409 | A third skill track while two are running | Stop one first |
| [`level_is_automatic`](#level_is_automatic) | 409 | Changed answers tried to set the level | Reload the answers and save again |
| [`not_next_workout`](#not_next_workout) | 409 | Only the next workout in the queue can be skipped or started | Refresh the plan |
| [`session_finished`](#session_finished) | 409 | The workout is finished: sets are locked | Refresh the session |
| [`session_in_progress`](#session_in_progress) | 409 | A started workout can't be skipped | Offer "Finish now" instead |
| [`exercise_changed`](#exercise_changed) | 409 | That exercise was already swapped (a double tap) | Refresh the workout |
| [`no_other_exercise`](#no_other_exercise) | 409 | "Show another": nothing else safe does this job | Hide "show another" for this exercise |
| [`validation_failed`](#validation_failed) | 422 | Request body or parameters invalid; see `errors` | Bug in the app |
| [`rate_limited`](#rate_limited) | 429 | Too many sign-in attempts from this IP, or more than 3 data downloads this hour | Wait `Retry-After` seconds, then retry |
| [`internal_error`](#internal_error) | 500 | Unexpected server error | Retry later |
| [`store_unavailable`](#store_unavailable) | 503 | We can't ask RevenueCat what was bought right now | Say the purchase is safe and ask again soon |
| [`provider_unavailable`](#provider_unavailable) | 503 | Google/Apple sign-in is switched off on the server | Hide that sign-in option |
| [`move_unavailable`](#move_unavailable) | 503 | Move codes are kept in Redis, which can't be reached | Retry in a minute |
| [`database_unavailable`](#database_unavailable) | 503 | Health check can't reach the database | Retry later |
| [`http_error`](#http_error) | any | Any other HTTP error from the framework | Treat by status code |

## invalid_move_code
`POST /api/v1/auth/move` with a code that doesn't work: never made, already used (a code
works once), older than 10 minutes, replaced by a newer one, or its account was deleted
([ADR 0042](decisions/0042-the-web-app-and-moving-phones.md)). The same answer for all of
these, so a guesser learns nothing. Make a new code on the device that has the account.

## not_authenticated
The request needs `Authorization: Bearer <access token>` and didn't send one.
Sent with `WWW-Authenticate: Bearer`.

## invalid_access_token
The access token is malformed, expired, not signed by us, or its user was deleted or asked
to be deleted (ADR 0024: a waiting account is signed out everywhere; signing in with
Google/Apple cancels the deletion).
Access tokens live 15 minutes: refresh once with `POST /api/v1/auth/refresh`, then retry.
Sent with `WWW-Authenticate: Bearer`.

## invalid_refresh_token
The refresh token is unknown, expired or revoked, or was already used. Reuse revokes the
whole sign-in on that device (ADR 0005). The user must sign in again.
Sent with `WWW-Authenticate: Bearer`.

## invalid_id_token
The Google or Apple ID token failed verification: bad signature, wrong app (audience),
expired, or, for Apple, a nonce that doesn't match. Sent with `WWW-Authenticate: Bearer`.

## invalid_webhook
`POST /api/v1/webhooks/revenuecat` without the right `Authorization` header, or while
`REVENUECAT_WEBHOOK_AUTH` isn't set ([ADR 0054](decisions/0054-billing.md)). Only RevenueCat calls it.

## pro_required
Something only Lock In Pro has (a lift's history, the block trends, saving a focus or their
own split, starting a skill track), asked for by someone on the free plan ([ADR 0041](decisions/0041-lock-in-pro-and-deeper-progress.md)). Open the
Pro screen. Nothing that is free ever answers this: free stays free.

## not_found
No endpoint at this path, or the requested resource doesn't exist.

## profile_not_found
`GET /api/v1/me/profile`, `POST /api/v1/me/safety-screen` or
`GET /api/v1/exercises?for_me=true` before the user has saved a profile with
`PUT /api/v1/me/profile`. Not a bug: on app start, this is how the app knows
to show onboarding instead of the home screen
([ADR 0012](decisions/0012-onboarding-and-profile-v2.md)).

## account_not_found
`POST /api/v1/auth/google/delete-account` with a Google account that never signed in to
Lock In Mode, or whose account is already erased
([ADR 0052](decisions/0052-privacy-and-delete-account-pages.md)). Nothing is created.

## plan_not_found
`GET /api/v1/plans/current` (or `/plans/current/next`) before the user has a plan. Not a
bug: after onboarding and the safety screen, the app calls `POST /api/v1/plans` to build
the first block ([ADR 0017](decisions/0017-saving-and-serving-plans.md)).

## block_complete
`GET /api/v1/plans/current/next`: every workout of the current block is done or skipped.
The app shows "Block complete!" and a button that calls `POST /api/v1/plans` to start the
next block. `GET /api/v1/plans/current` says the same with `block_complete: true`.

## exercise_not_trained
`GET /api/v1/me/history/exercises/{exercise_id}` for an exercise this user never logged a
set of in a finished workout (or an id that doesn't exist)
([ADR 0041](decisions/0041-lock-in-pro-and-deeper-progress.md)). The progress list only
shows trained exercises, so this means the list was out of date: refresh it.

## session_not_found
`GET /api/v1/sessions/current` when no workout is in progress (normal: show the home
screen), or a session id that doesn't exist or belongs to someone else
([ADR 0018](decisions/0018-sessions-and-the-strength-test.md)).

## waitlist_entry_not_found
`GET /api/v1/waitlist/{code}` with a link code nobody has (they left, or it was mistyped),
or `POST /api/v1/waitlist/leave` with a key that isn't on the list (already left)
([ADR 0037](decisions/0037-waitlist.md)). The page drops the code it saved and shows the
join form again.

## method_not_allowed
The path exists but not with this HTTP method. The `Allow` header lists valid methods.

## provider_account_in_use
`POST /api/v1/me/link/{provider}`: the Google/Apple account already belongs to another
user. Nothing changed. Per ADR 0006, the app warns that this device's guest progress won't
come along, and if the user confirms, calls `POST /api/v1/auth/{provider}`.

## provider_already_linked
`POST /api/v1/me/link/{provider}`: this user already has a *different* account of that
provider linked. Unlinking isn't supported yet.

## safety_screen_required
`POST /api/v1/plans` before `POST /api/v1/me/safety-screen`. The safety screen always
comes before the first workout ([ADR 0012](decisions/0012-onboarding-and-profile-v2.md)).

## plan_in_progress
`POST /api/v1/plans` while the current block still has pending workouts. A new block
starts by itself when the answers change; otherwise only when the block is finished.
A double tap on "start next block" can also get this: the first tap already started it.

## level_up_not_offered
`POST /api/v1/plans {"level_up": true}` when the current plan has no `level_up` offer:
not a beginner any more, not earned yet, a comeback after a break is on, or there's no
block yet (a block that isn't complete answers `plan_in_progress`) ([ADR 0022](decisions/0022-moving-up-a-level.md)).
Usually the offer changed on another phone. Refresh the plan and show what it says now.

## focus_doesnt_fit
`PUT /api/v1/me/focus` with a focus that would add fewer than 2 hard sets a week to the
user's next block ([ADR 0046](decisions/0046-focus-blocks-and-the-pro-freeze-bank.md)): their
plan already trains it near the weekly maximum for their level, or has no room for it (short
sessions, circuits). `GET /api/v1/me/focus` marks these `fits: false`, so this means the
picker was out of date. Nothing is saved.

## too_many_tracks
`PUT /api/v1/me/tracks/{track}` while two other tracks are running
([ADR 0048](decisions/0048-skill-tracks.md)): at most two at once. Stop one
(`DELETE /api/v1/me/tracks/{track}`), then start this one. Nothing is saved.

## track_not_available
`PUT /api/v1/me/tracks/{track}` for a track `GET /api/v1/me/tracks` shows with a `why_not`
(no pull-up bar, training around the shoulders, low intensity, beginner for the handstand
push-up), or with a `step` that isn't one of the track's steps they can do
([ADR 0048](decisions/0048-skill-tracks.md)). Nothing is saved.

## finisher_not_available
`PUT /api/v1/me/finishers` with a day key that isn't one of the `days` of
`GET /api/v1/me/finishers`, or a move that isn't one of that day's `choices` (kit, safety,
level), or any finisher on a low-intensity plan ([ADR 0050](decisions/0050-flexible-depth-and-finishers.md)).
Nothing is saved.

## split_check_failed
`PUT /api/v1/me/split/custom` with days the plan check blocks
([ADR 0047](decisions/0047-change-or-build-your-own-split.md)): an area missing from the week,
the same muscle on back-to-back days in every order, more hard days than their cap, a day
count that isn't theirs, or a goal that sets its own week. `detail` is the first problem in
plain words; `POST /api/v1/me/split/check` lists them all. Nothing is saved.

## week_doesnt_fit
`PUT /api/v1/me/this-week` with more workouts than the days left in the week can hold, or a
split that `GET /api/v1/me/this-week` doesn't offer for that number
([ADR 0055](decisions/0055-this-week-is-different.md)). Nothing is saved.

## week_started
`DELETE /api/v1/me/this-week` once a workout of the changed week was started, finished or
skipped ([ADR 0055](decisions/0055-this-week-is-different.md)). `PUT` can still change what's
left of the week.

## split_not_available
`PUT /api/v1/me/split` with a ready-made split that isn't in `GET /api/v1/me/split`'s
`options` for their goal, days, time, kit and level
([ADR 0047](decisions/0047-change-or-build-your-own-split.md)). Nothing is saved.

## level_is_automatic
`PUT /api/v1/me/profile` on an existing profile with a different `level`. The level comes
from training history at onboarding; after that only moving up changes it ([ADR 0022](decisions/0022-moving-up-a-level.md)),
so "Change my answers" sends it as it is ([ADR 0043](decisions/0043-change-my-answers.md)).
Usually the level moved up on another phone after this one loaded the answers: reload
them and save again. Nothing was changed.

## not_next_workout
`POST /api/v1/workouts/{id}/skip` or `POST /api/v1/sessions` on a workout that isn't the
next one in the current plan (already done or skipped, further down the queue, or from an
old plan).

## session_finished
Logging, unticking or finishing a session that is already finished. A finished workout
is history; its sets don't change.

## session_in_progress
`POST /api/v1/workouts/{id}/skip` on a workout the user has started. Half a workout
counts, so the app offers "Finish now" (`POST /api/v1/sessions/{id}/finish`) instead.

## past_workout_not_found
`GET /api/v1/me/workouts/{id}`, fixing a set in it, or `before` in the list, when it isn't
a finished workout of this user, or nothing was ticked in it
([ADR 0056](decisions/0056-workout-history-and-extra-sets.md)). Also for fixing a set that
wasn't ticked: a fix never adds one.

## edit_not_possible
Changing a workout ([ADR 0057](decisions/0057-change-a-workout-yourself.md)): it's done, not a
strength day, or can't be kept for every week; or an exercise can't be used, a locked one is
missing, the numbers don't fit the exercise, or a circuit's rounds differ. The detail says
which, in words the app shows.

## free_change_used
A free account changes one workout a month ([ADR 0061](decisions/0061-changing-a-workout-while-you-train.md)),
and another workout had it. The detail says when the next one comes, in words the app shows.
Swapping (`hurts`, `another`) never answers this.

## no_video_left
`POST /api/v1/workouts/{id}/watched-video`: watching a video opens only a few more workouts a
month for changes ([ADR 0062](decisions/0062-ads-for-free-accounts.md)), and they're used, or
videos are switched off.

## exercise_changed
`POST /api/v1/workouts/{id}/exercises/{planned_exercise_id}/swap` when the row no longer
holds the `exercise_id` sent: the first tap of a double tap already swapped it (or it was
swapped out mid-workout). Nothing changed; refresh the workout
([ADR 0020](decisions/0020-swapping-exercises.md)).

## no_other_exercise
`POST /api/v1/workouts/{id}/exercises/{planned_exercise_id}/swap` with `reason: another`
when no other safe exercise does the same job for this user. Nothing changed. ("This
hurts" never gets this: it leaves the slot out instead.)

## validation_failed
The body, query or path parameters don't match the schema. The response adds an `errors`
list. Submitted values are never echoed back, because they can contain tokens.

```json
{
  "code": "validation_failed",
  "status": 422,
  "detail": "1 invalid field",
  "errors": [{"location": "body", "field": "nonce", "code": "missing", "message": "Field required"}]
}
```

## rate_limited
Too many requests to a sign-in endpoint (`/auth/guest`, `/auth/google`, `/auth/apple`)
from this IP in the current minute ([ADR 0008](decisions/0008-rate-limiting.md)).
Also sent by `POST /waitlist` (ADR 0037): more than 20 joins a minute, or more than
`WAITLIST_JOINS_PER_IP_PER_HOUR` (30) an hour, from one IP; and by the waitlist's other
endpoints past 20 a minute per IP.
Also sent by `GET /me/export` ("Download my data") after 3 downloads by the same account
in the current clock hour ([ADR 0027](decisions/0027-guest-sign-in-life-and-data-export.md));
its `detail` says how many minutes are left, ready to show.
Always sent with `Retry-After: <seconds>`. Wait that long before retrying; don't retry
in a tight loop.

## internal_error
Something unexpected broke on the server. The response never includes internal details;
the server logs the full error.

## store_unavailable
`POST /api/v1/me/pro/refresh` while buying isn't set up, or when RevenueCat doesn't answer
([ADR 0054](decisions/0054-billing.md)). Nothing changed and no purchase is lost: ask again.

## provider_unavailable
That sign-in provider isn't configured on this server (no client id). Hide the button.

## move_unavailable
Making or using a move code while Redis (where the codes are kept) can't be reached
([ADR 0042](decisions/0042-the-web-app-and-moving-phones.md)). Nothing changed; try again
in a minute.

## database_unavailable
Returned by `GET /health` when the database can't be reached.

## http_error
Fallback for any other HTTP error raised by the framework; branch on `status`.
