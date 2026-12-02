# Kiro brief

Two specs are ready for Kiro. They are written to be small, reviewable and token-cheap.

## Read first

- `.kiro/steering/checkmoto.md` — project rules.
- `.kiro/specs/web-motion/*` — animation work.
- `.kiro/specs/launch-promo/*` — promo strip.

## Prompt for Kiro

```text
Read .kiro/steering/checkmoto.md, then implement .kiro/specs/web-motion only.
Follow requirements.md, design.md and tasks.md exactly. Do not add dependencies.
Do not touch files outside the three named in the design. Run
`cd web && npm exec tsc -- --noEmit` and `npm run build`, then report:
1. files changed, 2. build size before/after, 3. anything you could not verify.
Stop after the tasks; do not refactor anything else.
```

Then, in a second run:

```text
Implement .kiro/specs/launch-promo only. It is the free-first-verdict offer, not a counter
and not a discount. Follow requirements.md, design.md and tasks.md. Do not add a fake
number, countdown or carousel. Run the backend promo test, tsc and npm run build, then
report the real granted/remaining values from the test DB and anything you could not verify.
Stop after the tasks.
```

Then a third run:

```text
Implement .kiro/specs/verdict-paywall only. The server must redact unpaid verdicts; the UI
must never be the gate. Follow requirements.md, design.md and tasks.md. Use the existing
Paystack initialize/verify endpoints and redirect, no new SDK. Run test_paywall, test_promo,
test_api, tsc and npm run build, then test the mock checkout return end to end. Do not enable
the promo in Render. Stop after the tasks.
```

## Why this saves credits

- One spec per run. Kiro does not need to read the whole repo.
- Exact files and selectors are named, so it writes less and guesses less.
- The stop conditions prevent “while I was here” refactors.
- Acceptance commands are included, so verification happens in the same run.
- The promo spec forbids a fake number, so Kiro will not invent one to satisfy the copy.
- The animation library matrix (`docs/animation-libraries.md`) stops Kiro from installing
  GSAP/Motion/Lottie “to be safe”. A library needs a written proposal and approval.

## Review checklist

1. No new `package.json` entries.
2. No `transition: all`, no duration above 250ms.
3. `prefers-reduced-motion` disables every new transition.
4. If the observer is unsupported or fails, reveal fails open. A fully no-JS page is N/A for
   this client-rendered static export.
5. No hardcoded promo number; `grep -R "58" web/` is clean.
6. `tsc` and `npm run build` pass.
7. 390px and 1440px, light and dark, no horizontal scroll.
8. Banner does not shift the hero after load.

## After Kiro

- Run the build and one browser pass yourself.
- Commit the spec with the code so the decision is reviewable.
- Do not let Kiro deploy. Deployment stays manual.
