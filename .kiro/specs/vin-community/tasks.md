# VIN community history — tasks

- [x] 1. Add optional `odometer_value` / `odometer_unit` to `GradeRequest` and the upload
      form; store `answers["odometer"]` with `km`; validate the range.
- [x] 2. Add `CommunityView` and `CommunityReward` models (new tables only).
- [x] 3. Extend `prior_inspections`: filter before limit, exclude the viewer, add city,
      mileage, findings, frequent-inspector label and the `public` summary.
- [x] 4. Add the `mileage_down` and `disagree` flags. (`mileage_flag` is also returned on the
      verdict responses, comparing the buyer's own reading with earlier shared ones.)
- [x] 5. Add `record_help` and `maybe_reward` after save; enforce one help per buyer per
      contributor, one credit per 3 helps, 3 per month, idempotent.
- [x] 6. Add `community` to `/api/preview/{vin}` and `GET /api/me/community`.
- [x] 7. Extend `tests/test_community.py`: summary with mileage, unshared hidden, withdrawal,
      public redaction, own rows excluded, both flags, reward on the third distinct buyer,
      duplicate buyer ignored, monthly cap.
- [x] 8. Car step: odometer input with km/mi and hint.
- [x] 9. VIN step "Seen before" card with flags and "Check these first".
- [x] 10. Past finding line under each matching checklist item.
- [x] 11. Landing preview community line; verdict mileage flag; Settings helped/credits line.
- [x] 12. Run `test_community`, `test_api`, `test_paywall`, `test_promo`, `tsc`,
      `npm run build`.
- [ ] 13. Check 390 and 1440, light and dark; no horizontal scroll; 44px targets.
      Not done: headless Chrome stalls on this machine. Needs a manual pass.

## Hard stops
- Any community response that includes asking price, offer, script, media, notes or IDs.
- Any row shown without current contribution consent.
- Any reward that can be earned by viewing without a saved inspection.
