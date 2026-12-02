# Launch promo — tasks

- [ ] 1. Add `CHECKMOTO_PROMO_START` and `CHECKMOTO_PROMO_CAP` (default 100) to
      `app/config.py` and `.env.example`.
- [ ] 2. Add the `PromoGrant` model (`firebase_uid` PK, `inspection_id` unique, `granted_at`,
      `source`). New table only.
- [ ] 3. Add `_maybe_grant_free_verdict` in `app/main.py` and call it after the inspection is
      persisted, before the response is returned.
- [ ] 4. Add `GET /api/promo` returning `active`, `cap`, `granted`, `remaining`; no PII.
- [ ] 5. Add `tests/test_promo.py`: new user after start, old user, second inspection, cap,
      idempotent repeat.
- [ ] 6. Add `api.promo()` to `web/lib/api.ts`.
- [ ] 7. Show “First verdict free” in the hero and pricing **only when `active` is true**.
      Never render `remaining`.
- [ ] 8. Show a quiet “Launch offer · free verdict” label on a free verdict.
- [ ] 9. `grep -R "58" web/` and `grep -R "only .* left" web/` must be clean.
- [ ] 10. Run `tsc`, `python tests/test_promo.py`, and `npm run build`.
- [ ] 11. Check 390/1440, light/dark; confirm no layout shift and no new dependency.
- [ ] 12. Report the real granted/remaining values from the test DB.

## Hard stop
If the backend cannot prove a grant is real, do not show any count or urgency. Hiding the
copy is better than inventing a number.
