# Web motion — tasks

- [ ] 1. Add `web/components/Reveal.tsx` exactly as specified. No dependencies.
- [ ] 2. Add `.reveal` rules and the reduced-motion override to `web/app/globals.css`.
- [ ] 3. Wrap four `HomeSections` blocks and the FAQ block in `<Reveal>`; do not wrap the
      hero or the VIN input. Max delay 80ms, only for paired cards.
- [ ] 4. Add `result-enter` keyframes and a `key={data.vin}` wrapper to the VIN result card.
- [ ] 5. Add `pricing-card` class and hover/focus-within styles. No scale.
- [ ] 6. Add the 180ms sample-grade swap in `MarketingHero`.
- [ ] 7. Verify reduced motion: no transitions, all content visible.
- [ ] 8. Verify JS disabled: all content visible.
- [ ] 9. Run `cd web && npm exec tsc -- --noEmit` and `npm run build`.
- [ ] 10. Check 390px and 1440px, light/dark, and confirm no horizontal scroll.
- [ ] 11. Report the build size change and attach before/after screenshots.

## Stop conditions
- Any new dependency.
- Any change outside the three named files.
- Any animation that hides content before JS runs.
- Any animation longer than 250ms.
