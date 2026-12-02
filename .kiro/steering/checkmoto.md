# CheckMoto steering

## Product
CheckMoto grades a used car, prices Lagos repairs and produces a fair offer for Nigerian
buyers. Public marketing page plus an offline-first PWA. End users are everyday buyers,
not developers.

## Stack and commands
- Next.js static export in `web/`, React 19, Tailwind v4 plus hand-written CSS in
  `web/app/globals.css`.
- FastAPI in `app/`, PostgreSQL in production.
- Type check: `cd web && npm exec tsc -- --noEmit`
- Build: `cd web && npm run build`
- Never start a dev server unless asked. Do not change deployment config.

## Non-negotiable rules
- Follow `design/standard.json` v3.1 and `design/mobile-standard.json`.
- No fabricated proof, scarcity, testimonials, counters or “X people bought”. Every number
  is real or labelled sample.
- No new dependencies without approval. No animation library.
- `prefers-reduced-motion` is P0: no transition beyond opacity.
- Motion is 150–250ms, transform/opacity only, no loops, no autoplay carousels.
- Content must stay visible if JavaScript fails. Reveal effects are progressive
  enhancement, never the only way content appears.
- 44px targets, 16px body, no horizontal scroll at 320/390px.
- Do not refactor unrelated components. Keep diffs small and reviewable.

## Animation libraries
- Default: CSS transitions plus the `Reveal` IntersectionObserver hook. No library.
- Do not install GSAP, Motion, Anime.js, AutoAnimate, Lenis, AOS, Animate.css, Lottie,
  Three.js, MagicUI, React Bits or Unizoy on your own.
- If a task seems to need one, stop and submit the library proposal in
  `docs/animation-libraries.md` (name, measured size, why CSS is insufficient,
  reduced-motion behaviour, cleanup, licence, fallback). Wait for approval.
- The full decision matrix is `docs/animation-libraries.md`. It is binding.

## Homepage files
- `web/components/CheckMotoApp.tsx`: `MarketingHero`, `VinPreview`, `PricingSection`,
  `HomeSections`, `PublicLanding`.
- `web/app/globals.css`: motion and layout classes.
- `web/lib/pricing.ts`: package data.
- `web/components/PublicFooter.tsx`.

## Definition of done
1. `tsc` clean and `npm run build` succeeds.
2. Checked at 390px and 1440px, light and dark.
3. Reduced motion shows no transitions.
4. No console errors, no layout shift caused by reveal effects.
5. Diff limited to the files named in the task.
