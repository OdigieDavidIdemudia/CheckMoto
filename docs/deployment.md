# Deployment

Target: **Firebase Hosting** (Next.js static export) + **Render** (FastAPI container) +
**Neon** (PostgreSQL) + **Firebase Auth** + **Google AI Studio** (Gemini).

For the console click-through, see `docs/firebase-setup.md`.

## 1. Neon

1. Create a project (region closest to Lagos/London).
2. Copy the **pooled** connection string. Change the scheme and keep TLS:

```
postgresql+asyncpg://USER:PASSWORD@ep-xxx-pooler.eu-central-1.aws.neon.tech/checkmoto?sslmode=require
```

3. Tables are created on first boot (`create_all`), and the 25 vehicles + 18 checklist
   items are seeded automatically when the database is empty. To seed manually:

```powershell
$env:DATABASE_URL="postgresql+asyncpg://..."
python -m app.seed --db
```

> No Alembic yet. Once real users exist, add migrations before changing columns;
> `create_all` does not alter existing tables.

## 2. Firebase

Full click-through: `docs/firebase-setup.md`.

1. Create a project. Use the project ID `checkmoto` if available; otherwise record the
   real ID and update `firebase.json`, `.firebaserc`, this document and the CSP.
2. Enable **Authentication → Sign-in method → Email/Password** and **Google**.
3. Add a **Web app** and copy the four config values into `web/.env.local` (see
   `web/.env.example`).
4. Create a **service account** (Project settings → Service accounts → Generate new
   private key). Keep the JSON out of git. The API reads it from
   `FIREBASE_CREDENTIALS_JSON`, or from a path in `GOOGLE_APPLICATION_CREDENTIALS`.
5. Add the Hosting domain under **Authentication → Settings → Authorized domains**.
6. Firebase Storage is **not** required at launch. Media stays on the Render disk and is
   served only through authenticated API endpoints.

## 3. Render (API)

`render.yaml` is a blueprint. In the dashboard:

| Env var | Value |
|---|---|
| `CHECKMOTO_ENV` | `production` |
| `CHECKMOTO_UPLOAD_DIR` | `/data/uploads` |
| `DATABASE_URL` | Neon pooled URL (asyncpg scheme) |
| `CHECKMOTO_CORS_ORIGINS` | `https://checkmoto.web.app` (exact, comma-separated) |
| `GEMINI_API_KEY` | one or more keys, comma-separated |
| `OPENCODE_GO_API_KEY` | fallback key; only `deepseek-v4.1-flash` is called |
| `GOOGLE_CLOUD_PROJECT` | Firebase project id |
| `FIREBASE_CREDENTIALS_JSON` | full service-account JSON, single line |

Production defaults matter:

- `CHECKMOTO_ALLOW_INSECURE_AUTH` defaults to **false** when `CHECKMOTO_ENV` is not
  `local`, so every request needs a Firebase token.
- `CHECKMOTO_GEMINI_MOCK` defaults to **false**, so grading calls Gemini; if Gemini is
  exhausted the OpenCode Go fallback (`deepseek-v4.1-flash`) is used automatically.
- `/uploads` is **not** mounted; media is served only through
  `GET /api/inspections/{id}/media/{audio|dashboard}` after an owner check.

Health check: `/health` (alias `/healthz`).

## 4. Firebase Hosting (web)

The PWA is a static export, so it deploys as `web/out` with `firebase deploy --only
hosting`.

```powershell
cd web
npm ci
$env:NEXT_PUBLIC_API_URL="https://checkmoto-api.onrender.com"
$env:NEXT_PUBLIC_FIREBASE_API_KEY="..."
$env:NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN="checkmoto.firebaseapp.com"
$env:NEXT_PUBLIC_FIREBASE_PROJECT_ID="checkmoto"
$env:NEXT_PUBLIC_FIREBASE_APP_ID="..."
npm run build
cd ..

copy .firebaserc.example .firebaserc   # set your project id
npx firebase-tools login
npx firebase-tools deploy --only hosting
```

`firebase.json` at the repo root declares:

- `public: web/out`, SPA rewrite to `index.html`
- security headers, including **`camera=(self), microphone=(self)`** so recording works
- a CSP that allows Firebase Auth popups and the API origin
- immutable caching for `/_next/static/**`, `no-cache` for `index.html`
- emulator ports for local Auth/Hosting testing

Auth providers and authorized domains are configured in the Firebase console; the CLI
does not deploy them. Use `npx firebase-tools emulators:start --only auth,hosting` for a
local emulator run.

**Before the first deploy, update the CSP** in `firebase.json`:

- `connect-src` must include your API origin. The placeholder is
  `https://checkmoto-api.onrender.com`.
- `frame-src` must include `<project>.firebaseapp.com`.
- Replace every `checkmoto` host if the project ID differs.

Do **not** set `NEXT_PUBLIC_DEMO` in production; it enables the checklist auto-fill.

The Hosting domains (`<project>.web.app`, `<project>.firebaseapp.com`) are authorized
for Auth automatically. A custom domain must be added under Authentication → Settings →
Authorized domains.

### Alternative: Vercel

`web/vercel.json` is kept for teams that prefer Vercel. Set the same four
`NEXT_PUBLIC_*` variables and deploy the `web` directory.

### Cache and service worker

- HTML is served `no-cache` on `/`, `/index.html` and `**/*.html`.
- `sw.js` is versioned (`checkmoto-v2`), navigation requests are network-first, and old
  caches are deleted on activate. A cache-first shell could serve the previous build for
  up to an hour after a deploy and hide new features.

## 5. Smoke test

```powershell
curl https://checkmoto-api.onrender.com/health
curl https://checkmoto-api.onrender.com/api/vehicles
curl "https://checkmoto-api.onrender.com/api/vin/1HGCM82633A004352"
curl "https://checkmoto-api.onrender.com/api/preview/1HGCM82633A004352"
```

Then in the app: sign in, complete onboarding, grade a car, open Verdicts.

## 6. Security checklist

- [ ] `CHECKMOTO_ALLOW_INSECURE_AUTH` is not set in production.
- [ ] CORS lists only the Hosting origin (`https://checkmoto.web.app`).
- [ ] CSP `connect-src` names the real API host, not the placeholder.
- [ ] `Permissions-Policy` keeps `camera=(self), microphone=(self)`.
- [ ] Service-account JSON is an env var, never committed.
- [ ] Media is private (default) and only served by the authenticated endpoint.
- [ ] Uploads live on a persistent disk, not the ephemeral container filesystem.
- [ ] Account deletion removes the user, their inspections, and their media.
- [ ] Privacy notice updated with the real company name and contact.

## 7. Known gaps before public launch

| Gap | Risk | Fix |
|---|---|---|
| Free Render instances are ephemeral | Media disappears on restart | Paid disk (blueprint sets one) or Firebase Storage |
| No rate limiting | Abuse of `/api/grade` and Gemini quota | Per-uid token bucket at the edge or in FastAPI |
| No migrations | Schema drift after first deploy | Introduce Alembic |
| Gemini live path untested | First real call may fail on schema/model | Run one real grade with a key |
| Model weights not in the image | Reference matching needs a fetch/mount | Bake `models/` or mount a volume |
| Logs contain VINs | Personal data in logs | Redact query/path logs |
| CSP has a placeholder API host | Deployed app blocks its own API calls | Update `connect-src` before deploying |

## 8. Rollback

Render keeps previous deploys; use **Rollback** on the service. Neon keeps a restore
window on paid plans; take a branch before schema changes.
