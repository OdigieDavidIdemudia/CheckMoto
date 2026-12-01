# Performance notes

Measured 1 Dec 2026 on the live site from Lagos-facing conditions.

## Baseline

| Path | Result |
|---|---|
| Page FCP warm | 0.7–1.2s |
| Page TTFB warm | 0.6–1.1s |
| `/api/vehicles` warm | ~0.5s |
| `/api/preview` warm | 0.6–0.9s |
| `/api/health` cold | **~21s** (Render Free spin-down) |
| Firebase auth iframe on public page | ~1.7s request |
| Initial JS | 159 kB first load |
| Gemini photo analysis | ~48s per photo |

## Changes

- Preview history and safety lookups run with `asyncio.gather`.
- Guests skip `/api/me`; no 401 on the public page.
- Firebase auth initialises immediately only when `checkmoto.authHint` is set (returning
  users). New visitors wait 2.5s so the auth iframe does not compete with first paint.
- Preconnect and DNS-prefetch to the API origin.
- `/api/vehicles` sends `Cache-Control: public, max-age=300, stale-while-revalidate=86400`.
- Preview sends `no-store`.
- Secondary screens (onboarding, sign-in, verdicts, settings, verdict) are dynamically
  imported, so the public page and VIN gate do not parse them up front.
- Removed `maximum-scale=1` so pinch zoom works.

After: guest FCP ~0.4–0.7s, no `/api/me`, no auth iframe in the first second.

## The cold start

Render Free spins down after ~15 minutes. The first request pays ~20 seconds. Code cannot
fix that. See `docs/keep-warm.md`:

- a free uptime monitor hitting `/health` every 10 minutes, or
- the Starter plan, which does not sleep.

`.github/workflows/keep-warm.yml` is a best-effort fallback; GitHub cron can be delayed.

## Not speed problems

- **Ofure** is the grading engine and already runs locally in TypeScript. The audio model
  is not integrated or field-validated; it may replace the slow Gemini audio call later.
- **FireSeal** is an integrity/compression lab tool. Media is compressed on device and
  deleted after the verdict. It does not affect page speed.

## Next, in order

1. Keep-warm monitor or Starter plan.
2. Split the checklist/evidence UI if the initial route grows past ~200 kB.
3. Stream or parallelise photo analysis, and show per-photo progress instead of a 48s wait.
4. Self-host font subsets only if the brand faces are required; today the app uses system
   fallbacks, which is faster.
