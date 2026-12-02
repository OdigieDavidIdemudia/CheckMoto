# Animation libraries — when to use what

CheckMoto is a phone-first inspection tool used at a car lot on weak signal. Motion must
explain state, not perform. The default remains CSS transitions plus one
IntersectionObserver. Libraries are approved per feature, with a measured cost.

## Decision rules

1. **No library without a spec that names it.** Kiro must not install one on its own.
2. Budget: measure the gzipped delta. A homepage addition above ~15 kB needs a clear win.
3. No scroll hijacking, no autoplay carousel, no marquee, no shimmer, no looping ambient
   motion, no pinning on phones.
4. `prefers-reduced-motion` disables it completely.
5. Content must be visible without JavaScript.
6. No layout shift caused by the animation.
7. Check the licence and static-export compatibility before adding.
8. If CSS can do it in under 20 lines, do not add a library.

## The list

| Library | What it is good for | Verdict for CheckMoto | When it may be used |
|---|---|---|---|
| **GSAP + ScrollTrigger** | Complex timelines, pinning, scroll choreography | **Not now.** Tens of kB for four effects; pinning is hostile on phones | A dedicated campaign page with an approved storyboard, never the homepage or app |
| **Motion (framer-motion)** | React layout transitions, springs, gestures | **Later.** Useful if verdict cards need shared-layout transitions | App screens only, after a measured need; not the public page |
| **Anime.js** | SVG path/attribute animation | **Not now.** CSS/SVG attributes are enough for the silhouette | One SVG illustration, if a designer supplies the sequence |
| **AutoAnimate** | Automatic list add/remove transitions | **Candidate.** Tiny, useful for the Verdicts list if it janks | App list transitions, with approval |
| **Lenis** | Smooth scrolling | **No.** Changes native scroll, hurts accessibility and low-end devices | Never on the app; only a GSAP campaign with explicit approval |
| **AOS** | Attribute-driven scroll reveals | **No.** We already have an IO hook with a smaller footprint | Never; use the existing `Reveal` |
| **Scrollytelling** | Cinematic React + GSAP stories | **No.** The homepage is a utility page, not a story | A separate campaign microsite, if ever |
| **MagicUI** | Copy-paste animated components | **Reference only.** Bento, marquee, shimmer, gradient text conflict with the ban list | Copy one accessible pattern after licence check; never install the set |
| **React Bits** | Large animated component collection | **Reference only.** High slop risk and bundle weight | Same as above |
| **Unizoy UI** | GSAP-powered templates/components | **Reference only.** Template aesthetics | Same as above |
| **Animate.css** | Keyframe utility classes | **No.** Our four effects are smaller as hand-written CSS | Never |
| **Lottie-web** | After Effects vector animations | **Optional.** Good for one branded “how it works” illustration | Lazy-loaded, static fallback, under ~150 kB JSON; approval required |
| **Three.js** | 3D/WebGL | **No at launch.** 150 kB+ and battery cost on a 2 GB phone | A car visualiser, only if a separate product decision funds it |

## What to use for the current four motions

| Motion | Implementation |
|---|---|
| Section reveal | CSS opacity/translate + `IntersectionObserver` |
| VIN result entrance | CSS keyframe keyed by VIN |
| Pricing hover/focus | CSS transition, 2px lift |
| Hero sample cross-fade | CSS opacity keyed by state |

No dependency. This is already in `.kiro/specs/web-motion`.

## How Kiro should propose a library

If a task cannot be done cleanly with CSS, Kiro must stop and answer:

```text
Proposed library: <name@version>
Why CSS is not enough: <one paragraph>
Gzipped delta: <measured or estimated>
Bundle/LCP impact: <number>
Reduced-motion behaviour: <how it is disabled>
Cleanup: <how listeners/timelines are destroyed>
Licence: <name>
Fallback: <what renders without JS or on low-end devices>
```

Do not install until the proposal is approved. A rejected proposal is not permission to
try a different library.

## Specific future candidates

- **Motion** for a shared-layout verdict card, if the app ever needs it.
- **AutoAnimate** for the Verdicts list, only if removal/addition visibly janks.
- **Lottie** for one “how the inspection works” animation, lazy-loaded with a static image.
- **GSAP + ScrollTrigger + Lenis** only on a separate campaign page with a storyboard and
  performance budget; never on the homepage.

Everything else stays out unless a future spec says otherwise.
