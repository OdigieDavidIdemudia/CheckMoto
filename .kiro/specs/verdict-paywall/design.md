# Verdict paywall and checkout — design

## Backend
### One redaction helper
Add `_redact_unpaid(payload, paid)` in `app/main.py`, or build the response through a small
function used by all three returns:

- `grade_inspection`
- `grade_with_uploads`
- `get_inspection`

When `paid` is false:
```python
report["fair_offer_price_ngn"] = 0
report["price_variance_pct"] = 0
report["price_label"] = "Unlock to see the fair offer"
findings = []
negotiation_script = ""
locked_fields = ["fair_offer", "findings", "script", "download"]
```
Add `locked_fields: list[str] = []` to both schemas. Keep `paid`.

The entitlement check is already available:
`await payment_service.has_entitlement(session, uid, inspection_id)`.

### Unlock
- `POST /api/inspections/{id}/unlock` already exists and spends one credit.
- Single checkout: `initialize` with `inspection_id`; `_mark_paid` spends one of the
  purchased credits on that inspection.
- No new endpoint needed.

### Checkout return
- The backend already returns `authorization_url` and the callback
  `https://checkmoto.web.app/?payment=<reference>`.
- Keep it. Do not add a second redirect mechanism.

## Frontend
### Verdict screen
- Add `paid: boolean` and `lockedFields: string[]` to `VerdictView`.
- If `!paid`:
  - Show the existing grade card and repair estimate.
  - Replace the fair-offer stat with **Locked**.
  - Hide findings and the seller script.
  - Hide download/share.
  - Show an unlock panel:
    - “Unlock this verdict — ₦2,000” primary button
    - “Or use 1 credit” if the wallet has a credit
    - “Buy 5 for ₦7,000” and “Buy 10 for ₦12,000” links to Settings/pricing (prices from
      `web/lib/pricing.ts`)
- Use `SINGLE_VERDICT_NGN` from `web/lib/pricing.ts`; never hardcode 2000 in the view.

### Return handling
In `CheckMotoApp`, after `authReady` and `authUser`:
```ts
const reference = new URLSearchParams(location.search).get("payment");
if (reference) {
  await api.verifyPayment(reference);
  history.replaceState({}, "", location.pathname);
  // refresh the wallet and, if the payment had an inspection, open it
}
```
- If the reference had an `inspection_id`, open that saved verdict after verification.
- Otherwise update the credit balance and show “Payment confirmed”.
- On error, keep the reference in the URL and show a retry/support message.

### Settings
Add a small “Verdict credits” card:
- Current balance from `api.paymentMe()` or `api.me()`.
- Buy 5 / Buy 10 buttons → `initializePayment` → redirect.
- No card fields in the app.

### Single unlock click
```ts
const { authorization_url } = await api.initializePayment("single", inspectionId);
window.location.assign(authorization_url);
```
Store the inspection id in `sessionStorage` before redirecting so the return can reopen it.

## Tests
`tests/test_paywall.py`:
1. Promo first verdict: full, `paid=true`.
2. Second verdict: `paid=false`, locked fields, fair offer 0, no script/findings.
3. `GET /api/inspections/{id}` for the second is also redacted.
4. Pack purchase in mock mode → credits; `POST /unlock` → full report.
5. Single purchase with `inspection_id` in mock mode → entitled; second verify idempotent.
6. Delete after entitlement still succeeds.

Frontend: `tsc`, build, and a mock checkout return (`?payment=...`) that updates the view.

## Files
- `app/main.py`, `app/schemas.py`, `tests/test_paywall.py`
- `web/components/VerdictScreen.tsx`, `web/components/CheckMotoApp.tsx`,
  `web/components/SettingsPage.tsx`, `web/lib/api.ts`, `web/app/globals.css`
- `docs/payments.md`

## Constraints
- Do not change prices or packages.
- Do not add a payment SDK or new dependency.
- Do not let the client decide `paid`.
- Do not enable the promo in Render as part of this task.
