# Design standard

Status: **version 3.1.1**, 7 December 2026. Portable: copy this folder into any new
project and it works unchanged.

This folder defines how a product is designed: the questions to ask first, the bans, the
responsive and accessibility floors, the review gates, and the rules for marketing, legal
and publication pages. It **does not contain a product's colours, copy, brand or legal
details**. Those live in `projects/<name>.json`.

## Use it in a new project

1. **Copy** this `design/` folder into the new repository.
2. **Ask the questions.** Open `DISCOVERY.md`, ask the user, and record every answer. This
   gate is blocking: no screen, component or token is built before it is complete.
3. **Write the profile.** Copy `projects/_template.json` to `projects/<name>.json` and fill
   in the answers, palette, type, CTA labels, proof policy, legal operator and overrides.
4. **Build** only what the profile and `standard.json` allow.
5. **Audit** with `standard.json` section 9. P0 failures block release.
6. **Review craft** for marketing or expressive surfaces (six axes, 26/30 minimum).

## The questions gate

`standard.json` → `0_discovery` is **BLOCKING**. The rule is simple: ask, record, confirm,
then build. Never infer an answer because a default looks plausible.

If the user says "you decide", offer two or three options with trade-offs and ask them to
pick. Record the pick and why. If an answer is unknown, it stays open and the build waits,
or the user accepts the risk as a recorded override.

This is not ceremony. The source repos converge on it:

- **genjutsu** proposes an interaction thesis for approval before code.
- **miqdad's anti-slop** requires a direction file before UI is shippable.
- **impeccable** begins with `shape`, `init` and `document`.
- **no-slop-design** classifies the business and register before layout.
- **taste-skill** classifies the client and plans screens before markup.

## Files

| File | Version | What it governs |
|---|---|---|
| `standard.json` | 3.1.1 | Process, discovery gate, registers, project theme, bans, responsive, brand requirements, components, trust content, motion, accessibility, audit, provenance |
| `DISCOVERY.md` | — | The question set and recording format. The working copy of the gate |
| `projects/_template.json` | 1.0.0 | Empty profile to copy |
| `projects/<name>.json` | 1.0.0 | A project's answers, tokens, voice, legal operator, overrides |
| `marketing-standard.json` | 3.0.1 | Public site structure, proof, CTA and marketing bans |
| `legal_standard.json` | 3.0.1 | Terms, privacy, cookies, consent. Draft until counsel review |
| `publication-standard.json` | 3.0.0 | Public write-ups. Inactive unless a project adds one |
| `mobile-standard.json` | 1.0.1 | Phone ergonomics, safe areas, forms, capture, offline, low-end performance, device matrix and M1-M15 audit |
| `deployment-standard.json` | 1.0.1 | Environments, secrets, hosting, API, database, headers, observability, release, rollback and D1-D16 audit |
| `SOURCES.md` | — | Every rule traced to a repository, with adopted and rejected lists |
| `README.md` | — | This file |

## Precedence

`standard.json` → `projects/<name>.json` → `marketing-standard.json` →
`legal_standard.json` → `publication-standard.json`.

`mobile-standard.json` and `deployment-standard.json` apply alongside `standard.json`
whenever the work touches a phone or a production deploy. They add requirements; they do
not relax anything in `standard.json`.

The standard's rules cannot be waived. The profile supplies values and may record an
override with a reason. A profile cannot mark a P0 audit item as passed without evidence.

## What is generic and what is not

| Generic (this folder) | Project profile (`projects/<name>.json`) |
|---|---|
| Process and discovery questions | The answers |
| Bans and floors | Palette, type, logo |
| Registers R1-R4 | Which register each surface uses |
| Project theme categories and clichés | The chosen category, tone, emotional job and avoid list |
| Component behaviour | CTA labels and voice |
| Audit and craft score | Overrides with reasons |
| Legal document structure | Operator, jurisdiction, processors |
| Publication structure | Author, subject, real examples |

## Reference repositories

Rules are drawn from AntiSlopUI, ui-ux-kit, anti-ai-design, clean-and-personal,
no-slop-design, taste-skill, genjutsu, miqdad's anti-slop, avoid-ai-design, impeccable,
Radix Primitives and React Aria/Spectrum. Four resource catalogues are marked reference-only.
`html5up/html5up` returned 404 on 1 Dec 2026 and contributes nothing.

Every adopted rule, rejected rule and the retrieval date is in `SOURCES.md`.

## What changed in 3.1.1

- **Loading is part of the design system.** Section 5 now requires a branded loader for an
  unknown wait or a skeleton that matches the final layout. A bare “Loading…” line fails.
- **One loading loop is allowed.** Section 7 and audit A16 now permit a single indeterminate
  loop while a result is pending; it must stop when the result renders and must be disabled by
  reduced motion.
- **Audit A20** checks that skeletons are hidden from assistive technology and the wait is
  announced once.
- **Marketing persuasion rules** were added to `marketing-standard.json`: ownership, real loss
  framing, a curiosity gap that never hides the price or a safety fact, real decoy pricing and
  consented social proof only.
- **Legal copy ships with the feature.** `legal_standard.json` and `deployment-standard.json`
  now require /privacy, /terms and in-app retention/deletion copy to be updated in the same
  change, with the Last updated date bumped. Audit D16 checks it.

## What changed in 3.1

- Added **project theme**: one primary category and an optional secondary, with tone,
  emotional job and an avoid list. Eight categories: beauty/fashion,
  security/infrastructure, productivity, finance/legal, commerce, care/education,
  culture/hospitality and industrial/automotive.
- The theme decides colour temperature, type, imagery, motion and copy before any token is
  picked. It is not a costume: each category carries a cliché list, and gender stereotypes
  are explicitly banned.
- Discovery now asks for the category, tone, emotional job and clichés to avoid.
- Profile validation fails without a recorded theme (audit A19).
- Added `mobile-standard.json` (M1-M15) and `deployment-standard.json` (D1-D15). Both are
  reusable and applied alongside `standard.json`.

## What changed in 3.0

- **Genericised.** Product colours, copy, legal operator and brand moved out of the
  standards into `projects/<name>.json`. CheckMoto is the first profile, not the standard.
- **Discovery is now a blocking gate**, with a full question set in `DISCOVERY.md` and an
  audit item A0. This comes from genjutsu, miqdad's anti-slop, impeccable and no-slop.
- **Registers R1-R4** replace the old one-size style. A utility screen and a hospitality
  site no longer share a default.
- **Interaction thesis** is required before motion or a persuasive flow.
- **Second-order defaults are banned** (cream/terracotta, acid green, reflex fonts, pulsing
  dots, tinted checks, stock section order), from avoid-ai-design.
- **Craft review** added: six axes, 1-5, 26/30 minimum for marketing and expressive
  surfaces, from no-slop-design.
- **Accessible primitives** required for overlays, menus and comboboxes (Radix or React Aria).
- **Legal and publication standards are now templates**, not another product's text.

## Checks

1. Discovery record complete, no open questions.
2. Audit in `standard.json` section 9 on every changed screen.
3. 320px, primary phone width and 1440px, light and dark.
4. Craft review for R2-R4 and marketing surfaces.
5. `mobile-standard.json` M1-M15 for any phone change.
6. `deployment-standard.json` D1-D16 before a production deploy.
7. Project-specific tests (labels, fixtures, Android flow) where the project has them.
8. `python tests/test_design_profiles.py` — fails a profile that skips discovery or has an
   unconfirmed "confirmed" status.
