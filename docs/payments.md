# Payments: pay once, no subscription

Status: **verdict gate and redirect checkout live in production (2 Dec 2026, API commit
`b0be16b`); PDF and share link pending.** Decision recorded below.

## Implemented (1 Dec 2026)

- `payments` table, `credit_balances`, `report_entitlements` (new tables, no migration).
- Server-side prices: single ₦2,000, five ₦7,000, ten ₦12,000 (was ₦16,000 until 5 Dec 2026). The client sends a package
  id, never an amount.
- `GET /api/payments/packages`
- `POST /api/payments/initialize` (auth): creates a pending payment and calls Paystack
  Initialize, or returns a mock checkout in local mode.
- `GET /api/payments/verify/{reference}` (auth): verifies with Paystack, checks amount and
  NGN currency, credits the wallet once, and entitlements the inspection.
- `POST /api/payments/webhook`: HMAC SHA-512 `x-paystack-signature` check, idempotent
  `charge.success` handling.
- `POST /api/payments/mock/{reference}`: local only; refused in production.
- `GET /api/payments/me`: credit balance.
- `POST /api/inspections/{id}/unlock`: spends one credit and marks the report paid.
- `GET /api/admin/me`: confirms the signed-in account is an admin.
- `GET /api/admin/stats`: users, inspections, paid verdicts, payments, revenue, outstanding
  credits and recent payments. Requires `CHECKMOTO_ADMIN_EMAILS` (verified email) or
  `CHECKMOTO_ADMIN_UIDS`.

A real Paystack **test** payment was completed on 1 Dec 2026: ₦2,000 test card, callback
returned to the app, `verify` marked it paid, granted **1 credit**, and a second verify did
not double-credit.

## Verdict gate (implemented 2 Dec 2026)

- The server redacts every unpaid verdict in `_apply_paywall` (`app/main.py`), used by
  `POST /api/grade`, `POST /api/grade/upload` and `GET /api/inspections/{id}`. Without a
  `ReportEntitlement`: `paid=false`, `fair_offer_price_ngn=0`, `price_variance_pct=0`,
  `price_label="Unlock to see the fair offer"`, `findings=[]`, `negotiation_script=""`,
  `locked_fields=["fair_offer","findings","script","download"]`.
- Also withheld when unpaid, because they reveal the offer: the generated `ai_summary`
  (it quotes the offer; replaced with a grade-and-repairs summary) and `market_median_ngn`
  (offer = f(median, repairs)). `GET /api/inspections` returns `fair_offer_price_ngn=0` and
  `paid=false` per unpaid row.
- Free: grade, headline, scores, repair total, the answered checks, VIN/history warnings,
  integrity check. A car with no price benchmark keeps the "Price unavailable" label.
- A client-sent `paid` flag is ignored; entitlement is read from the database only.
- Checkout is redirect-only. Single: `initialize {package:"single", inspection_id}` from
  the verdict; the return `/?payment=<reference>` is verified after sign-in, the query is
  cleared, and the verdict reopens unlocked. Packs: Settings → Buy 5 / Buy 10; the return
  shows the new balance and the verdict offers "Use 1 credit". A failed verify keeps the
  reference in the URL and shows retry and support.
- Mock checkout (`CHECKMOTO_PAYMENTS_MOCK`) is local only. Its redirect goes to
  `CHECKMOTO_FRONTEND_URL`, so set that to the local web origin when testing mock checkout.
- Test: `python tests/test_paywall.py`.
- Mock return checked in a headless browser on 2 Dec 2026 against a local mock API: the
  unpaid verdict showed `Locked` with no findings or script; `/?payment=<reference>`
  verified, cleared the query and reopened the verdict with the offer and script; a pack
  return showed "Or use 1 credit (5 left)" and unlocked the verdict, leaving 4 credits.
- Live production check on 2 Dec 2026: `/health` reported API commit `b0be16b`; a signed-in
  grade returned `paid=false`, `fair_offer_price_ngn=0`, empty findings and script, and the
  same redaction on direct detail and list access. The test inspection and auth user were
  deleted. `/api/promo` remained `active:false`; the promo is **not** enabled in Render.

Known limits:
- Offline verdicts are graded on the phone and cannot be paywalled. They are labelled
  "Offline verdict computed on this phone" and are not marked paid.
- The offer formula and the price benchmark are public (the free VIN preview and the
  offline grader), so a determined user can estimate the offer. The gate protects the
  computed verdict, the per-item breakdown and the script, not the formula.

Not built yet: PDF generation and the share link.

## Launch promo: first verdict free (implemented 2 Dec 2026)

- `promo_grants` table (new, `create_all`): `firebase_uid` PK, `inspection_id` unique,
  `granted_at`, `source = "launch_free"`.
- Config: `CHECKMOTO_PROMO_START` (ISO timestamp; unset = off) and `CHECKMOTO_PROMO_CAP`
  (default 100).
- On save, `_maybe_grant_free_verdict` runs right after the inspection is persisted. It
  grants once per Firebase UID when `User.created_at >= start`, the inspection is not
  already paid, and fewer than `cap` grants exist. It writes the `PromoGrant` and a
  `ReportEntitlement` with `payment_id = NULL`. On Postgres an advisory transaction lock
  serialises the cap check. No card, no checkout, no claim button.
- `POST /api/grade`, `POST /api/grade/upload` and `GET /api/inspections/{id}` return
  `paid` and `launch_offer`. The verdict screen shows "Launch offer · free verdict".
- `GET /api/promo` (public, cached 60s, no PII) returns `active`, `cap`, `granted`,
  `remaining`. The web client reads only `active` to show or hide the free-first copy and
  never renders a count. If the call fails, the copy is hidden.
- Test: `python tests/test_promo.py`.

## Admin

`/admin` is a Firebase-authenticated, read-only dashboard. It checks `/api/admin/me`
before loading anything, then shows tabs for overview, users, inspections, payments,
community rewards and the admin audit log. A signed-in non-admin sees an access message
with the account's email and UID instead of another sign-in prompt. Only verified emails
in `CHECKMOTO_ADMIN_EMAILS` or UIDs in `CHECKMOTO_ADMIN_UIDS` get data. Opening a user
record is written to `admin_audit`. Media, notes, offers and seller scripts are not
exposed. Use the Paystack dashboard for refunds and the Render console for destructive
actions. Do not link `/admin` from the public site.

## Owner access

`CHECKMOTO_OWNER_EMAILS` (verified email) or `CHECKMOTO_OWNER_UIDS` gives an account
unlimited verdicts: the server returns the full verdict without an entitlement or credit.
It is server-side only and must never be replaced by a shared password. The owner usually
has the same account as the admin, so set both variables to the same verified email. The
owner account also bypasses the per-inspection paywall for old and new verdicts; future
paid add-ons should use the same owner check when they ship.

## WhatsApp support

Set `NEXT_PUBLIC_SUPPORT_WHATSAPP` to the WhatsApp Business number in international digits
(for example `2348012345678`). The footer then shows **WhatsApp support** instead of the
email contact. Until the number exists, the email link remains.

## Goal

Let a buyer pay once for the decision they are about to make, without a subscription,
without stored cards, and without a recurring charge they can forget.

## What is free and what is paid

| Surface | Free | Paid |
|---|---|---|
| VIN preview (decode, recalls, price benchmark) | Yes | — |
| 18-point checklist and grade | Yes | — |
| Full report: per-item repair breakdown, fair offer, negotiation script, sealed receipt, PDF/share | Locked | One payment per inspection |
| Future title/accident history add-on | — | Separate one-time add-on when a data source exists |

The grade stays free. Charging for the grade would make the free VIN preview feel like a
trap, and the grade is what proves the product works.

## Options considered

| Model | How it works | Verdict |
|---|---|---|
| **A. Per-report unlock** | Pay once to unlock one inspection's full report; reopening it is free forever | **Recommended for launch** |
| B. Credit pack | Buy 3 or 5 unlocks once, spend them on any inspections | Add later for dealers and repeat buyers |
| C. Lifetime access | One payment, unlimited reports | Rejected: Gemini and NHTSA cost per inspection; invites account sharing |
| D. Paid history only | Grade free, pay for title/accident data | Not available until a Nigerian data source is contracted |

## Recommended model: A

- Price: test **₦2,000** per report, with an early-bird **₦1,000** for the first cohort.
  Do not display a crossed-out price or a countdown.
- Trigger: the verdict screen shows the full grade and the locked report rows, with
  "Unlock the full report — ₦2,000, one time".
- After payment: repair breakdown, fair offer, negotiation script, sealed receipt and
  download become available for that inspection only.
- Reopening the same inspection never charges again. A different car is a new purchase.
- Refunds are handled manually in the Paystack dashboard; the app shows a paid state, not
  a billing portal.
- No card is stored by CheckMoto. Paystack handles the transaction.

## Paystack integration

### Flow

1. Signed-in buyer taps unlock. The app calls `POST /api/payments/initialize` with the
   inspection id.
2. The server looks up the price (never trusts a client amount), creates a `Payment` row
   with a unique reference in `pending`, and calls Paystack **Initialize Transaction**
   with `email`, `amount` in kobo, `currency: NGN`, `reference`, and metadata
   `{inspection_id, uid}`.
3. The server returns the `access_code`. The client opens the Paystack Popup with it
   (`PaystackPop.resumeTransaction` or the `react-paystack` component from
   `PaystackOSS/sample-react`).
4. Paystack calls the webhook. The API verifies the `x-paystack-signature` header
   (HMAC SHA-512 of the raw body with the secret key), checks the reference and amount,
   marks the payment `paid`, and sets the inspection entitlement.
5. The client also calls `GET /api/payments/verify/{reference}`; the server calls Paystack
   **Verify Transaction** and returns the entitlement. The client never decides that a
   payment succeeded.
6. The verdict screen refetches and the locked rows open.

### Why both verify and webhook

- Verify gives instant feedback when the buyer returns from the popup.
- The webhook covers closed tabs and slow networks.
- Both paths are idempotent on the reference, so a double event does not double-unlock.

### Data model

```text
Payment
  id, uid, inspection_id, reference (unique), amount_kobo, status,
  channel, paid_at, raw (json), created_at
Inspection
  paid_at, paid_amount_kobo, payment_reference
```

### Security rules

- Amount and price come from the server. A client-supplied amount is ignored.
- Webhook verification uses the raw request body, before JSON parsing.
- Reject a webhook whose amount, currency or reference does not match the pending row.
- Use test keys until launch; never expose the secret key to the browser.
- Log the reference, not the card data. CheckMoto never sees card data.
- Rate-limit initialize and verify per user.

## Repos reviewed

| Repo | Use | Limit |
|---|---|---|
| `PaystackOSS/sample-react` | Popup integration pattern (`react-paystack`, `<PaystackButton/>`, hooks) | Sample only; server verification is still required |
| `dev-inately/paystack-events` | Reference for webhook signature checking and `charge.success` handling | Express middleware; FastAPI needs the same logic written directly |
| `habibjutt/nextjs_boilerplate` | Webhook idempotency, receipt and entitlement patterns | Stripe subscriptions, the opposite billing model; not adopted |

## Decisions (1 Dec 2026)

| Decision | Choice |
|---|---|
| Paid item | The **final verdict**: grade, repair breakdown, fair offer, seller script, sealed report |
| Single price | **₦2,000** per verdict |
| 5-pack | **₦7,000** (30% off, ₦1,400 per verdict) |
| 10-pack | **₦12,000** (40% off, ₦1,200 per verdict) — **best value**. Changed 5 Dec 2026 from ₦16,000, which cost more per verdict than the 5-pack |
| Subscriptions | None |
| Download | **Yes for paid verdicts**: downloadable report plus a share link. The free VIN preview stays non-downloadable |
| Dealer pack | The 10-pack is the dealer pack; no separate tier at launch |
| Launch promo | **First verdict free** for new accounts, full report, capped at 100 accounts, no fake counter |
| Promo eligibility | Accounts created on/after `CHECKMOTO_PROMO_START`; one per Firebase UID; no card |
| After the promo | Normal prices; later verdicts are locked until paid or a credit is spent |

The price per verdict falls as the pack grows (₦2,000 → ₦1,400 → ₦1,200), so a bigger pack is
never worse value. The 10-pack has the lowest price per verdict, so it is the one marked best
value on the pricing page.

Pricing review: keep ₦2,000 per single verdict at launch. After about 100 paid verdicts, test
₦3,000 for new buyers and keep it if conversion holds.

Implementation status: pricing is on the marketing page (`web/lib/pricing.ts`,
`PricingSection`). Checkout is redirect-only through `initialize`/`verify`. The API owns
these prices; the client never sends an amount.

## Open decisions

1. Refund wording for a digital report that has already been unlocked.
2. Whether the launch price stays ₦2,000 after the first cohort.
3. Whether a paid verdict's share link is public or view-only with a token.
