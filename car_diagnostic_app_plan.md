# CheckMoto — Pre-Purchase Used Car Diagnostic & AI Price Correlation App — Master Project Blueprint

## 1. Executive Summary
A hardware-free, offline-first **Progressive Web App (PWA)** and **Python FastAPI** platform built for used-car buyers (2000–2026 model years) who do not own an OBD2 diagnostic scanner. The platform pairs **onboarding-adaptive inspection checklists**, **15-second engine bay audio analysis**, **dashboard cluster photo checks**, and **Nigerian market price correlation** to output an actionable **A+ to F** grade, estimated Lagos repair deductions, and a fair negotiation offer price.

---

## 2. Target Use Case & Market Validation
* **Core Pain Point:** Used-car buyers in Nigeria face severe information asymmetry—hidden engine/transmission defects, flood damage, rolled-back odometers, and inflated asking prices.
* **Value Proposition:** Spending **₦5,000–₦10,000** on a guided audit protects an **₦8,000,000–₦15,000,000+** vehicle purchase and provides itemized repair deductions to negotiate **₦300,000–₦800,000+** off the seller's asking price.
* **MVP Scope:** Start with the **Top 25 most-purchased used cars in Nigeria (2005–2022)** (e.g., Toyota Corolla, Toyota Camry, Honda Accord, Honda Civic, Lexus RX350, Mercedes-Benz C-Class/E-Class/GLE) before scaling across the full 2000–2026 catalog.

---

## 3. System Architecture & Tech Stack

### Frontend (React / Next.js PWA + TypeScript)
* **Framework:** Next.js (TypeScript) + Tailwind CSS.
* **Offline-First Engine:** `Serwist / Workbox` service worker + `Dexie.js` (IndexedDB) caches model checklists, reference media, and the local TypeScript grading engine so inspections work seamlessly inside zero-signal car lots (e.g., Berger, Ikeja, Lekki).
* **Device Hardware Integration:**
  * **Microphone (Web Audio API):** Records a 15-second cold-start engine bay audio sample.
  * **Camera:** Captures dashboard cluster bulb-check photos and tailpipe/VIN photos.
* **Mobile Distribution:** Instant install via browser PWA (`Add to Home Screen`), with an optional `Capacitor` wrapper for Google Play Store and Apple App Store deployment.

### Backend (Python 3.12 + FastAPI)
* **API Framework:** Python 3.12 + FastAPI (`async/await`).
* **Database Layer:** `SQLAlchemy (Async)` + `asyncpg` connected to **Neon Serverless PostgreSQL**.
* **Auth Verification:** `firebase-admin` SDK verifying Firebase ID JWT tokens sent from the React client.

### Auth, Storage & Database (`Firebase x Neon DB`)
* **Firebase Authentication:** Unlimited free Google Sign-In and Email/Password authentication with persistent offline session tokens.
* **Firebase Storage:** Stores user-uploaded engine bay audio clips (`.m4a`/`.wav`) and dashboard warning-light images.
* **Neon Serverless PostgreSQL:** Stores structured 2000–2026 vehicle specs, `JSONB` model-specific failure trees, Nigerian market price medians, and completed user audit reports (utilizing Neon database branching for safe updates).

### Hybrid AI & Local Fallback Stack (Free Tier)
1. **Layer 1 — Local Deterministic Engine (Offline Fallback):** Runs locally in TypeScript on the user's device, mirrors the Python engine exactly (shared fixtures), and produces an immediate `A+` to `F` grade and repair deduction with zero internet connection.
2. **Layer 2 — Google Gemini 2.5 Flash (Free Tier):** Primary multimodal cloud analyzer. Talks to the REST `v1beta` API over `httpx` with key rotation and model fallback (`app/gemini_client.py`, ported from PrivBox). Processes the completed checklist JSON + 15-second engine audio + dashboard photo to detect hidden mechanical knocks/rattles or taped-over warning lights, returns structured penalties and critical-fault flags, and generates a plain-English negotiation script.
3. **Layer 3 — Groq API (Llama 3.3 70B & Whisper-Large-v3 Free Tier):** Fast cloud fallback for text reasoning and audio transcription if Gemini hits rate limits.

### Payments & Hosting
* **Payments:** Paystack (Naira card/transfer checkout for single audit passes or multi-car bundles).
* **Hosting:** Vercel (Next.js PWA) + Render / Railway / Fly.io (Python FastAPI).

---

## 4. Data Sources & Ingestion Pipeline

| Data Pillar | Source | Cost | Usage in App |
| :--- | :--- | :--- | :--- |
| **Master Catalog & VIN Decoder** | NHTSA vPIC API (`vpic.nhtsa.dot.gov/api`) | Free (No Key) | Populates 2000–2026 makes, models, cylinder counts, engine sizes, and verifies 17-digit VINs. |
| **Optimal Factory Specs** | FuelEconomy.gov Open Data & CarQuery | Free | Stores baseline horsepower, transmission type (CVT vs. AT), and expected km/L fuel consumption. |
| **Known Failure Points** | NHTSA Recalls & Consumer Complaints API | Free | Identifies top component failures per model year (e.g., timing chain rattle, oil consumption, ball joints). |
| **Nigerian Market Prices & Repair Costs** | Weekly Scheduled Scraper (Jiji, Carloaded, Cars45) + Lagos Repair Lookup Table | Internal Cron Job | Maintains `Tokunbo` vs. `Nigerian-Used` median prices in Naira and localized Lagos repair costs by brand tier. Until the scraper runs, initial medians are manually seeded and flagged `price_source: estimate`. |

---

## 5. User Onboarding & Adaptive Checklists
During registration, users select their automotive experience level, saved to `users.persona`:
* **First-Time Buyer / Beginner:** Plain-English `Yes / No / Unsure` prompts paired with visual comparison photos and "Healthy vs. Faulty" engine audio clips.
* **Everyday Driver:** Practical prompts focused on drivability, AC performance, suspension comfort, and dashboard alerts.
* **Car Enthusiast / Mechanic:** Technical terminology with granular ratings (`Optimal / Minor Wear / Faulty`) and component-level inspection metrics.

The unsure penalty is fixed (0.25) for every persona.

---

## 6. Neon PostgreSQL Database Schema

### `users`
* `firebase_uid` (`VARCHAR`, PK)
* `email` (`VARCHAR`, unique)
* `persona` (`ENUM`: `beginner`, `everyday_driver`, `enthusiast`)
* `audit_credits` (`INT`, default `0`)
* `created_at` (`TIMESTAMP`)

### `vehicles`
* `id` (`UUID`, PK)
* `make` (`VARCHAR`), `model` (`VARCHAR`)
* `year_start` (`INT`), `year_end` (`INT`)
* `engine_code` (`VARCHAR`), `brand_tier` (`ENUM`: `japanese`, `korean`, `german_luxury`, `american`)
* `optimal_specs` (`JSONB` — oil grade, transmission type, baseline km/L)
* `known_weak_points` (`JSONB` — model-specific red flags)
* `ngn_price_local_median` (`BIGINT`)
* `ngn_price_tokunbo_median` (`BIGINT`)
* `price_source` (`ENUM`: `estimate`, `scraped`)
* `updated_at` (`TIMESTAMP`)

### `checklist_templates`
* `id` (`UUID`, PK)
* `vehicle_id` (`UUID`, FK nullable — `NULL` applies universally to all cars)
* `category` (`ENUM`: `engine_sound`, `transmission`, `suspension`, `electronics`, `body_flood`)
* `beginner_prompt` (`TEXT`), `everyday_prompt` (`TEXT`), `enthusiast_prompt` (`TEXT`)
* `reference_media_url` (`TEXT`)
* `weight` (`FLOAT`)
* `is_dealbreaker` (`BOOLEAN`)
* `base_repair_cost_ngn` (`INT`)

### `inspections`
* `id` (`UUID`, PK)
* `firebase_uid` (`VARCHAR`, FK)
* `vehicle_id` (`UUID`, FK)
* `vin` (`VARCHAR`)
* `condition_type` (`ENUM`: `tokunbo`, `nigerian_used`)
* `asking_price_ngn` (`BIGINT`)
* `answers` (`JSONB`)
* `audio_url` (`TEXT`), `dashboard_photo_url` (`TEXT`)
* `mechanical_score` (`FLOAT`), `price_modifier` (`FLOAT`), `composite_score` (`FLOAT`)
* `final_grade` (`VARCHAR` — `A+` through `F`)
* `total_repair_cost_ngn` (`BIGINT`), `fair_offer_price_ngn` (`BIGINT`)
* `ai_summary` (`TEXT`), `negotiation_script` (`TEXT`)
* `created_at` (`TIMESTAMP`)

---

## 7. AI Correlation & Grading Algorithm (`A+` to `F`)

Source of truth: `car_diagnostic_app_spec.json`. The Python engine (`backend/grading_engine.py`) and the TypeScript offline engine must both pass `shared/grading_fixtures.json`.

### Step 1: Hard Dealbreaker Gate (Instant Grade `F`)
If any checklist item with `is_dealbreaker = True` has status `fail`, or Gemini 2.5 Flash returns a non-empty critical fault (milky oil/blown head gasket, blue exhaust smoke, slipping/non-engaging transmission, flood rust, or VIN mismatch), the grade is `F` with headline **"Critical Dealbreaker Detected"**, regardless of asking price. The composite score is capped at **35**.

### Step 2: Mechanical Health Score ($M$) & Repair Sum ($R_{\text{total}}$)
Starting from `100.0`, deduct weighted penalties for each item plus any AI audio/dashboard penalties:

$$M = \max\left(0,\; 100 - \left(\sum_i w_i \cdot m_i + P_{\text{audio}} + P_{\text{dashboard}}\right)\right)$$

$$R_{\text{total}} = \sum_i R_i \cdot m_i$$

* Multipliers $m_i$: `fail = 1.0`, `minor_wear = 0.5`, `unsure = 0.25`, `pass = 0.0`. The unsure multiplier is fixed for every persona.
* $R_i$ is the localized Lagos repair cost for the item's brand tier.

### Step 3: Price-to-Condition Correlation Modifier ($P$)
Calculate the **True Adjusted Value ($V_{\text{adj}}$)** and the percentage variance ($\Delta\%$) against the seller's **Asking Price ($A$)**:

$$V_{\text{adj}} = \max(500{,}000,\; V_{\text{market}} - R_{\text{total}})$$

$$\text{Fair Offer Price} = \text{round}\left(\frac{V_{\text{adj}} \times 0.97}{50{,}000}\right) \times 50{,}000$$

$$\Delta\% = \frac{A - V_{\text{adj}}}{V_{\text{adj}}} \times 100$$

The bracket is applied to the **unrounded** $\Delta\%$. Rounding to one decimal is for display only.

* **$\Delta\% \le -8\%$ (Great Deal):** $P = +6.0$
* **$-8\% < \Delta\% \le +3\%$ (Fair Market Price):** $P = +2.0$
* **$+3\% < \Delta\% \le +10\%$ (Slightly Overpriced):** $P = -4.0$
* **$+10\% < \Delta\% \le +20\%$ (Overpriced):** $P = -9.0$
* **$\Delta\% > +20\%$ (Severely Overpriced):** $P = -15.0$

The modifier range is therefore $P \in [-15, +6]$.

### Step 4: Composite Score ($S$) & Plus/Minus Grade Scale
$$S = \text{clamp}(M + P,\; 0,\; 100)$$

$S$ is rounded to one decimal (half up) before grading, so the displayed score always matches the grade. If Step 1 triggered, $S = \min(S, 35)$ and the grade is `F`.

| Composite Score ($S$) | Grade | Verdict & User Guidance |
| :--- | :--- | :--- |
| **95 – 100** | **A+** | **Superb Condition & Great Deal** — Mint mechanics priced at/below adjusted value. |
| **90 – 94** | **A** | **Great Condition** — Clean car at a fair price. Buy with confidence. |
| **86 – 89** | **A-** | **Great Condition (Slightly Overpriced)** — Solid car; negotiate minor discount. |
| **82 – 85** | **B+** | **Very Good Condition & Fair Value** — Minor wear only, well-priced for the market. |
| **76 – 81** | **B** | **Good Condition** — Solid daily runner; budget for minor routine fixes. |
| **70 – 75** | **B-** | **Good Core (Negotiate Price Down)** — Deduct repair costs from asking price. |
| **65 – 69** | **C+** | **Manageable** — Drivable, requires immediate suspension/sensor maintenance. |
| **58 – 64** | **C** | **Fair / Manageable Only at Discount** — Buy only if seller covers full repair bill. |
| **50 – 57** | **D** | **Risky** — Heavy deferred maintenance; physical lift inspection required. |
| **< 50 or Dealbreaker** | **F** | **Bad / Walk Away** — Major mechanical, flood, or severe overpricing red flag. |

---

## 8. Execution Roadmap (4-Week MVP Sprint)
1. **Week 1 — Database & Seeding:** Provision Neon Postgres and Firebase Auth/Storage; seed the Top 25 Nigerian cars from NHTSA vPIC/Complaints APIs plus manually estimated Lagos price/repair lookup tables (`price_source: estimate`).
2. **Week 2 — Python FastAPI & Grading Core:** Build `backend/grading_engine.py`, shared fixtures in `shared/grading_fixtures.json`, Firebase JWT middleware, and Google Gemini 2.5 Flash multimodal endpoint (`/api/grade`).
3. **Week 3 — React Offline PWA:** Build onboarding persona selector, offline `Dexie.js` checklist runner, 15s audio/camera capture, and the TypeScript fallback scorer validated against the same fixtures.
4. **Week 4 — Paystack & Field Testing:** Integrate Paystack audit passes and field-test the app live on real used cars in Ikeja and Berger before public launch.
