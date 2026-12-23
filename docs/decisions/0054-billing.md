# 0054 · Buying Lock In Pro

Date: 2026-12-22 · Status: accepted · Builds on 0037 (waitlist), 0041 (Pro), 0051 (Google
sign-in), 0052 (privacy)

## Context
Pro exists but can't be bought. Google Play must take the payment (its rules). The prices,
the 14-day trial on yearly only, "guests can buy" and "free stays free" were decided before.

## His picks (2026-12-22, all recommended)
The waitlist's 50% comes by itself when someone signs in with the Google account they joined
with, no codes · the Founding badge shows in Settings and on the Pro screen, not on Home.

## Decision
**RevenueCat between Google and us.** It checks purchases, renewals, refunds and retried cards
for us, free up to $2,500 a month in sales. The alternative, Google's own API and Pub/Sub, is
much more code to write and keep working.

**One rule: we always ask, never believe.** The app saying "bought", RevenueCat's webhook, a
restore: each only makes our server ask RevenueCat what this person has now, and copy that into
`pro_passes`. So a repeated, late or forged message can't give or take Pro, and the webhook
needs a shared password but no list of seen messages.
- One row per period the store started (trial, each paid year or month). Unique on person,
  product and start. Only that period's end can move (grace days, refund).
- RevenueCat's own clock is saved with it: older news never overwrites newer.
- A renewal nobody told us about is looked up when the person opens the app (3 days, at most
  every 10 minutes).
- Test purchases don't count unless `REVENUECAT_SANDBOX` is on.

**Closed until opened.** `PRO_BUYING_OPEN` and both keys. The app gets the public key from
`GET /me/pro`, so opening, closing or changing keys needs no app update. Wrong values close
the shop, never the server (2026-12-22's lesson).

**The screen shows only what the store will charge:** its prices, in the person's currency,
the first charge and its day before the tap. Two days before a trial's first charge there is a
notification, and for the last three days a card on Home, for phones with notifications off.
No countdowns, no crossed-out prices.

**Founding members.** Google tells us a verified email; we look for it on the waitlist and
keep only `users.founding_member_at`, never the email. Gmail's dots and "+words" are ignored,
as Gmail does. The offer lasts until they first PAY: a trial that ended without paying doesn't
use it up, because the promise was "your first year". Someone already signed in, or on the
list with another address, has a way too (sign in again on the Pro screen; write to us, then
`pro_grant --founding`).

**Moving.** A move code keeps the same account, so nothing changes. A guest switching to their
existing Google account, or a new phone: RevenueCat moves the subscription to whoever restores
last. One subscription, one account at a time.

**Deleting an account doesn't cancel the subscription** (only the person can, in Google Play).
The delete sheet, the delete page and the policy say so, with the link.

## Accepted
- The founding offers are visible to every copy of the app; the app decides who sees them. A
  changed app could take one. It costs us half a year's price, once.
- Someone could delete their account each year and be a founding member again. They'd lose
  all their progress for it.
- RevenueCat and Google keep their own purchase records after an account is deleted. The
  policy says so, and we ask RevenueCat to delete theirs on request.
- Changing from monthly to yearly inside the app isn't built. They cancel and buy the other.
- iPhone: nothing for sale until the App Store version. The web says where to buy.
- Android's `launchMode` becomes `singleTop` (plugins/single-top.js): with Expo's default, a
  purchase is lost when the bank's app opens to approve it.

## Not tested
Real money, and Google's real sheet: that needs the Play account and an Android phone. Faked in
tests behind one file each (`core/revenuecat.py`, `mobile/src/api/store.ts`). The checklist is
docs/deploy.md §11.

## Migration
His autogenerate "billing": `pro_passes` + `store_product`, `renews`, `payment_failed`,
`checked_at`, unique `uq_pro_passes_period`; `users.founding_member_at`. Only new, empty columns.

## .NET equivalent
A typed `HttpClient` for RevenueCat, an idempotent reconcile service writing with an upsert, a
minimal-API webhook endpoint behind a shared-secret filter, and `IOptions` that fall back to
"off" instead of failing `ValidateOnStart`.
