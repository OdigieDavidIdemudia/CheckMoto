# Launch promo — requirements

## Goal
Announce a launch offer — free checks for the first 100 buyers — with honest urgency.

## Non-negotiable
- **No fabricated numbers.** A hardcoded “58 of 100” is not allowed. The displayed count must
  come from real recorded activity, or the number must be omitted.
- No countdown that resets, no fake “only 2 left”, no auto-rotating urgency carousel.
- If the offer is not active, the banner is absent, not shown disabled.

## Three acceptable variants

### A. Real counter (recommended if the offer is live)
- Cap: 100.
- Claimed: number of **distinct users who completed an inspection** since the promo start.
- Remaining: `max(0, cap - claimed)`.
- Display: “58 of 100 free checks left” only when the data actually says 58.
- Data source: `GET /api/promo` returning
  `{ "active": true, "cap": 100, "claimed": 42, "remaining": 58, "ends_at": "..." }`.
- Backend counts `distinct Inspection.firebase_uid` created after `CHECKMOTO_PROMO_START`.
- No new table required.

### B. Static offer with a real deadline
- “Free checks for the first 100 buyers. Ends 15 December.”
- No number. The deadline is real and enforced by the same promo window.
- Use when the backend counter is not ready.

### C. 58 of 100, truthfully
- Only if 42 real buyers have already claimed a free check and that is recorded.
- Distribute 42 real promo invites/codes to actual people first, then show the true count.
- Never seed fake rows to reach 42.

## Placement and behaviour
- A single strip below the sticky nav, above the hero. It must not cover the nav or push
  the hero down after load (reserve its height or render server-side).
- Dismiss button stores dismissal in `sessionStorage`; it returns next session.
- One message only. Do **not** build an auto-rotating slider. If multiple messages are
  required later, use manual previous/next controls, no autoplay.
- The VIN input stays visible without scrolling on a 390px screen where possible.
- Links go to `#vin-preview`, not a new page.

## Copy
- A: “58 of 100 free checks left. Start with your VIN.”
- B: “Free checks for the first 100 buyers. Ends 15 Dec.”
- Avoid “Hurry!”, “Last chance”, exclamation marks and fake urgency.

## Accessibility
- `role="status"` is not appropriate for a persistent banner; use a normal region with
  `aria-label="Launch offer"`.
- Dismiss button 44×44px with `aria-label="Dismiss offer"`.
- Progress bar: `role="progressbar"` with `aria-valuemin/max/now`; visible text states the
  same numbers.
- Reduced motion: no animated progress fill; render the bar at its value.

## Acceptance
- `grep -R "58" web/` finds no hardcoded promo number.
- Removing `/api/promo` or setting it inactive hides the banner.
- No layout shift from the banner; measure CLS.
- Works at 320/390/1440, light and dark.
- No new dependency.
