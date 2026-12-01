# CheckMoto

Hardware-free pre-purchase used-car inspection and price correlation for the Nigerian market.
Grade a car A+ to F from a guided checklist plus engine audio, dashboard photos and a VIN check.

The grading engine is **Ofure** (Esan/Edo for peace). Its formulas remain the ones in
`car_diagnostic_app_spec.json`; the name is descriptive. Audio and image calibration lives
outside the app, in `..\CheckMotoLab`.

- **Plan:** `car_diagnostic_app_plan.md`
- **Spec (source of truth for formulas):** `car_diagnostic_app_spec.json`
- **Build status:** `BUILD_READINESS.md`
- **Design tokens:** `design/README.md`

## Repository layout

```
app/                     FastAPI backend and grading engine
web/                     Next.js PWA (brand, consent, focus-mode inspection)
  app/privacy/           Privacy and consent notice
  components/            CheckMotoApp, service worker registration
  lib/consent.ts         Consent record (versioned, stored locally)
  main.py                Routes: vehicles, checklist, grade, inspections
  grading_engine.py      Deterministic A+..F scoring (Python)
  service.py             Year/condition pricing, checklist resolution, grading
  ai.py                  Gemini multimodal assessment (mock in local mode)
  audio_analysis.py      Offline engine audio decode + knock/rumble scoring
  photo_prep.py          Dashboard photo normalisation before vision
  negotiation.py         Summary and WhatsApp-style negotiation script
  models.py              SQLAlchemy models (users, vehicles, checklist_templates, inspections)
  seed_data.py           25 confirmed vehicles + 18 universal checklist items (estimates)
  seed.py                Seed and export script
  auth.py                Firebase ID token verification
  config.py              Environment settings
lib/                     Offline TypeScript scoring engine (Layer 1)
  grading.ts             Must match app/grading_engine.py exactly
  grading.test.ts        Runs the shared fixtures
shared/grading_fixtures.json   12 cases both engines must pass
data/                    Reviewed estimate tables
tests/                   API smoke test
design/                  Design standards
```

**Deployment:** see `docs/deployment.md` (Firebase Hosting + Render + Neon + Firebase Auth)
and `docs/firebase-setup.md` for the console steps.

## Local setup (no accounts needed)

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

Then the PWA:

```powershell
cd web
npm install
npm run dev
```

Open http://localhost:3000. Do **not** run `npm run build` while `npm run dev` is
running: the build overwrites `.next` and the dev server starts serving 404s for its
own chunks. Stop dev first.

### Testing on Android

`getUserMedia` needs a secure context, so `http://<lan-ip>:3000` will not prompt for the
microphone. Use adb reverse:

```powershell
adb reverse tcp:3000 tcp:3000
adb reverse tcp:8000 tcp:8000
adb shell am start -a android.intent.action.VIEW -d "http://localhost:3000"
```

The PWA then runs at `http://localhost:3000` inside the device, which is a secure
context, and reaches the API at `http://127.0.0.1:8000` through the second tunnel.

### Desktop

At 1024px and wider the app switches to a left sidebar (Inspect, Verdicts, Settings,
privacy) and a wider content column. Phones keep the bottom tabs. The desktop layout is
tested with Playwright at 1440×900.

The VIN gate also serves as the homepage: a short hero, a free VIN check, an illustrative
sample verdict, the three-step flow, and a direct comparison of what a history report cannot
tell you. It deliberately uses no invented statistics or testimonials. The designed homepage
is the default at `/`; use `/?app=1` to skip it and open the VIN gate. When Firebase auth is
enabled, the same homepage is shown before sign-in. The public nav carries section links,
Login, the primary CTA and a persisted light/dark toggle; `/privacy` uses the same nav,
footer and theme.

First start creates `checkmoto.local.db`, seeds 25 vehicles and 18 checklist items, and serves:

| Endpoint | Purpose |
|---|---|
| `GET /healthz` | Status, vehicle count, mock AI flag |
| `GET /api/vehicles?q=camry` | Vehicle catalogue |
| `GET /api/vehicles/{id}` | One vehicle |
| `GET /api/vehicles/{id}/checklist?persona=beginner` | Persona-specific checklist with tier-adjusted repair costs |
| `POST /api/grade` | JSON grade request |
| `POST /api/grade/upload` | Multipart grade request with `audio` and `dashboard` files |
| `POST /api/vin/resolve` | Validate + decode a VIN, return or create the car |
| `GET /api/vin/{vin}/community` | Opt-in prior inspections for that VIN |
| `GET /api/history/{vehicle_id}` | Free NHTSA recalls and complaints |
| `GET /api/evidence/bundles` | Capture bundles and the items each one checks |
| `POST /api/evidence/analyze` | Suggestions from audio or photos |
| `GET /api/inspections` | Signed-in user's inspections |
| `GET /api/inspections/{id}` | One inspection |
| `GET /api/inspections/{id}/verify` | Owner-only report and media hash verification |
| `GET /api/inspections/{id}/evidence/{index}` | Owner-only per-item photo/audio evidence |
| `GET /api/inspections/{id}/media/{kind}` | Owner-only audio, dashboard or VIN media |
| `GET /docs` | OpenAPI UI |

Local mode sets `CHECKMOTO_ALLOW_INSECURE_AUTH=true` (no token needed) and
`CHECKMOTO_GEMINI_MOCK=true` (deterministic AI stand-in). Copy `.env.example` to `.env`
to change either.

### Grade a car with curl

```bash
VID=$(curl -s http://127.0.0.1:8000/api/vehicles | jq -r '.[] | select(.model=="Camry") | .id')
curl -s "http://127.0.0.1:8000/api/vehicles/$VID/checklist?persona=beginner"
```

Send every checklist item back with a status of `pass`, `fail`, `minor_wear`, or `unsure`:

```json
{
  "vehicle_id": "<VID>",
  "condition_type": "tokunbo",
  "model_year": 2016,
  "asking_price_ngn": 7900000,
  "answers": [
    { "item_id": "<checklist id>", "status": "pass" },
    { "item_id": "<checklist id>", "status": "fail" }
  ]
}
```

Missing answers are rejected with 422. Every item must be answered.

## Tests

```powershell
# Python engine against the shared fixtures
.\.venv\Scripts\python -m pytest app -q

# API smoke test (health, catalogue, checklist, grading, dealbreaker, history)
Remove-Item -Force checkmoto.test.db -ErrorAction SilentlyContinue
.\.venv\Scripts\python tests\test_api.py

# Offline audio analysis (synthetic clean vs knock clip)
.\.venv\Scripts\python tests\test_audio.py

# Evidence bundles: audio suggestions, photo fallbacks
.\.venv\Scripts\python tests\test_evidence.py

# VIN validation, decode, ad-hoc resolve, cache
.\.venv\Scripts\python tests\test_vin.py

# Community VIN history: opt-in, redaction, withdrawal
.\.venv\Scripts\python tests\test_community.py

# Reference fingerprints: ingest, match, storage
.\.venv\Scripts\python tests\test_references.py

# Gemini fallback: failure switches to deepseek-v4.1-flash
.\.venv\Scripts\python tests\test_fallback.py

# TypeScript engine against the same fixtures
node --test lib/grading.test.ts
```

Both engines must pass `shared/grading_fixtures.json`. Change one, change both.

## Data and AI notes

- Every price in `app/seed_data.py` is an **estimate** (`price_source: estimate`).
  Replace with scraped Jiji/Carloaded/Cars45 medians before launch.
- Prices step down 4.5% per model year below 2022 with a 55% floor
  (`YEAR_GROWTH_PER_YEAR`, `YEAR_FLOOR`).
- Repair costs scale by brand tier: Japanese 1.0, Korean 0.95, American 1.2, German luxury 1.6.
- Gemini returns severity bands (`none`, `minor`, `moderate`, `severe`) mapped to
  0, 5, 10, 20 penalty points. A critical fault forces grade F and caps the score at 35.
- Gemini access uses `app/gemini_client.py` (REST `v1beta` over httpx). Multiple keys
  rotate per request and fail over on 429/403/quota; models fall back in order. Audio is
  transcoded to 16 kHz mono WAV because Gemini does not accept the browser's WebM/Opus.
  Check keys without spending tokens:

```powershell
python -m app.gemini_client --check
```

- **Fallback model:** if Gemini is exhausted, unavailable or times out, the only fallback
  is OpenCode Go `deepseek-v4.1-flash` (`app/opencode_go.py`, base
  `https://opencode.ai/inference/go/openai/v1`). No other model is allowed. It sees text
  and images; audio is skipped and the assessment says so. A failed Gemini opens a
  five-minute circuit breaker so callers do not pay the timeout on every request.

```powershell
python -m app.opencode_go --check
```

- The default Gemini model is `gemini-3.8-flash`, with `gemini-3.7-flash` and
  `gemini-3.5-flash` behind it. Older models such as `gemini-2.5-flash` return 404 for
  keys created after retirement.
- Audio: `app/audio_analysis.py` decodes with PyAV (bundled FFmpeg) and scores knock
  onsets, crest factor, and rumble. The higher of local and Gemini severity is used.
  This is a v0 heuristic; see `docs/audio-photo-pipeline.md` for the model roadmap.
- Photos are normalised with Pillow (EXIF rotate, 1600 px cap, metadata stripped) before
  any vision model sees them.

## Evidence bundles and verification

One capture answers several items (`app/evidence.py`):

| Bundle | Capture | Items |
|---|---|---|
| `cold_start` | 15s audio | engine_knock, timing_chain, engine_mounts |
| `engine_bay` | 2 photos | engine_oil, oil_leaks |
| `cluster` | 2 photos: key-on and running | dashboard_lights |
| `interior` | 2 photos | flood_damage, seat_belts |
| `wheels` | 2 photos | tyres_brakes, cv_boots |

`POST /api/evidence/analyze` returns suggestions with status, confidence and a
rationale. Audio is analysed locally; photos go to Gemini (mock returns low-confidence
passes without a key). The user applies suggestions, and the applied answers carry
`source` (`audio`/`image`) and confidence.

Each checklist item also has an inline **Evidence for this check** control: take or attach
one photo (or audio for the engine-sound bundle), optionally ask the analyser to check it,
and apply the suggestion without leaving the question. The attachment is uploaded with
the grade, stored privately, sealed in the evidence receipt, and served only through
`GET /api/inspections/{id}/evidence/{index}`. Retaking a photo replaces it; deleting the
verdict deletes it.

**A+ requires media verification of media-capable dealbreakers** (`engine_knock`,
`dashboard_lights`). A self-reported pass caps the score at 94. A clip that contradicts a
self-pass (a knock while the user said pass) keeps the item unverified and the audio
penalty applies. `transmission_engagement` and `flood_damage` remain self-only until
capture exists, so they do not gate A+.

## VIN verification (compulsory)

A VIN is required to start an inspection. `POST /api/vin/resolve` validates it, decodes it
through NHTSA vPIC, and returns the catalogue car — or creates an ad-hoc car when the VIN
falls outside the Top 25 / 2005–2022 (zero medians, so grading runs without a price
benchmark). Results are cached forever in `vin_decodes`.

If the plate cannot be read or the seller refuses, the user must record a reason and
attach a photo of the VIN plate or engine number. Grading rejects a request with neither a
VIN nor that evidence.

- Check digit is enforced for North American VINs; JDM/European VINs often do not comply,
  so a failure is a warning, not a rejection.
- A decoded mismatch is a prominent advisory, never an automatic F.
- Out-of-catalogue cars are graded on mechanics only: `skip_price` sets P = 0, no offer,
  and the verdict says the benchmark is unavailable.

## Free vehicle history

`GET /api/history/{vehicle_id}` returns NHTSA recalls and complaints by make/model/year,
cached for 30 days. An empty result is worded "No records found — this is not a clean bill
of health", never "clean". US records only; it says nothing about Nigerian repairs, flood,
or a tampered odometer. Paid US/Canada history reports are a future add-on.

### Community VIN history (opt-in)

`GET /api/vin/{vin}/community` shows prior CheckMoto inspections for the same VIN. It is
governed by the separate **contribution** consent, which is off by default:

- Only inspections whose owner currently grants contribution consent are returned.
- The payload is redacted to grade, score, model year, vehicle label and date, plus a
  dealbreaker flag. No names, emails, photos, notes or contact details.
- Withdrawing contribution consent removes that user's inspections from community results,
  including earlier ones.
- Empty does not mean clean; it only means no opted-in inspection exists.

## Accounts, onboarding and consent

- **Sign-in**: Firebase (Google or email/password) on the client, verified by
  `firebase-admin` on the server. In local mode, `CHECKMOTO_ALLOW_INSECURE_AUTH=true`
  bypasses the token and the UI skips the sign-in screen.
- **Onboarding** runs once per account: persona, then two separate choices —
  *processing* consent (analyse audio/photos) and *contribution* consent (share a redacted
  grade history for the same VIN) — then city.
- **Consent records** are append-only (`consent_events`) with a version and timestamp.
  The latest event per scope is the current state. Withdrawing contribution consent is
  one tap in Settings and also removes past inspections from community results.
- **Media gate**: if processing consent is off, all media capture is disabled, including
  the VIN plate photo, and the checklist still produces a grade.
- **Media retention**: audio, dashboard photos, the VIN plate photo and per-item evidence are
  used for that one inspection and deleted as soon as the verdict is saved. The sealed
  report keeps `media_retained: false` and the SHA-256 of each file, so verification still
  works and reports "media deleted by design" rather than a failure. Offline captures stay
  on the phone until they sync, then the server deletes them after grading.
- **Media privacy**: there is no public `/uploads` mount. While media exists, it is served
  only by the owner-only `media/{kind}` and `evidence/{index}` endpoints. Deleting an
  inspection removes any remaining files.
- **Evidence receipts**: each inspection stores a canonical SHA-256 of its report and a
  SHA-256 for every uploaded file (`app-integrity-v1`). Uploads are written atomically and
  re-hashed before they are published. `GET /api/inspections/{id}/verify` recomputes both
  and returns per-file results for the owner; the verdict screen shows the seal and a
  **Verify integrity** action. This detects later edits to the stored report or media. It
  is tamper-evident, not a signature: a full database plus file compromise could rewrite
  both sides, so external anchoring remains future work.

Server endpoints: `GET /api/me`, `PUT /api/me/onboarding`, `POST /api/me/consents`,
`PUT /api/me/profile`.

Client env for Firebase: see `web/.env.example`.

## Verdicts

Every grade is saved automatically. The **Verdicts** tab lists them newest first with a
search box, the grade, the offer, and per-row share and delete actions. Opening a row
shows the same screen the buyer saw: grade, repairs, offer, findings, and script.

Offline verdicts are stored in IndexedDB with a "Not synced" badge and pushed to the
server on the next visit when connectivity returns. If audio, dashboard or VIN photos were
captured while offline, they are queued in IndexedDB too; the badge reads
"Not synced · media queued" and the sync uploads them so the server re-grades and seals
the evidence. Media is cleared from the queue after a successful sync. Deleting a verdict
also deletes its stored audio, dashboard photo, per-item evidence and VIN plate photo.

## Privacy and consent

- Audio and photos are optional and off by default.
- The evidence step asks separately for audio and camera, before the browser permission
  prompt, and links to `/privacy`. Five capture bundles are offered; one capture can
  verify several answers.
- Consent is versioned (`CONSENT_VERSION`), stored locally, sent with the inspection,
  and saved inside `inspections.answers.consent` with a timestamp.
- Contribution consent is separate, off by default, and controls community VIN history.
- The notice covers purpose, storage, retention (media deleted at verdict), Gemini processing, and
  rights under the Nigeria Data Protection Act 2023.
- The notice is a product draft. Counsel review and registered company details are
  required before launch.

## Reference fingerprints

Correct and faulty examples are stored as 64-dim vectors, not media. See
`docs/reference-matching.md` for the design.

Two audio backends are supported:

| Backend | Dims | Needs a model | Use |
|---|---|---|---|
| `checkmoto-v0` | 64 | No | Default; handcrafted, fast, deterministic |
| `yamnet` | 1024 | 16 MB ONNX | Better transfer features on real recordings |

```powershell
# One-time YAMNet fetch (16 MB, Apache-2.0)
.\.venv\Scripts\python -m app.yamnet --fetch

# Use it for ingest and matching
$env:CHECKMOTO_EMBED_MODEL="yamnet"
```

Images have the same choice:

| Backend | Dims | Needs a model | Use |
|---|---|---|---|
| `checkmoto-v0` | 64 | No | Default; hue/grid/edge descriptor |
| `clip` | 512 | 89 MB ONNX | CLIP ViT-B/32 retrieval embeddings |

```powershell
.\.venv\Scripts\python -m app.clip --fetch
$env:CHECKMOTO_IMAGE_EMBED_MODEL="clip"
```

Changing either backend orphans existing references: matching filters by model, so
re-ingest with the new backend. On CPU, a 3-second clip embeds in about 18 ms; an image
in about 50 ms.

CLIP is a retrieval embedding, not a fault classifier. It answers "does this look like
the good/bad examples", not "is this lamp faulty". Keep it advisory.

```powershell
# Store fingerprints for a labelled folder
.\.venv\Scripts\python -m app.references ingest .\clips\knock --kind audio --label bad --item engine_knock --source field_2026_12

# Match one file against stored references
.\.venv\Scripts\python -m app.references match .\clip.m4a --kind audio --item engine_knock

# Count references
.\.venv\Scripts\python -m app.references stats
```

`match_references()` returns `Evidence` with a severity band and confidence. It is
advisory: the grading engine consumes bands, never raw similarity.

### Field data and calibration

Labelled field recordings drive the matcher. See `docs/field-data-collection.md` for the
consent script, recording protocol, and folder layout.

```powershell
python -m app.fielddata template --out field/batch/manifest.csv
python -m app.fielddata import field/batch/manifest.csv --dry-run
python -m app.fielddata import field/batch/manifest.csv
python -m app.fielddata coverage --min 5 --all
python -m app.fielddata calibrate field/batch/cases.csv --max-fpr 0.05
```

`calibrate` sweeps similarity margins and recommends a threshold that maximises F1 while
holding the false-positive rate under the ceiling. A false F is the expensive error, so
precision wins ties.

## Not built yet

- Paystack payments and a paid US/Canada history report add-on.
- Firebase Storage upload path (media currently goes to `./uploads` on the server).
- Live Gemini vision calibration for the engine-bay, interior and wheel bundles; only the
  engine audio path is tuned. Mock mode returns low-confidence passes.
- Video capture and the suspension photo burst.
- Field calibration with real labelled audio/photo batches.

The PWA, Firebase Auth wiring, VIN gate, evidence bundles, community VIN history and the
Verdicts tab are built. See `BUILD_READINESS.md` for the per-workstream status.
