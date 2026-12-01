# CheckMoto design

Status: version 2.0.0, decided 2026-12-01.

This folder holds the rules for how CheckMoto looks and reads. The app is for everyday
car buyers, most on an Android phone, often at a car lot. It is not for developers.

## Files

| File | What it governs |
|---|---|
| `standard.json` | The product design standard v2: audience, banned patterns, phone layout, brand, components, consent wording, motion, accessibility and the audit checklist |
| `marketing-standard.json` | The public homepage and marketing copy rules (v1.1). Its banned-claims list still applies. |
| `legal_standard.json` | Privacy and terms wording rules. Review with counsel before publishing. |
| `publication-standard.json` | Rules for any future community or publication features. Not in use yet. |

When rules conflict, the order is: `standard.json` → `marketing-standard.json` →
`legal_standard.json` → `publication-standard.json`.

## Decisions

| Decision | Choice | Why |
|---|---|---|
| Direction | Minimalism with one accent (Signal Emerald) on Midnight Navy | Calm and trustworthy for a car purchase; less visual noise on a small screen |
| Audience | End buyers, not developers | Every buyer-facing screen is plain language; technical detail is removed |
| Default theme | Light, with a persisted dark toggle | Daylight at the car lot; dark mode for night use |
| Phone first | Designed and tested at 390px before desktop | Most users are on Android |
| Offline | Fonts and assets are cached; the app renders with no network | Works at the car lot with weak signal |
| Evidence display | Saved date and one check action; no hashes or IDs | Buyers need to know a verdict is unchanged, not how it is checked |

## What changed in v2

The v1 standard was a generic template with three style variants (neobrutalism,
claymorphism, minimalism). Only minimalism was used, and the template had no rules for
buyers, plain language or phones. v2 replaces it with rules drawn from these public
repositories:

- **AntiSlopUI** (Vanszs/AntiSlopUI): the banned-pattern filter, the pre-delivery audit
  format, 44px touch targets and a single motion range.
- **ui-ux-kit** (arham777/ui-ux-kit): routing by surface, depth instead of borders, and
  one design-system document.
- **anti-ai-design** (huyhoangnhh98/anti-ai-design): 100dvh instead of h-screen, grids
  that collapse under 640px, no hover-only actions, and utility-screen composition
  (stable reading rails, no overlapping cards).
- **clean-and-personal** (debgotwired/clean-and-personal): mobile-first layout, reduced
  motion and semantic structure.
- **Reference lists** (bradtraversy/design-resources-for-developers,
  hqasmei/awesome-design-resources, nicolesaidy/awesome-web-design,
  noahelhadedy/347-design-inspiration-sites): used to check patterns for verdict,
  checklist and onboarding flows. No rule is taken from a list entry directly.

Rules taken from these sources were adapted to this product. For example, the repos
allow glass effects and gradient accents; CheckMoto bans both because they hurt
legibility on a small screen outdoors.

## Known issues and status

| Issue | Status |
|---|---|
| Stepper label truncated to "Eviden…" on phones | Fixed: only the current step's label shows on phones |
| "Check for me" squeezed beside a wider button | Fixed: action row wraps |
| SHA-256 and internal keys shown to buyers | Fixed: hidden; verdict says "Unchanged since it was saved" |
| "₦0 offer" shown where there is no price benchmark | Fixed: shows "No price benchmark" |
| "engine_knock" and "dashboard_lights" in the A+ note | Fixed: plain names ("engine knock", "dashboard warning lights") |
| Next.js dev badge overlaps the bottom tabs | Development only; not in production builds |

## Checks before a change ships

1. Run the audit in `standard.json` section 9 on each changed screen.
2. Test at 360px, 390px and 1440px, in light and dark.
3. Run one Android emulator pass (VIN → checklist → evidence → verdict → check it's unchanged).

Browser and emulator results are recorded in `BUILD_READINESS.md`.
