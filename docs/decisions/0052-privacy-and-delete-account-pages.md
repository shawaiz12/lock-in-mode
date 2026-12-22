# 0052 · The privacy policy and "delete my account" pages

Date: 2026-12-22 · Status: accepted · Builds on 0024 (deleting), 0037 (the site), 0051 (Google)

## Context
Google Play wants a public privacy policy (linked in the store and in the app) and a web page
where someone can ask for their account to be deleted without the app. Both must exist before
the 14-day closed test.

## His picks (2026-12-22)
These pages before billing and the Lifetime totals card. Public address:
modelockin18@gmail.com (`CONTACT_EMAIL`). The policy names only "Lock In Mode"; Play itself
still shows the account holder's legal name.

## Decision
1. **`/privacy` and `/delete-account`**, served by the API like the waitlist page: same look,
   same strict security headers, no scripts from other companies. Linked from the home page's
   footer and from Settings.
2. **The policy is written from the code**: every table, each company that handles data, and
   the real time limits (30 days, 365 days, both filled in from the code). A test fails when a
   table is added, so the policy gets read again.
3. **Deleting with Google, without the app.** We never store email addresses, so an email alone
   can't show whose account to delete. The page sends the browser to Google, which returns an
   ID token; `POST /auth/google/delete-account` finds the account by Google's id.
   - Same result as in the app: closed now, erased after 30 days, signing in cancels. Asking
     again keeps the first date. No account → 404, and none is created.
   - The token must carry this visit's nonce, so a sign-in token can't delete anything. It
     leaves the address bar at once, and nothing happens before a clear yes.
   - ❌ Reusing `POST /auth/google`: it creates missing accounts and cancels deletions.
   - ❌ Google's own web script: another company's code on our page.
4. **Guests** can only delete on their own phone or browser. A guest nobody can open any more is
   already erased by the cleanup (ADR 0027). By email: only when it's certain whose it is.

## Needs
The web client's redirect address `https://lockinmode.org/delete-account` (docs/deploy.md §9).
Until `GOOGLE_CLIENT_IDS` is set, the page offers the app and email only.

## Not in this stage
Legal advice: a lawyer should read the policy before a big launch. Billing will add Google Play
and RevenueCat to it. Play's Data safety form is filled in by hand in Play Console.

## .NET equivalent
Two Razor pages, plus an endpoint behind an external-login check with its own anti-forgery value.
