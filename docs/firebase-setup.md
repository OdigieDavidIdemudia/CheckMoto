# Firebase setup

CheckMoto uses Firebase for two things only:

- **Authentication** (Google and email/password)
- **Hosting** for the static Next.js PWA

It does **not** use Firebase Storage at launch. Inspection audio and photos are stored by
the FastAPI service on its Render disk and served only through authenticated endpoints.

The free **Spark** plan is enough for Auth and Hosting. Do not enable Blaze or Cloud
Storage unless you later move media off Render.

## 1. Create the project

1. Open <https://console.firebase.google.com>.
2. **Add project**.
3. Project name: `CheckMoto`.
4. Project ID: use `checkmoto` if Firebase offers it. If it is taken, use
   `checkmoto-app` and send me the exact ID so I can update `firebase.json`, the auth
   domain and the deployment docs.
5. Google Analytics is optional; it is not required.

## 2. Enable sign-in

**Build → Authentication → Get started.**

Enable both providers:

- **Email/Password** — enable it. Email-link sign-in is not used.
- **Google** — enable it. Choose a support email you actually own. The project's public
  name should be `CheckMoto`.

Then open **Authentication → Settings → Authorized domains** and make sure these are
present:

- `localhost`
- `checkmoto.web.app` (or `<your-project-id>.web.app`)
- `checkmoto.firebaseapp.com` (or `<your-project-id>.firebaseapp.com`)

Add any custom domain later, for example `checkmoto.ng`.

If Google shows an OAuth consent screen prompt, use:

- App name: `CheckMoto`
- User support email: your real inbox
- Developer contact: your real inbox
- App domain: your Hosting URL
- Privacy policy: `https://<your-project-id>.web.app/privacy`
- Terms: `https://<your-project-id>.web.app/terms` once that page exists

## 3. Create the web app config

**Project settings → General → Your apps → Web (`</>`).**

Register the app as `CheckMoto Web`. Copy these four values:

- `apiKey`
- `authDomain`
- `projectId`
- `appId`

Send them to me, or put them in `web/.env.local`:

```dotenv
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
NEXT_PUBLIC_FIREBASE_API_KEY=...
NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=...
NEXT_PUBLIC_FIREBASE_PROJECT_ID=...
NEXT_PUBLIC_FIREBASE_APP_ID=...
```

These values are public by design. They are still kept out of git.

## 4. Create the server service account

**Project settings → Service accounts → Generate new private key.**

This downloads a JSON file. The FastAPI server uses it to verify Firebase ID tokens.
Keep it out of git. Two ways to provide it:

- Local: save it outside the repo, then set
  `GOOGLE_APPLICATION_CREDENTIALS=C:\path\to\service-account.json` in `.env`.
- Render: paste the whole JSON as one line into `FIREBASE_CREDENTIALS_JSON`.

Also set `GOOGLE_CLOUD_PROJECT` to the Firebase project ID.

Never paste the private key into chat, a commit, a screenshot or a public issue.

## 5. Hosting

The repository already has `firebase.json` for the static export in `web/out`.

```powershell
cd C:\Users\DELL\Documents\Projects\CheckMoto
copy .firebaserc.example .firebaserc
# edit .firebaserc if your project ID is not "checkmoto"

cd web
npm ci
$env:NEXT_PUBLIC_API_URL="https://checkmoto-api.onrender.com"
$env:NEXT_PUBLIC_FIREBASE_API_KEY="..."
$env:NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN="<project-id>.firebaseapp.com"
$env:NEXT_PUBLIC_FIREBASE_PROJECT_ID="<project-id>"
$env:NEXT_PUBLIC_FIREBASE_APP_ID="..."
npm run build
cd ..

npx firebase-tools login
npx firebase-tools deploy --only hosting
```

The first deploy creates `https://<project-id>.web.app`. Add that domain to the Render
API's `CHECKMOTO_CORS_ORIGINS` and to the CSP `connect-src` allow-list in `firebase.json`.

## 6. What to send back

Send:

1. The project ID.
2. The four web config values.
3. Confirmation that Email/Password and Google are enabled.
4. The Hosting URL after the first deploy.

Do **not** send the service-account JSON in chat. Put it in `.env` locally and in the
Render dashboard.

## Current code expectations

| Setting | Where it is read |
|---|---|
| Web config | `web/lib/firebase.ts` |
| Project ID for token verification | `GOOGLE_CLOUD_PROJECT` in `app/config.py` |
| Service account | `FIREBASE_CREDENTIALS_JSON` or `GOOGLE_APPLICATION_CREDENTIALS` in `app/auth.py` |
| Hosting root and headers | `firebase.json` |
| API origin for CORS | `CHECKMOTO_CORS_ORIGINS` in `app/config.py` |
