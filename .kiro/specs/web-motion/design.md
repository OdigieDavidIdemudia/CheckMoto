# Web motion — design

## Approach
CSS transitions plus one tiny IntersectionObserver hook. No animation library.

### 1. Reveal (sections and the VIN result)
Add `web/components/Reveal.tsx`:

```tsx
"use client";
export default function Reveal({ children, delay = 0 }: { children: React.ReactNode; delay?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (!("IntersectionObserver" in window)) { el.dataset.visible = "true"; return; }
    el.dataset.reveal = "true";
    const io = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) { el.dataset.visible = "true"; io.disconnect(); }
    }, { rootMargin: "0px 0px -10% 0px", threshold: 0.12 });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return <div ref={ref} className="reveal" style={delay ? { transitionDelay: `${delay}ms` } : undefined}>{children}</div>;
}
```

CSS in `web/app/globals.css`:

```css
.reveal[data-reveal="true"] { opacity: 0; transform: translateY(12px); }
.reveal[data-reveal="true"][data-visible="true"] { opacity: 1; transform: none; }
.reveal { transition: opacity 220ms cubic-bezier(0.4, 0, 0.2, 1), transform 220ms cubic-bezier(0.4, 0, 0.2, 1); }
@media (prefers-reduced-motion: reduce) {
  .reveal, .reveal[data-reveal="true"] { transition: none; opacity: 1; transform: none; }
}
```

Important: `.reveal` is visible by default. `opacity: 0` only applies after JS sets
`data-reveal`. If the observer never fires, the element must still be made visible; the
static export is client-rendered, so a fully no-JS page is N/A.

Wrap: the four `HomeSections` blocks (problem, how, what you get, pricing) and the FAQ
block. Do not wrap the hero or the VIN input; they must paint immediately.

### 2. VIN result entrance
In `VinPreview`, add `key={data.vin}` to the result card and a class `result-enter`.
Keyframes: opacity 0 → 1, translateY(8px) → 0, 180ms. Reduced motion: none.

### 3. Pricing feedback
```css
.pricing-card { transition: transform 150ms cubic-bezier(0.4,0,0.2,1), border-color 150ms ease; }
.pricing-card:hover, .pricing-card:focus-within { transform: translateY(-2px); border-color: var(--accent); }
@media (prefers-reduced-motion: reduce) { .pricing-card { transition: none; } .pricing-card:hover { transform: none; } }
```
Add `className="card pricing-card ..."` in `PricingSection`.

### 4. Hero sample switch
The grade already re-renders on toggle. Add a `key={evidence ? "with" : "without"}` to the
`.vp-grade` element and a `sample-swap` class: opacity 0 → 1, 180ms. No size change.

## Constraints
- Only `web/components/CheckMotoApp.tsx`, `web/components/Reveal.tsx`, `web/app/globals.css`.
- No `framer-motion`, no GSAP, no Lottie, no Three.js, no Animate.css, no AOS.
- Do not touch backend, payments, auth or app screens.
- Respect `prefers-reduced-motion` in every rule.
- The library matrix in `docs/animation-libraries.md` decides what may be proposed later.
  Kiro must not install anything unapproved.

## Verification
- `npm exec tsc -- --noEmit` and `npm run build`.
- Browser at 390 and 1440: scroll slowly, reload, keyboard-tab through pricing.
- Emulate reduced motion and confirm the page is static.
- Disable JS and confirm all sections are visible.
