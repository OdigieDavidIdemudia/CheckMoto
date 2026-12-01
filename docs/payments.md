# Payments: pay once, no subscription

Status: **proposal, not implemented.** Decision pending. This note exists so the choice is
recorded before code.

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
| 5-pack | **₦7,000** (30% off, ₦1,400 per verdict) — **best value** |
| 10-pack | **₦16,000** (20% off, ₦1,600 per verdict) |
| Subscriptions | None |
| Download | **Yes for paid verdicts**: downloadable report plus a share link. The free VIN preview stays non-downloadable |
| Dealer pack | The 10-pack is the dealer pack; no separate tier at launch |

The 5-pack is deliberately the best price per verdict, so it is the one highlighted on the
pricing page. The 10-pack saves more in absolute terms but costs more per verdict.

Implementation status: pricing is on the marketing page (`web/lib/pricing.ts`,
`PricingSection`). Checkout is **not built**. The API must own these prices at checkout;
the client must never send an amount.

## Open decisions

1. Refund wording for a digital report that has already been unlocked.
2. Whether the launch price stays ₦2,000 after the first cohort.
3. Whether a paid verdict's share link is public or view-only with a token.
