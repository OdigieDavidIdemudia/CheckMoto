# VIN community history — design

## Data
No change to existing tables. `create_all` creates the two new tables.

### Mileage on the inspection
Stored in `Inspection.answers` JSON (no migration):
```python
answers["odometer"] = {"value": 61000, "unit": "km", "km": 61000}
```
`GradeRequest` and the upload form gain optional `odometer_value: int | None` and
`odometer_unit: Literal["km", "mi"] = "km"`. Validate `0 <= km <= 2_000_000`.

### New table `community_views`
Records that a buyer was shown a contributor's inspection and then saved their own.
```text
id (uuid PK)
source_inspection_id (FK inspections)   shown row
contributor_uid (FK users)              owner of the shown row
viewer_uid (FK users)                   the buyer who was helped
viewer_inspection_id (FK inspections)   the buyer's own saved inspection
vin
created_at
UNIQUE (contributor_uid, viewer_uid)    one help per buyer per contributor
```

### New table `community_rewards`
```text
id (uuid PK)
contributor_uid (FK users)
credits (int, always 1)
helped_count_at_grant (int)
created_at
```
The credit itself goes to the existing `CreditBalance`.

## Backend
### `app/community.py`
Extend `prior_inspections(session, vin, viewer_uid=None, public=False)`:
- Keep the consent filter. Apply `limit` **after** filtering (today it is applied before,
  which can hide older shared rows).
- Exclude the viewer's own inspections.
- Per row: `inspected_at` (month precision), `city`, `grade`, `composite_score`,
  `odometer_km`, `dealbreakers`, `frequent_inspector`, and, when `public=False`,
  `findings: [{item_key, status, source}]` for `fail` / `minor_wear` only.
- Add `flags`:
  - `mileage_down`: any later row more than 2% below an earlier row; include both readings
    and dates.
  - `disagree`: item keys with `fail` in one row and a self-reported `pass` in a later row.
- `public=True` returns `count`, the latest row's date, grade and mileage, and `flags`
  without item names.

### `app/main.py`
- `GET /api/vin/{vin}/community` passes `viewer_uid=user.uid`.
- `GET /api/preview/{vin}` adds `community` from `prior_inspections(..., public=True)`.
- In `_persist`, store `answers["odometer"]`. After the inspection is saved, call
  `community.record_help(session, viewer_uid, vin, new_inspection_id)`. It inserts a
  `community_views` row per distinct contributor whose shared row was in the newest
  five-row window shown to the buyer before the save, then calls
  `maybe_reward(contributor_uid)`.
- `maybe_reward`: count `community_views` rows for the contributor; grant one credit per
  completed set of 3 not yet rewarded, respecting 3 per calendar month. Idempotent.
- `GET /api/me/community`: `{helped: int, credits_earned: int}`.

### Frequent inspector
`count(distinct vin)` over the contributor's inspections in the last 30 days `>= 5`.
Computed per request for the (at most 5) contributors shown. No cache: it is one small query.

## Frontend
- **Car step** (`CheckMotoApp.tsx`): odometer number input (`inputMode="numeric"`) with a
  km/mi select and the hint line. Sent with the grade.
- **VIN step result**: replace the current community block with the "Seen before" card:
  rows, flags in the warning colour, and a "Check these first" list of past findings.
- **Inspect step**: under the question, one line per past finding for that `item_key`.
- **Landing preview** (`VinPreview`): one line when `community.count > 0`, e.g. "Inspected
  with CheckMoto twice. Latest: Mar 2026, grade B, 61,000 km." plus any flag.
- **Verdict screen**: show the mileage flag when present.
- **Settings**: "Your shared inspections helped N buyers · M credits earned", from
  `/api/me/community`, under the existing contribution toggle.
- Wording follows the requirements. No counters or numbers that are not real.

## Files
- `app/community.py`, `app/main.py`, `app/models.py`, `app/schemas.py`
- `tests/test_community.py` (extended)
- `web/lib/api.ts`, `web/components/CheckMotoApp.tsx`, `web/components/VerdictScreen.tsx`,
  `web/components/SettingsPage.tsx`, `web/app/globals.css`

## Constraints
- No new dependency. No paid provider.
- Never expose asking price, offer, script, photos, audio, notes or IDs.
- The paywall rules are unchanged: community data never contains locked fields.
- Consent withdrawal hides rows immediately; reward counts already earned are kept.
