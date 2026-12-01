# CheckMoto design

Status: **version 2.1.0**, decided 1 December 2026.

This folder holds the rules for how CheckMoto looks, reads and behaves. The product is for
everyday car buyers in Nigeria, most on an Android phone, often at a car lot with weak
signal. It is not for developers, and nothing here assumes a technical reader.

## Files

| File | Version | What it governs |
|---|---|---|
| `standard.json` | 2.1.0 | The product standard: audience, banned patterns, phone layout, brand, components, consent, motion, accessibility, audit, provenance |
| `marketing-standard.json` | 2.0.0 | Public homepage and campaign pages: required order, proof rules, CTA rules, marketing-only bans |
| `legal_standard.json` | 2.0.0 | Terms, privacy, cookie notice and consent wording. Draft until counsel review |
| `publication-standard.json` | 2.0.0 | Any future public write-up. Not in use at launch |
| `SOURCES.md` | — | Which reference repository each rule came from, what was rejected and why, and the implementation status |
| `README.md` | — | This file: decisions, precedence, changelog |

When rules conflict, apply them in this order: `standard.json` → `marketing-standard.json`
→ `legal_standard.json` → `publication-standard.json`. The stricter rule wins.

## Where the rules come from

The standards are built from four skill repositories and four catalogues:

- **Vanszs/AntiSlopUI** — banned-pattern gates, motion table, contrast floors, audit format.
- **arham777/ui-ux-kit** — hard bans, countable limits (eyebrows, CTA intent, layout families), depth-before-borders.
- **huyhoangnhh98/anti-ai-design** — 100dvh, grid collapse under 640px, 44px targets, utility-screen composition.
- **debgotwired/clean-and-personal** — mobile-first, 320px floor, semantics, reduced motion.
- **bradtraversy/design-resources-for-developers, hqasmei/awesome-design-resources,
  nicolesaidy/awesome-web-design, noahelhadedy/347-design-inspiration-sites** — catalogues
  used for pattern comparison. No rule is attributed to them.

`SOURCES.md` maps every adopted rule to its source rule name and to the file that enforces
it, and lists the five overrides with reasons.

## Decisions

| Decision | Choice | Why |
|---|---|---|
| Direction | Minimalism with one accent (Signal Emerald) on Midnight Navy | Calm and trustworthy for a car purchase; less noise on a small screen |
| Audience | End buyers, not developers | Plain language on every buyer screen; technical detail is removed |
| Default theme | Light, with a persisted dark toggle | Daylight at the car lot; dark for night use |
| Phone first | Designed and tested at 390px, floor at 320px | Most users are on Android |
| Offline | Fonts and assets cached; the app renders with no network | Works at the car lot with weak signal |
| Evidence display | Saved date and one check action; no hashes or IDs | Buyers need to know a verdict is unchanged, not how it is checked |
| Card separation | Flat border, no shadow | A shadow washes out in daylight; documented override of ui-ux-kit's depth rule |
| Type | Space Grotesk / Inter / JetBrains Mono | Display face is not Inter; numbers use mono so naira amounts align |
| Minimum text | 16px body, 12px floor for any visible label | Readable without zoom on a 320px screen |

## What changed in 2.1

- Added `SOURCES.md`: every rule traced to a named rule in a reference repository, five
  overrides recorded, catalogue repos marked reference-only.
- Expanded the audit from 12 to 18 items: clipped text, semantic landmarks, one CTA label,
  proof labelling and reduced motion are now explicit checks.
- Raised every 10px and 11px text size to 12px in `globals.css` and in the components.
- Removed the dead `.receipt-hash` style left behind when the fingerprint was removed.
- Rewrote `legal_standard.json`: it still described AssetPulse, a security SaaS, with that
  company's address and email. It now describes CheckMoto, its processors and its
  media-deletion policy. Operator registration fields are marked unconfirmed.
- Rewrote `publication-standard.json`: it described AgentIde, a different product. It now
  scopes to CheckMoto write-ups and is explicitly not in use.
- Rewrote `marketing-standard.json`: it referenced missing standards
  (`personal-design-standard.json`) and a display serif the product does not use. It now
  inherits `standard.json` and matches the real homepage.

## What changed in 2.0

The v1 standard was a generic template with three style variants (neobrutalism,
claymorphism, minimalism). Only minimalism was used, and it had no rules for buyers, plain
language or phones. v2 replaced it with a product-specific standard.

## Known issues and status

| Issue | Status |
|---|---|
| Stepper label truncated to "Eviden…" on phones | Fixed: only the current step's label shows |
| "Check for me" squeezed beside a wider button | Fixed: action row wraps |
| SHA-256 and internal keys shown to buyers | Fixed: hidden; the verdict says "Unchanged since it was saved" |
| "₦0 offer" where there is no price benchmark | Fixed: shows "No price benchmark" |
| 10-11px utility text | Fixed: 12px floor |
| Header cramped at 320px | Fixed: status chip collapses to a dot under 380px |
| Legal standard named another company | Fixed in 2.1 |
| Publication standard described another product | Fixed in 2.1 |
| Next.js dev badge overlaps the bottom tabs | Development only; not in production builds |
| Full contrast sweep in both themes | Not yet measured |
| Keyboard-only pass | Not yet measured |

## Checks before a change ships

1. Run the audit in `standard.json` section 9 on each changed screen.
2. Test at 320px, 390px and 1440px, in light and dark.
3. Run `python tests/test_labels.py` and both grading fixture suites if copy or grading changed.
4. Run the Android flow: `python tests/android_flow.py`.

Results are recorded in `BUILD_READINESS.md` and `docs/ui-pass-2026-12-01.md`.
