# Launch promo — tasks

- [ ] 1. Add `CHECKMOTO_PROMO_START`, `CHECKMOTO_PROMO_END`, `CHECKMOTO_PROMO_CAP` to
      `app/config.py` and `.env.example`.
- [ ] 2. Add `GET /api/promo` to `app/main.py`. Count distinct inspection users in the
      window. Return `active: false` outside it. No PII.
- [ ] 3. Add a 60-second in-memory cache and a test with a fixed window.
- [ ] 4. Add `promo` to `web/lib/api.ts`.
- [ ] 5. Add `web/components/PromoBanner.tsx` with dismiss, progress, reduced-motion
      handling and a `#vin-preview` link.
- [ ] 6. Mount it between the public nav and the hero.
- [ ] 7. Add strip styles to `web/app/globals.css`; no layout shift, 44px dismiss.
- [ ] 8. Verify: inactive window hides it; failed fetch hides it.
- [ ] 9. `grep -R "58" web/` must not find a promo constant.
- [ ] 10. Run `tsc`, `npm run build`, check 390/1440, light/dark, reduced motion.
- [ ] 11. Report the real claimed/remaining values from the test DB.

## Hard stop
If the backend cannot supply a real count, implement variant B (static copy + real deadline)
and do not display any progress number.
