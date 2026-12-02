# Web motion — requirements

## Goal
The homepage feels too static. Add a small, calm motion system that makes the page feel
finished without looking AI-generated or slowing it down. Scope: the public homepage only.

## User stories
1. As a visitor, the page should feel alive as I scroll, without waiting for animations.
2. As a visitor who prefers reduced motion, the page must be completely still.
3. As a buyer, motion should point to the VIN input and the sample verdict, not distract.

## Required motion (maximum four types)
1. **Section entrance** — first time a section enters the viewport, it fades in and rises
   12px. 220ms. Once only. Never replays on scroll up.
2. **VIN result entrance** — when a preview result appears, the card fades in and rises
   8px. 180ms. Keyed to the VIN so a new VIN animates again.
3. **Pricing feedback** — on hover/focus, a pricing card moves up 2px and its border
   changes. 150ms. No scale.
4. **Hero sample switch** — when “Answers only / With evidence” changes, the grade and
   caption cross-fade in 180ms. No layout shift.

## Explicitly forbidden
- Fade-up on every single element, stagger chains longer than three items, parallax,
  marquee, typewriter text, confetti, glow pulses, shimmer, gradient animation.
- Autoplay carousels or auto-rotating banners.
- Animating height, width, top, left, box-shadow or filters.
- `transition: all`.
- A JavaScript-only reveal that leaves content invisible when JS fails.
- Any new npm package.

## Acceptance criteria
- If `IntersectionObserver` is unsupported, or the observer never fires, the reveal must
  fail open: content becomes visible. The static export is client-rendered, so a fully
  JavaScript-disabled page is **N/A** for this architecture; do not treat it as a blocker.
- With `prefers-reduced-motion: reduce`, no transform or opacity transition runs.
- Cumulative Layout Shift caused by these effects is effectively zero; elements keep their
  space before reveal.
- The build size does not increase by more than ~2 kB gzipped.
- No animation runs while the tab is hidden.
- Works at 390px and 1440px, light and dark.
- Keyboard focus shows the same state as hover on pricing cards.

## Library policy
- This pass uses **no animation library**. CSS plus one IntersectionObserver hook only.
- `docs/animation-libraries.md` is binding. GSAP, Motion, Anime.js, AutoAnimate, Lenis,
  AOS, Animate.css, Lottie, Three.js, MagicUI, React Bits and Unizoy are not installed.
- If a task cannot be done cleanly in CSS, stop and submit the library proposal in that
  document. Do not install first.
- Future candidates, not this pass: Motion for app layout transitions; AutoAnimate for the
  Verdicts list; Lottie for one lazy-loaded illustration; GSAP only on a separate campaign
  page.

## Out of scope
App screens, evidence capture, verdict screen, admin, payment UI, scroll hijacking,
autoplay carousels and any new npm package.
