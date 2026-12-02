# Launch promo — design

## Data
Add `GET /api/promo` (public, no auth) to `app/main.py`:

```json
{
  "active": true,
  "cap": 100,
  "claimed": 42,
  "remaining": 58,
  "ends_at": "2026-12-15T23:59:59+01:00"
}
```

- `CHECKMOTO_PROMO_START` and `CHECKMOTO_PROMO_END` are ISO timestamps in env.
- `active` is true only between them.
- `claimed` = `select count(distinct Inspection.firebase_uid)` where
  `Inspection.created_at >= start` and `< end`.
- `remaining = max(0, cap - claimed)`.
- Cache for 60 seconds; no personal data.

If the endpoint is unavailable, the frontend shows variant B (static + deadline) or nothing.
It must never invent a number.

## Frontend
Create `web/components/PromoBanner.tsx`:

- Fetch `/api/promo` once on mount.
- If inactive or fetch fails, render nothing.
- `sessionStorage` key `checkmoto.promoDismissed=1`.
- Layout: full-width strip, navy background, emerald progress, white text, dismiss icon.
- Max height 56px on phones; text wraps to two lines maximum.
- Link to `#vin-preview`.

Mount it in `PublicLanding` between the nav and `MarketingHero`.

## Progress bar
- Width `remaining / cap` percent (remaining, not claimed).
- Static width by default; 400ms width transition only if reduced motion is not set.
- `role="progressbar"`, `aria-valuemin={0}`, `aria-valuemax={cap}`, `aria-valuenow={remaining}`.

## Files
- `app/main.py` (endpoint only), `app/config.py` (promo window), `web/lib/api.ts`,
  `web/components/PromoBanner.tsx`, `web/components/CheckMotoApp.tsx` (mount),
  `web/app/globals.css` (strip styles).
- No new dependency, no new table.

## Test
- Active window returns 200 with numbers that match the DB.
- Outside the window returns `active: false`.
- Frontend hides when inactive or the request fails.
- No hardcoded 58 anywhere.
