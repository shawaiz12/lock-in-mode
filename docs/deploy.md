# Putting the API online

Decisions: [ADR 0028](decisions/0028-hosting-the-api.md) (how we deploy, back up and check),
[ADR 0030](decisions/0030-supabase-and-northflank-in-london.md) (Supabase and its own
certificate) and [ADR 0031](decisions/0031-vercel-and-mumbai.md) (where: Vercel,
Supabase and Upstash, all in Mumbai). Everything is free and needs no card. Do the parts
in order: each gives you values the next needs. Keep the values in your password manager
(never in the repo or a chat).

```
phone ──https──▶ Vercel (API, Mumbai) ──TLS, Supabase CA, port 6543──▶ Supabase (Postgres, Mumbai)
                                      └──TLS──────────────────────────▶ Upstash (Redis, Mumbai)
GitHub Actions, on main:  tests ─▶ migrate + seed + XP backfill (port 5432) ─▶ vercel deploy ─▶ live check
GitHub Actions, hourly:   account cleanup (port 5432)
GitHub Actions, nightly:  pg_dump (port 5432) ─▶ test restore ─▶ encrypt ─▶ keep 30 days
```

The Vercel project is **not connected to GitHub**: only the CI deploy job deploys, with
Vercel's command-line tool and a token. Vercel never reads the repository on its own.

## 1. Supabase: the database
1. supabase.com → **New project**:
   - Name `lock-in-mode`, region **South Asia (Mumbai)** (`ap-south-1`).
   - **Database password**: *Generate a password*, copy it into your password manager.
   - **Enable Data API → OFF.** Our API is the only way in; Supabase's automatic REST
     API over our tables must not exist (ADR 0030).
2. **Connect** (top bar) → **Direct → Connection string**. Two of the methods matter:
   - **Transaction pooler** (port **6543**): what the API on Vercel uses.
   - **Session pooler** (port **5432**): migrations, the seed, backups, the cleanup job.
   (*Direct connection* is IPv6 only on the free plan: GitHub's machines can't reach it.)
   Both look like
   ```
   postgresql://postgres.abcdefghijklmnop:[YOUR-PASSWORD]@aws-0-ap-south-1.pooler.supabase.com:6543/postgres
   ```
   | Setting | From the example |
   |---|---|
   | `POSTGRES_USER` | `postgres.abcdefghijklmnop` (with the dot and the project ref) |
   | `POSTGRES_PASSWORD` | the password from step 1 |
   | `POSTGRES_HOST` | `aws-0-ap-south-1.pooler.supabase.com` |
   | `POSTGRES_DB` | `postgres` |
   Never put the password inside a connection URL anywhere (a `%` in it breaks the URL,
   and tools print URLs in their errors, in logs that are public for this repo). Every
   job here takes the password as its own value.
3. **Database → Settings → SSL configuration → Download certificate**. Open
   `prod-ca-2021.crt` in a text editor: `-----BEGIN CERTIFICATE----- … -----END
   CERTIFICATE-----`. That whole text is `POSTGRES_SSL_ROOT_CERT`. It's public, not a
   secret.
4. Same page: switch **Enforce SSL on incoming connections** on.

## 2. Upstash: Redis
1. upstash.com → **Create Database**: name `lock-in-mode`, primary region
   **Mumbai, India (ap-south-1)**, Free.
2. The database → **Connect** → copy the URL that starts with **`rediss://`** (two s's =
   TLS). That's `REDIS_URL`. Not the `redis-cli --tls -u redis://…` line, and not the
   `https://` REST URL: the API refuses to start with either.

## 3. Vercel: the API
1. vercel.com (Hobby) → **Add New → Project** → at the bottom, **Create an empty project**.
   Don't import the repository (that would connect GitHub and deploy on every push).
2. Project → Settings:
   - General → **Project Name** `lock-in-mode-api`.
   - Build and Deployment → **Framework Preset: FastAPI**, **Root Directory: `backend`**
     (Save each). Leave the commands alone.
   - Domains → **Edit** the `….vercel.app` domain to `lock-in-mode-api.vercel.app`.
3. **Environment Variables**, for Production. The secrets as type **Secret**, the rest as
   **Config** (pasting several `KEY=value` lines into the Key box adds them all):
   ```
   POSTGRES_USER=postgres.<project ref>          (part 1)
   POSTGRES_PASSWORD=...                         (part 1)       secret
   POSTGRES_HOST=aws-0-ap-south-1.pooler.supabase.com            (yours from part 1)
   POSTGRES_PORT=6543                            transaction pooler
   POSTGRES_DB=postgres
   POSTGRES_TRANSACTION_POOLER=true
   POSTGRES_SSLMODE=verify-full
   POSTGRES_SSL_ROOT_CERT=-----BEGIN CERTIFICATE-----...         (part 1.3, the whole text)
   REDIS_URL=rediss://...                        (part 2)       secret
   JWT_SECRET=...                                (a NEW one)    secret
   TRUSTED_PROXY_HOPS=1
   ACCOUNT_CLEANUP_INTERVAL_SECONDS=0            GitHub Actions does it hourly
   ```
   `JWT_SECRET`: `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.
   If a field won't take several lines, paste the certificate on one line with `\n`
   between its lines (the API accepts both).
4. Nothing deploys yet: the first deploy is CI's (part 4), after the migrations.
   `API_URL` is `https://lock-in-mode-api.vercel.app` (no `/` at the end). After it:
   ```bash
   curl https://lock-in-mode-api.vercel.app/health/live   # {"status":"ok","version":"<commit>"}
   curl https://lock-in-mode-api.vercel.app/health        # {"status":"ok","database":"ok"}
   ```
   If `/health` fails, the deployment's logs (Vercel → Deployments → the deployment → Logs) say why:
   - `certificate verify failed`: `POSTGRES_SSL_ROOT_CERT` isn't Supabase's, or is cut off.
   - `password authentication failed`: the user must be `postgres.<project ref>`.
   - `prepared statement ... does not exist`: `POSTGRES_TRANSACTION_POOLER=true` is missing.
   - `/health` says `"redis": "unavailable"`: `REDIS_URL` points at another (or deleted)
     database. The API works, but sign-in rate limiting is off; the deploy job fails on it.
5. Project → Settings → **Functions**: the region shows **Mumbai (bom1)** (from
   `backend/vercel.json`).

### The ids and token for CI
- Project → Settings → General: **Project ID** (`prj_…`) → `VERCEL_PROJECT_ID`.
- Team (top left) → Settings → General: **Team ID** (`team_…`; Hobby accounts are a
  one-person team) → `VERCEL_ORG_ID`.
- Account → Settings → **Tokens → Create**: name `github-deploy`, scope your account,
  an expiry date you'll remember. Copy it once → `VERCEL_TOKEN`.

## 4. GitHub: connect CI
Repository → Settings → Secrets and variables → **Actions**.

| Kind | Name | Value |
|---|---|---|
| Secret | `VERCEL_TOKEN` | the token above |
| Variable | `VERCEL_ORG_ID` | `team_…` |
| Variable | `VERCEL_PROJECT_ID` | `prj_…` |
| Variable | `API_URL` | e.g. `https://lock-in-mode-api.vercel.app` |
| Variable | `POSTGRES_HOST` | `aws-0-ap-south-1.pooler.supabase.com` |
| Variable | `POSTGRES_USER` | `postgres.<project ref>` |
| Secret | `POSTGRES_PASSWORD` | the database password |
| Variable | `POSTGRES_SSL_ROOT_CERT` | the certificate text |
| Secret | `BACKUP_PASSPHRASE` | a new long random one, also in your password manager |
| Variable | `BACKUP_ENABLED` | `true` (only after the backup secrets exist) |

Setting `VERCEL_PROJECT_ID` switches on the deploy job and the hourly cleanup.

The backup uses the same `POSTGRES_*` values as the deploy (session pooler, port 5432).

Test the deploy: Actions → **CI → Run workflow** (branch `main`). `Deploy API` shows the
migrations, `Exercise library: 257 in the seed file`, `XP backfill: N workouts looked at`,
the Vercel URL, then
`Live: {"status":"ok","version":"<this commit>"}` and
`Health: {"status":"ok","database":"ok","redis":"ok"}`.

Test the cleanup: Actions → **Account cleanup → Run workflow**. It ends with
`Account cleanup: erased 0 account(s) and 0 lost guest(s)`.

Test the backup: Actions → **Database backup → Run workflow**. The log shows
`Restored: schema <revision>, 257 exercises, N users`; the run has one artifact.

## 5. Check the real-IP setting
Sign-ins are limited to 20 a minute per caller, and made-up `X-Forwarded-For` values must
not get around it (these calls create nothing: the token isn't real):
```bash
for i in $(seq 1 21); do
  curl -s -o /dev/null -w "%{http_code} " -X POST "$API_URL/api/v1/auth/google" \
    -H "Content-Type: application/json" -H "X-Forwarded-For: 10.0.0.$i" \
    -d '{"id_token":"not-a-real-token"}'
done; echo
```
Expected: 20 non-429 codes, then **429**. Never 429: tell Claude.

## 6. The waitlist page and your domain (ADR 0037)
The API serves the waitlist page at `/`, so it's live at
`https://lock-in-mode-api.vercel.app/` as soon as a deploy with ADR 0037 is out. Check
`/`, `/static/site.css` and `/api/v1/waitlist/count` answer.

**A domain of your own** (about $10–15 a year):
1. Pick a name and buy it at a registrar that sells close to cost (Cloudflare Registrar,
   Porkbun or Namecheap). Compare the **renewal** price, not just year one. Ideas:
   `lockinmode.app`, `lockinmode.com`, `getlockinmode.com`.
2. Vercel → project `lock-in-mode-api` → **Settings → Domains** → **Add** the domain
   (e.g. `lockinmode.app`), and `www.lockinmode.app` redirecting to it.
3. Vercel shows the DNS records to create (an `A` record for the bare domain, a `CNAME`
   for `www`). The domain's DNS lives in Cloudflare: add exactly those records there and
   set each to **DNS only** (grey cloud, not proxied), or Vercel can't issue the
   certificate. HTTPS is set up by Vercel once the records are seen (minutes, sometimes
   up to a day).
4. Open `https://<your domain>/`. The mobile app keeps using the `vercel.app` address;
   nothing else changes.

**Links for each bio** (the `?s=` tag is how the report tells sources apart):
`https://<your domain>/?s=tiktok`, `?s=instagram`, `?s=youtube`, `?s=linkedin`, `?s=x`,
`?s=reddit`. Use a new tag for anything you want counted on its own (`?s=reel-legday`).

**Settings** (Vercel → Settings → Environment Variables, then redeploy), only if you want
to change the defaults: `WAITLIST_FOUNDING_DISCOUNT_PERCENT` (50), `WAITLIST_TOP_SPOTS`
(20), `WAITLIST_LAUNCH_LABEL` (soon; shown as "Launching soon"), `WAITLIST_COUNT_SHOWN_FROM` (100).

**Reading it:** with the Supabase values in your `.env` (session pooler, port 5432), from
`backend/`: `uv run python -m lock_in_mode_api.waitlist_report --friends`, and
`--csv waitlist.csv` for the launch email. The CSV holds people's emails: keep it off
GitHub and delete it when you're done.

## 7. Giving Lock In Pro by hand (ADR 0041)
Promo passes, for testers and creators (buying is §11). Find the person's id (`id` in
`GET /me`, or `account.id` in their "Download my data" file). With the Supabase values in
your `.env` (session pooler, port 5432), from `backend/`:

    uv run python -m lock_in_mode_api.pro_grant <user id> --days 30   # or --forever
    uv run python -m lock_in_mode_api.pro_grant <user id> --end       # end their promos
    uv run python -m lock_in_mode_api.pro_grant <user id> --founding  # founding member (ADR 0054)

`--founding` is for someone who joined the waitlist with an address that isn't their Google
one. Do it only when their email comes FROM that address and it's on the waitlist.
They see it the next time the app loads it (pull Settings, or reopen the app). Prices on
the Pro screen come from `PRO_MONTHLY_PRICE_USD` (4.99), `PRO_YEARLY_PRICE_USD` (29.99) and
`PRO_TRIAL_DAYS` (14) in Vercel's environment variables, only if you change the defaults.

## 8. The web app (ADR 0042)
Nothing to set up: every deploy builds it (`npm run web:build` in the deploy job) into
`backend/web_app/` and it goes live with the API at **https://lockinmode.org/app/** (and
`$API_URL/app/`). The deploy job then checks the page, a reload on `/app/settings`,
`/app/precache.json` and the Content-Security-Policy header (from `backend/vercel.json`).
If that step fails, the API is live but the web app isn't right: its error says which.

To try a build locally: from `mobile/`, `npm run web:build`, then from `backend/`,
`uv run uvicorn lock_in_mode_api.main:app --port 8000` and open
http://localhost:8000/app/ (Chrome's device toolbar to look like a phone). Delete
`backend/web_app/` afterwards if you like: it's never committed.

## 9. The Android build and Google sign-in (ADR 0051)
Run everything from `mobile/`, signed in to your own Expo account.

1. **Connect the project (once):** `npx eas-cli@latest login`, then `npx eas-cli@latest init`.
   It writes the project's id into `app.json`: commit that.
2. **Build:** `npx eas-cli@latest build --platform android --profile development`. Say yes to
   "Generate a new Android Keystore". EAS keeps it. Open the link on the phone to install.
3. **The build's fingerprint:** `npx eas-cli@latest credentials --platform android` →
   `development` → copy the **SHA1 Fingerprint**.
4. **Google Cloud** (console.cloud.google.com, a project named Lock In Mode) → *Google Auth
   Platform*:
   - **Branding**: the app's name and your email. **Audience**: External; while it says
     "Testing", add each tester's Gmail address under *Test users*.
   - **Clients → Create client → Android**: package `org.lockinmode.app` and the SHA-1.
     Nothing to copy: it only has to exist.
   - **Clients → Create client → Web application**: under *Authorised redirect URIs* add
     BOTH `https://www.lockinmode.org/delete-account` and
     `https://lockinmode.org/delete-account` (the website's delete page, ADR 0052; the site
     sends people to the www address). Copy its **Client ID**.
5. **Vercel → Environment Variables:** `GOOGLE_CLIENT_IDS` =
   `["<the WEB client id>"]` (the bare id works too; anything else leaves Google sign-in off,
   it never stops the server). Never the client *secret*. Then CI → Run workflow.
   `curl $API_URL/api/v1/auth/providers` shows the id.
6. **Run it:** `npx expo start --tunnel` and open the new Lock In Mode app on the phone.
   For Expo Go (iPhone), press `s` in the terminal first.

The picker opens but nothing happens after choosing an account? The SHA-1 or the package in
the **Android** client is wrong. No button at all? `GOOGLE_CLIENT_IDS` isn't live yet, or the
app is running in Expo Go. Google Play signs the store version with its OWN key: when the app
is there, add a second Android client with the SHA-1 from Play Console → App signing.

A new build is needed only when a native package changes. Everything else reloads as before.

**Before every store upload:** `npx eas-cli@latest build --platform android --profile preview`,
install it on a real phone and open it. Development builds and the web app can't show a crash
that only a release build has (ADR 0063).

**If an installed app closes at once,** the phone knows why. Turn on USB debugging, connect it,
and with Google's `platform-tools`: `adb logcat -c`, open the app, `adb logcat -d -b crash`.

## 10. What Google Play asks for (ADR 0052)
- **Store graphics:** `art/store/` (icon, feature graphic, 8 phone screenshots in order; its README
  has the alt texts, `make_store.py` rebuilds them). The app's own icons: `python3 art/brand/export_icons.py`.
- **Permissions** (ADR 0059): internet, vibration, sound, notifications and starting with the phone
  (for reminders). Anything else in Play's list came from a new package: block it in `app.json`.
- **Terms of service** (asked for with the trader status, App content): `https://lockinmode.org/terms`.
  Changing them: `web/terms.html` AND `TERMS_UPDATED`.
- **Privacy policy:** `https://lockinmode.org/privacy`. **Delete account URL:**
  `https://lockinmode.org/delete-account`. Both show `CONTACT_EMAIL` (default
  modelockin18@gmail.com).
- The policy must stay true. A new kind of data, a new company that handles it, or billing
  changes `web/privacy.html` AND `PRIVACY_UPDATED` in `web/site.py`, in the same commit. A new
  database table fails `test_privacy.py` until it's considered.
- **A deletion email arrives:** send them to the delete page if they used Google. For a guest,
  delete by hand only when it's certain which account is theirs; never guess. A waitlist
  address: only when the email comes from that address.

## 11. Selling Lock In Pro (ADR 0054)
Google Play sells it, RevenueCat tells our server. Nothing is for sale until
`PRO_BUYING_OPEN=true` AND both keys are set, so all of this can be prepared early. You need
the verified Play account (§10) and one build uploaded to a testing track first: Google
doesn't know the app before that.

1. **Play Console → payments profile:** set up the merchant account (your bank account), or
   subscriptions can't be created.
2. **Play Console → Monetize with Play → Products → Subscriptions.** The ids can never be
   changed, and the server knows exactly these:

   | What | Id | Price | Eligibility | Tags |
   |---|---|---|---|---|
   | Subscription | `lock_in_pro` | | | |
   | Base plan | `yearly` | $29.99, Pakistan Rs 1,999; auto-renewing | | |
   | Base plan | `monthly` | $4.99, Pakistan Rs 299; auto-renewing | | |
   | Offer on `yearly` | `trial` | 14 days free | New customers: never had this subscription | |
   | Offer on `yearly` | `founding-trial` | 14 days free, then 1 year at 50% | Developer determined | `founding`, `rc-ignore-offer` |
   | Offer on `yearly` | `founding` | 1 year at 50% | Developer determined | `founding`, `rc-ignore-offer` |
   | Offer on `monthly` | `founding-monthly` | 12 months at 50% | Developer determined | `founding`, `rc-ignore-offer` |

   Activate every base plan and offer. Grace period: 7 days. The tag `founding` matters:
   without it everyone would be offered half price.
3. **RevenueCat** (app.revenuecat.com, free account): a project "Lock In Mode", a Play Store
   app with package `org.lockinmode.app`, and Google's service account key
   (their guide: *Google Play service credentials*; it can take 36 hours to start working).
   - **Products:** import both base plans. **Offerings:** one called `default`, current, with
     the packages *Annual* (`yearly`) and *Monthly* (`monthly`).
   - **Project settings → restore behaviour:** "Transfer to new App User ID" (the default).
   - **API keys:** the app's public key (`goog_...`) and a new **secret** key for API **v1**
     (`sk_...`).
   - **Integrations → Webhooks:** `https://lock-in-mode-api.vercel.app/api/v1/webhooks/revenuecat`,
     and an Authorization header value you make up
     (`python3 -c "import secrets; print(secrets.token_urlsafe(32))"`).
4. **Vercel → Environment Variables** (the last two are secrets: never in chat, never in git):

   | Name | Value |
   |---|---|
   | `REVENUECAT_PUBLIC_KEY` | `goog_...` |
   | `REVENUECAT_SECRET_KEY` | `sk_...` |
   | `REVENUECAT_WEBHOOK_AUTH` | the same words as in the webhook's Authorization header |
   | `REVENUECAT_SANDBOX` | `true` while testing, removed at launch |
   | `PRO_BUYING_OPEN` | `true` last, once the rest works |

   Then CI → Run workflow. A wrong value keeps buying closed and is named in Vercel's logs; it
   never stops the server.
5. **Test it** with a real phone, the app installed from the testing track, and the tester's
   Gmail under Play Console → Settings → *License testing* (they pay nothing, and a year lasts
   about half an hour). Buy, cancel in Google Play, let it renew, restore on a second account.
   RevenueCat → Webhooks → *Send test event* must answer 200.
6. **Before the first real sale:** Vercel Pro (the free plan is for non-commercial use), remove
   `REVENUECAT_SANDBOX`, set `WAITLIST_FOUNDING_UNTIL` to launch day (like
   `2027-02-01T00:00:00+05:00`), and in Play's data safety form add *Purchase history*
   (collected, required, app functionality) and *Approximate location*.

RevenueCat not answering: everyone keeps the Pro they have, and a missed renewal is looked up
when the person opens the app. Someone says "I paid and I'm not Pro": search their account
number in RevenueCat, then have them tap Restore purchases on the Pro screen.

## 12. Ads for free accounts (ADR 0062)
`ADS_MODE` in Vercel is the switch: `off`, `test` or `real`. Change it, then CI → Run workflow.
It works at once for everyone, without an app update.

**Never tap our own real ads**, and ask nobody to: Google closes accounts for it. Every try-out
happens with `test`, whose ads say "Test Ad".

1. **Now:** `ADS_MODE=test`, and an app build that has the ad library. Try all three places.
2. **AdMob** (admob.google.com, with the Play account's Google sign-in; one account per person):
   add the Android app ("not listed yet" is fine) and three ad units: *Interstitial*, *Native
   advanced* and *Rewarded* (reward: 1 "workout change").
   - **Privacy & messaging:** create the European regulations message and the US states message for
     this app. Without them people there get no ads.
   - **Blocking controls:** block weight loss, cosmetic procedures and body modification, dating,
     references to sex, significant skin exposure and gambling; ad content rating PG.
3. **`mobile/app.json`:** `androidAppId` is our app id, the one with `~` (done 2027-01-01). Changing
   it needs a new EAS build.
4. **Vercel**, the ad units, the ones with `/` (public, not secrets):

   | Name | Ad unit | Value |
   |---|---|---|
   | `ADMOB_FULL_SCREEN_UNIT` | Interstitial `after-workout` | `ca-app-pub-2013715398105489/7641460793` |
   | `ADMOB_CARD_UNIT` | Native advanced `card` | `ca-app-pub-2013715398105489/3424470456` |
   | `ADMOB_VIDEO_UNIT` | Rewarded `change-video` | `ca-app-pub-2013715398105489/4047286988` |

   They do nothing while `ADS_MODE=test`. https://lockinmode.org/app-ads.txt then names our account.
5. **Play Console → App content:** "contains ads" yes, advertising ID yes (advertising), and the
   data safety form as in the answer sheet.
6. **Once the app is public:** link it to its store page in AdMob and wait for the review (a few
   days). Then `ADS_MODE=real`. Vercel Pro first: the free plan is for non-commercial use.

## Free-plan limits to watch (ADR 0031)
- **Vercel Hobby**: non-commercial use only: **move to Pro ($20/month) or a container
  host before the app earns money.** 1M invocations, 4 h of active CPU and 360 GB-h of
  memory a month (Usage tab): about 2,500 monthly active users. Past a limit it stops
  serving until the month is over.
- **Supabase**: 500 MB database (Database → Reports); past it the database turns
  read-only. Free projects pause after a week without activity: restore from the
  dashboard.
- **Upstash**: 500K commands a month (only sign-ins and exports use it).
- **GitHub**: scheduled workflows (cleanup, backup) switch off after 60 days without a
  commit. Switch them back on in the Actions tab.

## Every day after this
- Push or merge to `main` → tests → migrate → deploy → live check. A red `Deploy API` job
  means the new version isn't serving; the previous one still is (Vercel → Deployments).
- Migrations run before the new code goes live, while the old version still serves:
  keep them backwards-compatible (add first, remove in a later release).
- Never deploy from your laptop (`vercel` in a terminal): only CI deploys, after the tests.
- Changed a variable on Vercel? It applies from the next deployment: redeploy with
  **CI → Run workflow**. Vercel's own *Redeploy* works too, but drops the commit id
  (`/health/live` then says `"version":"dev"` until the next CI deploy).
- A secret ever shows in a log (this repo's logs are public): delete that run's logs
  (run → ⋯ → Delete all logs) AND change the secret. Deleting alone isn't enough.

## Restoring a backup (last resort)
1. Actions → Database backup → a run → download the artifact.
2. Decrypt: `gpg --decrypt --output lockin.dump lockin-<date>.dump.gpg` (asks for
   `BACKUP_PASSPHRASE`).
3. Restore into a **new, empty** Postgres (a second Supabase project, or local Docker),
   never straight over the live one:
   ```bash
   docker run --rm -v "$PWD:/in" -e RESTORE_URL="<that database's connection string>" \
     postgres:17-alpine sh -c '
       set -e
       pg_restore --list /in/lockin.dump \
         | grep -vE " (SCHEMA - public|COMMENT - SCHEMA public) " > /tmp/restore.list
       pg_restore --no-owner --no-privileges --exit-on-error \
         --use-list=/tmp/restore.list --dbname="$RESTORE_URL" /in/lockin.dump'
   ```
   The backup holds only the app's tables (the `public` schema), not Supabase's own
   parts. Every database already has a `public` schema, so the list skips creating it.
   These are the same commands the nightly backup runs to test each copy.
4. Check it, then point the API's `POSTGRES_*` (Vercel and GitHub) at it.
5. **Accounts erased after the backup was taken come back** (ADR 0028, known gap): erase
   them again before opening the API to users.
