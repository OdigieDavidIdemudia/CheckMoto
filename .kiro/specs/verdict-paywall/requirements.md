# Verdict paywall and checkout — requirements

## Goal
The first verdict is free for new accounts. Every later verdict must be unlocked with a
credit or a one-time payment. The server, not the UI, decides what is visible.

## User stories
1. As a buyer with an unpaid second verdict, I see the grade and repair total, but the fair
   offer, findings and seller script are locked.
2. As a buyer, I can unlock that verdict once for ₦2,000 and keep it open forever.
3. As a buyer, I can buy a 5 or 10 pack of credits and spend one later.
4. As a buyer who already paid, reopening the verdict shows everything with no second charge.
5. As the owner, I can see paid verdicts and credits in `/admin`.

## Free vs locked
Free (no payment): grade letter, headline, overall score, repair estimate, the checks the
buyer answered, VIN/history warnings, integrity verification, and the fact that the verdict
is saved.

Locked until entitled:
- `fair_offer_price_ngn` and the asking-gap figure
- `findings` (the per-item repair breakdown)
- `negotiation_script`
- download/share of the report

## Server rules
- Add `paid` and `locked_fields` to `GradeResponse` and `PersistedGrade`.
- If no `ReportEntitlement` exists for the inspection:
  - set `paid=false`
  - return `fair_offer_price_ngn=0`, `price_variance_pct=0`,
    `price_label="Unlock to see the fair offer"`
  - return `findings=[]`, `negotiation_script=""`
  - list `locked_fields=["fair_offer","findings","script","download"]`
- If entitled: return everything as today.
- The first free verdict is entitled by the promo and is not redacted.
- Never trust a client-supplied `paid` flag, price or entitlement.

## Checkout
- Single: from the unpaid verdict, `POST /api/payments/initialize` with
  `{package:"single", inspection_id}`; redirect to the returned `authorization_url`.
- Pack: from Settings, initialize `five` or `ten` without an inspection; redirect.
- Return URL: `/?payment=<reference>`. On app load, after auth is ready, call
  `GET /api/payments/verify/<reference>`, then clear the query string.
- After a single payment, the inspection is entitled automatically and the screen reloads
  with the full verdict.
- After a pack, the credit balance updates and the verdict shows “Use 1 credit”.
- If verification fails, show a plain error with a support link; do not show a fake success.
- No Paystack popup. Redirect only. No new dependency; use the existing API client.
- Paystack test mode must work. Mock mode remains local-only.

## Promo interaction
- First verdict free: full report.
- Second verdict: unpaid and redacted until paid or a credit is spent.
- Do not enable `CHECKMOTO_PROMO_START` in production until this gate ships.

## Offline exception
A locally computed offline verdict cannot be paywalled. It stays as it is, clearly labelled
“Offline verdict computed on this phone”. Do not claim it is paid. The gate applies to the
saved/cloud verdict.

## Acceptance
- Second verdict response has `paid=false`, `fair_offer_price_ngn=0`, empty findings and
  script, and `locked_fields`.
- Direct API calls cannot retrieve the locked fields without an entitlement.
- First promo verdict remains full.
- Spending a credit unlocks and is idempotent.
- Single test payment unlocks exactly one inspection.
- Pack test payment increases credits without unlocking a specific inspection.
- Reopening a paid verdict never charges again.
- Deleting an inspection after payment still works (existing cleanup).
- No new dependency, `tsc` and build pass.
