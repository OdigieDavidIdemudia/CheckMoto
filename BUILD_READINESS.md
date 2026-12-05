# CheckMoto — Build Readiness

Status as of 2026-12-03.

## Decisions (done)

| Decision | Outcome |
|---|---|
| Product name | CheckMoto |
| Visual direction | Ink `#070B12`, Cobalt `#2F6BFF`, Warm White `#F6F4EF`; simplified shield + check |
| Formula source of truth | `car_diagnostic_app_spec.json` |
| Offline scorer | Must match Python engine exactly (shared fixtures) |
| Initial price data | Manual estimates, flagged `price_source: estimate` |
| Unsure repair cost | 25% of repair cost counts toward total |
| Price bracket | Unrounded variance; rounding for display only |
| Unsure penalty | Fixed 0.25 for every persona |
| Dealbreaker composite | Capped at 35, grade F, "Critical Dealbreaker Detected" |
| Verdict wording | Spec wording |
| Owner access | Verified owner email/UID bypasses the paywall; no shared password |
| Gemini penalty rule | Severity bands per modality: none 0, minor 5, moderate 10, severe 20 |

## Accounts

| Service | Status |
|---|---|
| Neon PostgreSQL | Confirmed by user |
| Firebase (Auth, Storage) | Confirmed by user |
| Paystack | Confirmed by user |
| Google AI Studio (Gemini key) | Confirm before Week 2 |

## Reuse from ScopeDiff

ScopeDiff (`C:\Users\DELL\Documents\Hackathon\ScopeDiff`) already solves several of the same problems. Reuse these patterns; do not copy its data layer.

| Pattern | ScopeDiff source | Use in CheckMoto |
|---|---|---|
| Firebase ID token verification in FastAPI | `worker/app/users.py` (`current_user`, `_firebase_app`) | Copy for the JWT middleware. Remove its hardcoded default project ID `scopediff`; require `GOOGLE_CLOUD_PROJECT`. |
| Settings from env with a cached getter | `worker/app/config.py` | Copy the pattern. Keep `allow_insecure_auth` off by default. |
| Repository interface with two backends | `worker/app/users.py` (`UserRepository`) | Keep the interface. Implement a Neon/SQLAlchemy backend instead of Firestore. |
| Internal token guard for seed/cron endpoints | `worker/app/main.py` (`internal_guard`) | Use for the seed script and any cron endpoints. |
| Firebase client init with optional App Check | `web/src/lib/firebase.ts` | Reuse for the PWA auth layer. |
| Client API wrapper with timeout and bearer token | `web/src/lib/api.ts` | Reuse as the base for `/api/grade` calls. |
| Storage rules: browser read, server-only write | `storage.rules` | Adapt for audio and dashboard photo paths. |
| Test layout with `pytest` and fixtures | `worker/tests/` | Already mirrored by `backend/test_grading_engine.py`. |

Not reusable as-is:
- Firestore data model and rules (CheckMoto stores data in Neon).
- Firebase AI Logic on-device flow in `web/src/lib/ai.ts`. CheckMoto calls Gemini from
  FastAPI instead, using the REST client with key rotation and model fallback that was
  ported from PrivBox (`app/gemini_client.py`).

## Ready to build now

| Item | Location | Status |
|---|---|---|
| Grading formulas | `car_diagnostic_app_spec.json` | Done |
| Plan with corrected formulas | `car_diagnostic_app_plan.md` | Done |
| Python grading engine | `backend/grading_engine.py` | Done |
| Shared fixtures (12 cases) | `shared/grading_fixtures.json` | Done |
| Fixture test runner | `backend/test_grading_engine.py` | Passing |
| Design tokens (logo palette) | `design/README.md` | Done |
| Unrelated design files removed | `design/` | Done (LinkPass, on-prem, admin console) |
| Top 25 vehicle list | `data/top25_vehicles_draft.json` | **Confirmed** |

## Blockers before each week of the roadmap

| Week | Work | Blocker | Owner action |
|---|---|---|---|
| 1 | Neon DB, Firebase Auth/Storage, seed script | None | Ready to start |
| 1 | Lagos price medians and repair costs | Estimates not written | Provide the first estimate table, or let me draft it for your review |
| 2 | `/api/grade` Gemini endpoint | Gemini API key | Confirm Google AI Studio key is available |
| 2 | Firebase JWT middleware | None | Reuse ScopeDiff pattern |
| 3 | TypeScript offline scorer | Needs Week 2 engine final | Can start after Week 2 |
| 3 | Onboarding, checklist, capture screens | None | Design tokens done |
| 4 | Paystack audit passes | Price per pass confirmed (₦5,000–₦10,000) | Confirm price |
| 4 | Field test | Real used car access in Ikeja and Berger | Arrange test cars and testers |

## Start criteria

- **Week 1 (database and seeding):** start when the Top 25 list is confirmed.
- **Week 2 (backend and grading API):** start after Week 1 seed, with the Gemini key ready. The penalty rule is decided.
- **Week 3 (offline PWA):** start when Week 2 engine is final and the TypeScript scorer passes all fixtures.
- **Week 4 (payments and field testing):** start when Paystack is set up and the field test plan is agreed.

## Build progress

| Item | Location | Status |
|---|---|---|
| DB models (users, vehicles, checklist_templates, inspections) | `backend/models.py` | Done, SQLite-tested |
| Seed data (25 vehicles, 18 checklist items) | `backend/seed_data.py` | Done, estimates |
| Seed script (export + DB upsert) | `backend/seed.py` | Done, idempotent |
| Price estimate review file | `data/price_estimates.json` | **Review needed** |
| TypeScript offline engine | `lib/grading.ts` | Done |
| TS fixture test | `lib/grading.test.ts` | 12/12 passing, matches Python |

### Week 2 backend (local mode) — done

| Item | Location | Status |
|---|---|---|
| FastAPI app and routes | `app/main.py` | Done |
| Firebase token auth (insecure bypass in local mode) | `app/auth.py` | Done |
| Gemini assessment with severity bands | `app/ai.py` | Mock working; live call untested |
| Checklist resolution by persona and tier | `app/service.py` | Done |
| Year/condition pricing | `app/service.py` | Done |
| Negotiation summary and script | `app/negotiation.py` | Done |
| API smoke test | `tests/test_api.py` | Passing |
| Local run: `uvicorn app.main:app --port 8000` | `README.md` | Working |

Week 1 can finish once the estimates in `data/price_estimates.json` are reviewed and
`DATABASE_URL` points at Neon. The Gemini live path needs a key before Week 2 is complete.

### Audio and photo pipeline (research + v0) — done

| Item | Location | Status |
|---|---|---|
| Repo review (PrivBox, faceswap-extension) | `docs/audio-photo-pipeline.md` | Done |
| Offline audio decode and knock scoring | `app/audio_analysis.py` | Done, tested |
| Photo normalisation | `app/photo_prep.py` | Done |
| Grade integration (higher of local/Gemini band) | `app/service.py` | Done |
| Synthetic clean vs knock test | `tests/test_audio.py` | Passing |
| Model roadmap (YAMNet, CLAP, PANNs, YOLO, OCR) | `docs/audio-photo-pipeline.md` | Documented |

### Reference fingerprints (Phase A) — done

| Item | Location | Status |
|---|---|---|
| `reference_assets` table, 64-dim JSON vectors | `app/models.py` | Done |
| Audio/image extractors + block-weighted matcher | `app/references.py` | Done |
| Ingestion and match CLI | `python -m app.references` | Done |
| Stable checklist `item_key` values | `app/seed_data.py` | Done |
| Synthetic reference test | `tests/test_references.py` | Passing |
| Design and limits | `docs/reference-matching.md` | Documented |

Phase B is available for both media types:

- Audio: `app/yamnet.py` (16 MB ONNX, Apache-2.0), 1024-d in ~18 ms.
  Enable with `CHECKMOTO_EMBED_MODEL=yamnet`.
- Images: `app/clip.py` (89 MB ONNX, MIT), 512-d in ~50 ms.
  Enable with `CHECKMOTO_IMAGE_EMBED_MODEL=clip`.

Still pending: a warning-lamp detector that reads which icons are lit. CLIP is measured
to be scene-level (0.933 for a lamp-colour-only change), so lamps need a detector rather
than an embedding. pgvector is deferred because brute-force matching is fast at this
scale.

### PWA, brand and consent — done

| Item | Location | Status |
|---|---|---|
| Next.js PWA (static export) | `web/` | Done, builds |
| Brand mark and wordmark from the logo folder | `web/public/logo-mark.svg`, `.wordmark` | Done |
| Focus-mode checklist (one question per screen) | `web/components/CheckMotoApp.tsx` | Done |
| Separate audio/photo consent with version + timestamp | `web/lib/consent.ts`, capture screen | Done |
| Privacy notice (NDPA-aligned draft) | `web/app/privacy/page.tsx` | Draft, needs legal review |
| Consent stored with the inspection | `app/main.py`, `inspections.answers.consent` | Done |
| Device test on Android emulator | adb reverse + Chrome | Passed |
| Dashboard photo through the API (prep + vision stub) | `app/photo_prep.py`, `tests/test_api.py` | Passed |
| Offline verdict on device (API stopped, cache + local engine) | `web/lib/local.ts`, Dexie cache | Passed |
| Dark mode review on device | tokens + hero/mark hairlines | Passed |

### Deployment — prepared, not deployed

| Item | Location | Status |
|---|---|---|
| API container | `Dockerfile`, `.dockerignore` | Written; not built (no Docker locally) |
| Render blueprint | `render.yaml` | Written; needs account |
| Firebase Hosting config (primary) | `firebase.json`, `.firebaserc.example` | Written; needs project id |
| Vercel config (alternative) | `web/vercel.json` | Written; needs account |
| Private media endpoint + local-only static mount | `app/main.py` | Done, tested |
| Service account from env JSON | `app/auth.py` | Done |
| Deployment and security checklist | `docs/deployment.md` | Done |

### VIN decode — done

| Item | Location | Status |
|---|---|---|
| VIN validation (length, charset, check digit, year code) | `app/vin.py` | Done, tested |
| NHTSA vPIC decode with permanent cache | `vin_decodes`, `GET /api/vin/{vin}` | Done; live vPIC verified |
| Compulsory VIN gate, decode-first flow | `web/components/CheckMotoApp.tsx` | Device/browser-tested |
| Unavailable path: reason + plate photo | grade validation | Done, tested (422 cases) |
| Ad-hoc vehicles for out-of-catalogue VINs | `resolve_vehicle`, `skip_price` | Done, tested |
| Free recalls/complaints with 30-day cache | `app/history.py`, `GET /api/history/{id}` | Done, tested |
| Mismatch flag on the verdict | `compare()` + `VerdictScreen` | Done |

### Per-item evidence and compensating controls — done (audio + photo analysis)

| Item | Location | Status |
|---|---|---|
| Five capture bundles and item mapping | `app/evidence.py` | Done |
| Per-bundle suggestion endpoint | `POST /api/evidence/analyze` | Done, tested |
| Answer provenance (`source`, `confidence`) | `ItemAnswer`, stored in `answers` | Done |
| A+ cap when dealbreakers are self-reported | both engines + fixture | Done |
| Conflict: media contradicts self-pass | verification + audio penalty | Done |
| Five-bundle UI with upload fallback and apply | `CheckMotoApp` evidence step | Browser-tested |
| Per-bundle "check for me" (audio/photo) | evidence step | Done |
| Inline per-item capture inside the checklist | `CheckMotoApp` + `/api/grade/upload` | Done: photo/audio per item, suggestion, stored receipt |
| Per-item evidence endpoint | `GET /api/inspections/{id}/evidence/{index}` | Done, owner-only |
| Photo-bundle vision beyond cluster | Gemini prompt exists, uncalibrated | Pending field data |
| Video / suspension capture | — | Deferred (burst first) |

### Ofure calibration lab — audio model done, not integrated

| Item | Location | Status |
|---|---|---|
| Separate calibration area | `..\CheckMotoLab` | Done |
| KweriMoto download (1,067 clips) | `CheckMotoLab/data/kwerimoto` | Done, internal use only |
| v0 audio benchmark | `reports/audio_report.md` | AUC 0.647; too weak for launch |
| Trained audio classifier (YAMNet + LightGBM) | `CheckMotoLab/models/ofure_audio_v1.joblib` | Done; test AUC 0.936, recall 0.817 at FPR 0.038; **not field-validated** |
| Reproducibility and FireSeal | `CheckMotoLab/reproduce.ps1`, `verify_lab.py` | Done: identical hashes, 1,086 files, 17 tamper tests |
| Audio can clear `engine_knock` | `app/service.py` | **Off** (`AUDIO_VERIFICATION_ENABLED = False`) until field validation |
| Audio low score maps to `pass` | `app/evidence.py _band()` | **Fixed**: low score is `unsure`, never `pass` |
| Two-photo dashboard in grade upload | `app/main.py`, `app/ai.py`, `CheckMotoApp` | Done: key-on + running; `dashboard_running` media kind |
| Labelled real-car captures | `inputtest/README.md` | Awaiting field collection |

### Desktop shell — done

| Item | Location | Status |
|---|---|---|
| Left sidebar at 1024px and wider | `CheckMotoApp`, `globals.css` | Done |
| Bottom tabs stay on phones | same | Done |
| Wider content column on desktop | `.app-main` | Done |
| Desktop VIN, home, evidence and verdict screens | Playwright 1440x900 | Checked |

### Homepage — done

| Item | Location | Status |
|---|---|---|
| Hero promise and trust chips above the VIN | `CheckMotoApp` | Done |
| Free VIN, condition and price value cards | same | Done |
| Illustrative sample verdict with repairs/offer/gap | same | Done |
| Three-step how-it-works | same | Done |
| "What a history report can't tell you" positioning | same | Done |
| FAQ, honest history limitation, final CTA | same | Done |
| Public homepage before sign-in | `PublicLanding` | Default at `/`; `?app=1` opens the VIN gate |
| Dark split hero with sample verdict visual | `MarketingHero` | Done |
| Product facts strip (18 checks, 5 bundles, A+–F, ₦) | `hero-facts` | Done |
| Sticky nav with Login and primary CTA | `PublicLanding` | Done |
| Footer with Product and Legal columns | `PublicFooter` | Done |
| Legal page inherits nav, footer, theme | `app/privacy/page.tsx` | Done |
| Dark/light theme toggle, persisted | `ThemeToggle`, `layout.tsx` | Done |
| Section order: problem → how → features → FAQ → CTA | `HomeSections` | Done |
| No invented statistics or testimonials | — | Deliberate |
| No stock photos, fake logos, gradients or glass cards | — | Deliberate |
| Public VIN preview (decode, recalls, benchmark, silhouette, NHTSA crash rating, NICB link) with locked grade/offer | `GET /api/preview/{vin}`, `VinPreview` | Done; no download, 30/hour limit, VIN carried into sign-in; input sits under the hero |
| Pricing: ₦2,000 single, ₦7,000 five-pack, ₦12,000 ten-pack (best value) | `PricingSection`, `web/lib/pricing.ts` | Done; redirect checkout and server-side verdict gate live 2 Dec 2026 |

Aligned to `design/marketing-standard.json` v1.1: public → auth → app, CTA in nav/hero/final,
specific CTA copy, native FAQ accordions, smooth anchor scrolling, legal pages with the same
chrome, and real metrics only.

The homepage doubles as the VIN gate: the utility stays above the fold, and the story
sits below it. CarHaki leads with unverifiable stats and paid reports; ours leads with a
free check and the condition/price work they do not do.

### Media privacy — VIN plate fixed

| Item | Location | Status |
|---|---|---|
| Public `/uploads` static mount | `app/main.py` | **Removed** (all environments) |
| Owner-only media endpoint | `GET /api/inspections/{id}/media/{kind}` | Audio, dashboard and `vin` |
| Owner-only per-item evidence endpoint | `GET /api/inspections/{id}/evidence/{index}` | Photo/audio, tested |
| Media deleted as soon as the verdict is saved | `_persist` → `_discard_media`, `media_retained: false` in the seal | Done, tested; consent and privacy copy updated |
| VIN plate and item evidence deleted with inspection | `DELETE /api/inspections/{id}` | Done, tested |
| Unsanitised upload filenames | upload handler | **Fixed**: known extension only, generated name |
| VIN plate covered by processing consent | upload gate | Done |
| Media receipts and report hashes | `app/main.py` (`app-integrity-v1`) | Done: sealed at write, `GET /api/inspections/{id}/verify` |
| Receipt shown in verdict UI | `VerdictScreen` | Done: saved date and "Check it's unchanged"; no hash or ID shown to the buyer |

### Community VIN history — done (opt-in, redacted)

| Item | Location | Status |
|---|---|---|
| Prior inspections by VIN | `GET /api/vin/{vin}/community` | Done, tested |
| Contribution-consent gate (latest state) | `app/community.py` | Done, tested |
| Redacted payload (grade, score, year, date, dealbreaker) | same | Done, tested |
| Withdrawal removes past inspections | consent update + query | Done, tested |
| VIN screen block | `CheckMotoApp` | Browser-tested |
| Paid US/Canada history report | — | Deferred |

### Auth, onboarding and consent — done (local mode)

| Item | Location | Status |
|---|---|---|
| Firebase sign-in (Google + email) | `web/lib/firebase.ts`, `web/components/SignIn.tsx` | Built; live Firebase not tested |
| Onboarding: persona, two consents, city | `web/components/Onboarding.tsx` | Device-tested |
| Append-only consent history | `consent_events`, `POST /api/me/consents` | Done, tested |
| Profile and onboarding state | `user_settings`, `GET /api/me` | Done, tested |
| Settings: persona, city, consent toggles, sign out | `web/components/SettingsPage.tsx` | Device-tested |
| Media disabled when processing consent is off | capture step gate | Done |

Live Firebase requires the `NEXT_PUBLIC_FIREBASE_*` values and a service account for the
server; until then the app runs in local mode with the dev auth bypass.

### Verdicts module — done

| Item | Location | Status |
|---|---|---|
| Bottom tabs: Inspect · Verdicts · Settings | `web/components/CheckMotoApp.tsx` | Done |
| Verdicts list, newest first, search by car | `web/components/VerdictsPage.tsx` | Done, device-tested |
| Open a saved verdict with its full report | `web/components/VerdictScreen.tsx` | Done |
| Share the negotiation script from the list | same | Done |
| Delete a verdict and its media | `DELETE /api/inspections/{id}` | Done, tested |
| Unsynced offline verdicts shown with a badge and synced later | Dexie + sync loop | Done |
| Offline media queued with the verdict and uploaded on sync | Dexie `media` + sync loop | Done, tested with a PNG dashboard |
| Server re-grades on sync and seals media receipts | `/api/grade/upload` | Done |
| Full report stored with the inspection | `inspections.answers.report` | Done |

### Field data toolkit — done

| Item | Location | Status |
|---|---|---|
| Manifest import with consent enforcement and SHA dedupe | `app/fielddata.py` | Done, tested |
| Coverage report (per item, per class, gaps) | `app.fielddata coverage` | Done |
| Calibration sweep (F1 at a false-positive ceiling) | `app.fielddata calibrate` | Done, tested |
| Collection protocol and consent script | `docs/field-data-collection.md` | Done |
| Labelled field batches | — | **Awaiting collection** |

### Gemini client (rotation + fallback) — done

| Item | Location | Status |
|---|---|---|
| REST client with key rotation and model fallback | `app/gemini_client.py` | Done, unit-tested |
| Default model `gemini-3.8-flash` with 3.7/3.5 fallbacks | `app/config.py` | Live-checked |
| OpenCode Go fallback, `deepseek-v4.1-flash` only | `app/opencode_go.py` | Live-checked (image + text) |
| Circuit breaker after a Gemini failure | `app/gemini_client.py` | Unit-tested |
| Audio skipped by the fallback, disclosed in notes | `app/ai.py` | Done |
| Cluster visibility gate for verification | `app/ai.py`, `app/service.py` | Done, live-checked |
| Audio transcoded to 16 kHz WAV for Gemini | `app/audio_analysis.to_wav_bytes` | Done |
| Key check CLIs (no generation tokens) | `python -m app.gemini_client --check`, `python -m app.opencode_go --check` | Done |
| Live Gemini generation | — | **Blocked by 503/timeouts during this pass; fallback carried the test** |

### Plain-language and phone pass — done (2026-12-01)

| Item | Location | Status |
|---|---|---|
| Hash and receipt wording removed from the verdict card | `VerdictScreen` | Done, browser + Android checked |
| No internal keys on buyer screens | `app/service.py` `ITEM_LABELS`, `web/lib/labels.ts` | Done, parity test `tests/test_labels.py` |
| Plain status words ("Clear", "Minor wear", "Not sure") | `web/lib/labels.ts`, `CheckMotoApp` | Done |
| Phone stepper shows only the active label | `globals.css` | Done at 360/390px |
| Action rows wrap; button labels never break | `globals.css`, `CheckMotoApp` | Done |
| No "₦0" where no price exists | `VerdictScreen`, `VerdictsPage` | Done |
| Dealbreaker language replaced with "critical fault" | UI copy, `grading_engine.py` | Done; fixtures updated |
| Design standard v3 (portable, discovery gate) | `design/standard.json`, `design/DISCOVERY.md`, `design/projects/` | Done; `tests/test_design_profiles.py` enforces the gate |
| CheckMoto profile (brand, voice, legal, overrides) | `design/projects/checkmoto.json` | Done; three legal fields remain open |
| Contrast, keyboard, touch-target sweep | Browser | PASS on homepage, app and Verdicts, both themes |
| Homepage craft review (R2, six axes) | `projects/checkmoto.json` | 26/30; imagery is the thinnest axis |
| Android flow committed | `tests/android_flow.py` | Passed end to end |

Details and the remaining cosmetic items are in `docs/ui-pass-2026-12-01.md`.

## Open items

- `design/legal_standard.json`, `design/marketing-standard.json`, and `design/publication-standard.json` are still in `design/`. They were not deleted because they were not clearly unrelated. Confirm whether to remove them.
