# Launch promo — free first verdict

## Decision (2 Dec 2026)
- **Free first verdict** for a **new account**, full report: grade, repair breakdown, fair
  offer, seller script.
- **100 accounts** total.
- Only accounts created **on or after the promo start**.
- **No card, no checkout** for the free verdict.
- **No fabricated counter, no “58 left”, no countdown.** The number is a backend cap, not a
  marketing device.
- After the free verdict, the normal prices apply: ₦2,000 / ₦7,000 / ₦12,000 (the 10-pack was
  ₦16,000 until 5 Dec 2026).

## Why
The checkout UI is not built yet. A free first verdict is truthful, shippable now, and gives
new buyers a complete result they can judge. Charging for the first verdict would require
the full Paystack UI first.

## Rules
1. One free verdict per Firebase UID, ever.
2. The free verdict is granted automatically when the first inspection is saved. No “claim”
   button and no payment step.
3. It must be a **complete** verdict. Do not withhold the fair offer or script; a teaser
   would feel dishonest.
4. Cap at 100 granted accounts. When the cap is reached, stop granting; do not show a fake
   number or a resettable countdown.
5. Eligibility: `User.created_at >= CHECKMOTO_PROMO_START` (ISO timestamp) and no existing
   grant.
6. The grant is idempotent. Re-saving or re-opening the same inspection never grants twice.
7. Media analysis remains optional and governed by the existing consent rules. The free
   verdict does not force photos or audio.

## Copy
- Hero kicker: “Free VIN check · First verdict free”
- Pricing note: “First verdict free for new accounts. Then ₦2,000 per car.”
- No “only X left”, no “hurry”, no exclamation marks.
- If the cap is reached, hide the free-first copy rather than saying “sold out”.

## Data
New table `promo_grants`:

```text
firebase_uid (PK, FK users)
inspection_id (unique, FK inspections)
granted_at
source = "launch_free"
```

`GET /api/promo` (public) returns:
```json
{ "active": true, "cap": 100, "granted": 42, "remaining": 58 }
```
The frontend uses only `active` to show or hide the copy. It must **not** display
`remaining`, so there is no fake urgency and no stale number.

## Acceptance
- A new account after the start date gets a paid/free entitlement on its first saved
  inspection.
- The same account does not get a second free verdict.
- An account created before the start date gets nothing.
- Grant 101 is refused when the cap is 100.
- `paid` is true for the free verdict and the UI labels it “Launch offer”.
- No promo number is hardcoded in `web/`.
- No new dependency.
