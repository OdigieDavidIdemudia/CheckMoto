# Launch promo — design

## Backend
- `app/models.py`: new `PromoGrant` model (`firebase_uid` PK, `inspection_id` unique,
  `granted_at`, `source`). New table, so `create_all` is enough; do not alter existing tables.
- `app/config.py`: `promo_start` (ISO string or None), `promo_cap` (default 100).
- `app/main.py`: helper `_maybe_grant_free_verdict(session, uid, inspection_id)`.
  - Return early if no start date, user missing, `user.created_at < start`, or a grant
    already exists.
  - Count `PromoGrant`; return early at the cap.
  - Create `PromoGrant` and a `ReportEntitlement` with `payment_id=None`.
  - Idempotent on `inspection_id`.
- Call the helper immediately after the inspection is persisted and before the response is
  built, so the response already has `paid=True`.
- `GET /api/promo`: public, returns `active`, `cap`, `granted`, `remaining`. Cache 60s.
  `active` is true only when a start date exists and `granted < cap`.
- Tests: new user after start gets one; second inspection does not; old user does not; cap
  blocks; repeated save is idempotent.

## Frontend
- Add `api.promo()` and a small `usePromo` fetch in the public page.
- Show “First verdict free” in the hero kicker and the pricing note **only when
  `active` is true**. Do not render `remaining`.
- Verdict screen: when `paid` is true and the entitlement source is the promo, show a quiet
  “Launch offer · free verdict” label. Do not show a countdown.
- No banner, no carousel, no progress bar, no animation beyond the approved motion spec.
- If `/api/promo` fails, hide the free-first copy. Never fall back to a number.

## Files
- `app/models.py`, `app/config.py`, `app/main.py`, `tests/test_promo.py`
- `web/lib/api.ts`, `web/components/CheckMotoApp.tsx`, `web/app/globals.css`
- `.env.example`, `docs/payments.md`

## Constraints
- No new dependency.
- No change to Paystack checkout.
- Do not display a fake or hardcoded number anywhere.
- Keep the existing “free VIN preview, free grade” copy intact.
