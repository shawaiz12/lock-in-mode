# 0042 – The web app, and moving to another phone

**Date:** 2026-12-10
**Status:** Accepted (before the buddy wardrobe, which becomes 0043; new program styles 0044)

## Context
Until the store apps ship (Android dev build, then iPhone), nobody outside his testers can
use Lock In Mode, so the shorts and the waitlist page have nowhere to send people. He saw
a game run as a web app that people add to their home screen, and asked whether ours can
do the same. It can: the app already runs in a browser (the Pro screenshots of 0041 were
taken from a web build).

What doesn't carry over by itself (checked in each package's web build):
- expo-secure-store has no web version (an empty module): the sign-in needs another home;
- expo-sqlite's key-value store needs cross-origin isolation headers and a WebAssembly
  database in a browser;
- expo-notifications can't schedule reminders in a browser; iPhone web push needs the app
  on the Home Screen plus a server sending at set times, and our scheduled jobs run only
  2–3 times a day;
- expo-file-system / expo-sharing: "Download my data" needs a browser download instead.

Retention checks (his rule, said before building): no reminders on the web; iPhone keeps a
Safari tab's storage apart from the Home Screen app's (and Safari can clear a site's data
after 7 days away); and a web guest's progress wouldn't follow them to the store app.

## Decisions (his picks, 2026-12-10)
1. **Web app first**, before the wardrobe.
2. **Reminders: an honest line, no half-working ones.** Settings says "Reminders · Come
   with the app"; the finish screen's reminder offer isn't shown on the web
   (`CAN_REMIND`, state/reminders.ts). The sound check still works.
3. **Moving: a one-time code.** Settings → Move to another phone → "Show my code" →
   `K7QF-3MXA`. On the other device: onboarding's first screen ("Already training with us?
   I have a code") or Settings → I have a code. That device opens the same account.
4. **The waitlist page links to it** ("Try it now in your browser ›") and keeps the
   waitlist and the founding offer.

## How it's built
### Hosting: lockinmode.org/app, same site as the API
- `mobile/scripts/web-build.mjs` (`npm run web:build`) runs `expo export --platform web`
  into `backend/web_app/` (git-ignored, uploaded: only .vercelignore decides uploads),
  with `experiments.baseUrl: "/app"` and `web.output: "single"`. It also moves Expo's
  `assets/node_modules/` (the Rubik fonts) to `assets/vendor/` and rewrites the paths:
  **Vercel never uploads folders named node_modules**. It writes `precache.json` (every file),
  stamps `sw.js` with the build's fingerprint, and fails if a script isn't under /app/ or
  the page has an inline script.
- `main.py`: `app.frontend("/app", directory="web_app", fallback="index.html")`, only
  when a build is there (`site.web_app_built()`; without one FastAPI would answer /app/…
  with an error, not a 404). Vercel puts these files on its CDN; any `/app/...` page
  without a file gets index.html, so a reload on /app/settings opens the app; every API
  route wins over the files. The app is 3.7 MB of script, which is why it isn't sent
  through the Python function each time.
- Same site = **no CORS**: the web app always calls the site it was loaded from
  (`apiUrl` in api/client.ts), never `EXPO_PUBLIC_API_URL`.
- `backend/vercel.json` headers for /app: a strict **Content-Security-Policy** (scripts
  only from the site itself, no inline or eval; connect only to the site; no framing),
  nosniff, a referrer policy and a permissions policy; `immutable` caching for hashed
  build files; `no-cache` for `sw.js` and `precache.json`. The sign-in lives in
  localStorage on the web, so "no foreign script can run" is the defence. Tested in a
  real browser with this exact policy: nothing is blocked.

### The app on the web (Metro picks a `.web.ts` file over its twin)
- `api/vault.ts` / `vault.web.ts`: secure-store on phones, localStorage on the web.
- `state/kv.ts` / `kv.web.ts`: expo-sqlite's kv-store on phones, localStorage on the web
  (failed writes dropped quietly: caches and settings; the server keeps the record).
- `state/save-file.ts` / `.web.ts`: share sheet on phones, a browser download on the web.
- `state/web-app.ts` / `.web.ts`: registers the offline worker (immediately if the page
  has already loaded: the layout's code arrives in a later chunk, after the `load` event,
  so waiting for it never ended), keeps Android Chrome's install prompt for Settings →
  "Install the app", and works out the iPhone ask.
- Every request carries `X-Lock-In-Platform` (`ios`/`android`/`web`); a new guest's
  `signed_up` event records it, so the funnel report can tell web starts from app starts.

### Offline (ADR 0033, on the web)
`public/sw.js`: on install it saves the app page and every file in `precache.json`
(57 files, ~8 MB: every screen's code, the fonts, the sounds), so the very first visit
leaves a complete copy and a first workout can be done with no signal. Pages: network
first, else the saved page. Hashed files: saved once. Other files: saved copy at once,
refreshed in the background. It never touches the API: offline workouts wait in the
journal as on phones. A new build = a new fingerprint = a new worker; old copies dropped.

### iPhone: the Home Screen first
`HomeScreenFirst` (in `_layout.tsx`) runs before the startup: on an iPhone browser tab,
with no sign-in saved yet and "Continue in Safari anyway" never tapped, it shows "Add it
to your Home Screen" (Share → Add to Home Screen → open it from there) instead of the app,
so **no guest account is made in a tab that's about to be left behind**. Inside
Instagram/TikTok's own browser (no Add to Home Screen there): "Open this in Safari
first". iPads that say they're Macs are caught by their touch screen. Android and
computers are never asked. Settings → "Add to Home Screen" shows the same steps later.

### Moving to another phone
- `POST /me/move-code` → `{code, expires_at}`: 8 letters from `ABCDEFGHJKMNPQRSTUVWXYZ23456789`
  (no 0/O/1/I/L), shown `XXXX-XXXX`, 10 minutes (`MOVE_CODE_TTL_SECONDS`), once; a new
  code replaces the last; at most `MOVE_CODES_PER_HOUR` (10) per account per hour.
- `POST /auth/move {code}` → a token pair (a new token family) for that account; case,
  spaces and dashes don't matter. Rate limited per IP like the other sign-ins. Unknown,
  used, expired, replaced, or account gone: all the same 400 `invalid_move_code`.
  Redis down: 503 `move_unavailable`. Like a sign-in, an account waiting to be deleted is
  kept (`deletion_cancelled`), one past its 30 days is erased first. Event
  `account_moved {platform}`.
- Kept only in Redis, hashed (SHA-256), deleted when used (MULTI: GET + DEL, so two
  devices racing with one code can't both get in): **no table, no migration**.
  31⁸ ≈ 850 billion codes, one alive per account for 10 minutes, rate limited: guessing
  is hopeless.
- The app (`auth.moveIn`, `useMoveIn`): refused while a workout is waiting to be sent
  ("Connect, let it send, then try again"); otherwise it saves the new sign-in, signs the
  old one out on the server (an unreachable guest is erased by the cleanup), drops
  everything saved for the old account (`startFresh`) and runs the startup again: the
  spinner, then that account's Home. The device that made the code keeps its sign-in.

### Checks that keep it working
- `npm run typecheck` now regenerates Expo Router's screen list first
  (`scripts/route-types.mjs`, ~8 s): his PC's stale list failed on new screens in 0041,
  while CI (no list) passed everything. Route names stay longer than "plan" (ADR 0041).
- CI: the mobile job builds the web app; the deploy job waits for backend AND mobile,
  builds it into backend/web_app/, deploys, then checks the live `/app/` (the page, the
  Content-Security-Policy header, a reload on /app/settings, precache.json) and fails
  loudly if any is off.
- Packages: `react-native-web ~0.21.4`, `@expo/metro-runtime ~58.0.17`, and `react-dom`
  pinned to Expo's `19.3.0` (with `^19.3.0` npm picks 19.3.1, which needs a newer React
  than Expo ships, and the install fails).

## Consequences
- The web app goes live with the next push to main: **lockinmode.org/app**.
- Web users get no reminders until the store app (or web push, later).
- Pro on the web stays "Coming at launch" (store billing can't run in a browser).
- The app icon on phones is still Expo's placeholder; the web app uses the Lock In mark
  (`mobile/public/icons`, from the waitlist's icon.svg). The store icon is its own job.
- `.expo/` and `expo-env.d.ts` stay git-ignored (generated).

.NET: like publishing a Blazor WebAssembly app into the API's `wwwroot` with
`MapFallbackToFile("index.html")`, plus a device-pairing code flow backed by
IDistributedCache.
