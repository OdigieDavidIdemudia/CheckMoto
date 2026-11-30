# CheckMoto Design Decisions

**Master design system:** `C:\Users\DELL\OneDrive\Documents\Projects\NPM\design\`
**Repo copy (authoritative for this project):** `design/standard.json`
**Brand source:** `Logo design/logo and text spec.txt` and `Logo design/image_804c7366.jpg`
**Decided:** 2026-11-07 (updated 2026-11-28 to the logo palette)

## Chosen direction

| Decision | Choice |
|---|---|
| Style variant | **Minimalism** (flat, no gradients, no decorative texture) |
| Default mode | **Light** |
| Dark mode | Implemented via `prefers-color-scheme` **and** a persisted toggle |
| Typography pairing | **Technical mono**: Space Grotesk / Inter / JetBrains Mono |
| Brand primary | **Midnight Navy `#0B192C`** |
| Brand accent | **Signal Emerald `#10B981`** (fills and icons only; text uses `#047857` on light) |
| Brand white | `#FFFFFF` |
| Heading font | `"Space Grotesk", "Segoe UI", ui-sans-serif, system-ui, sans-serif` |
| Body font | `"Inter", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif` |
| Mono font | `"JetBrains Mono", "SFMono-Regular", Consolas, monospace` |

## Core tokens

| Token | Light | Dark | Notes |
|---|---|---|---|
| `--bg` | `#F5F7FA` | `#0B192C` | Dark page is the brand navy |
| `--surface` | `#FFFFFF` | `#132338` | Cards, sheets |
| `--surface-muted` | `#EEF2F6` | `#1B2D45` | Inputs, table stripes |
| `--ink` | `#0B192C` | `#FFFFFF` | Primary text |
| `--muted` | `#4B5563` | `#A7B4C4` | Secondary text (both pass WCAG AA on their surface) |
| `--border` | `#CBD5E1` | `#2A3B52` | 1px structural lines |
| `--accent` | `#10B981` | `#10B981` | Button fill, brand mark, focus ring, one key numeral |
| `--accent-ink` | `#0B192C` | `#0B192C` | Text on accent fill (about 6.6:1 contrast) |
| `--link` | `#047857` | `#34D399` | Links and accent text (`#10B981` alone fails AA on white) |
| `--blocker` | `#B91C1C` | `#F87171` | Grade F, dealbreakers |
| `--warning` | `#B45309` | `#FBBF24` | Price overpriced, minor wear |
| `--info` | `#4B5563` | `#A7B4C4` | Neutral notes |
| `--ready` | `#047857` | `#34D399` | Grades A and above, passes |

Spacing follows the standard's 4px base: `4, 8, 12, 16, 24, 32, 48, 64, 96`.
Radius is `8px` for cards and inputs, `999px` for chips and grade badges.
Focus ring is `2px` solid `--accent` with `2px` offset.

## Grade colour mapping

| Grade | Token | Label shown with colour |
|---|---|---|
| A+ to A- | `--ready` | Always show the grade letter and verdict text |
| B+ to B- | `--ink` | Grade letter and verdict text |
| C+ to C | `--warning` | Grade letter and verdict text |
| D | `--warning` | Grade letter and verdict text |
| F, dealbreaker | `--blocker` | Grade letter, "Critical Dealbreaker Detected" or "Bad / Walk Away" |

Colour is never the only signal. Every grade shows its letter and verdict text.

## Discipline

- `1px` structural borders using `--border`. No hard offset shadows.
- Accent is limited to the primary action, focus rings, the brand mark, links, and one key numeral (the grade or fair offer price). It is never a large background fill except the primary button.
- Status and verdict always pair colour with a text label.
- No background textures, dot grids, sticker tags, or decorative gradients.
- Motion is limited to `150ms–220ms`, standard easing, and only for state confirmation.
- Each interactive element has visible focus, hover, and active states.

## Offline font policy

The standard's Google Fonts load is not used at runtime. The app must work with zero connectivity at the car lot, so the font stacks prefer locally installed Space Grotesk, Inter, and JetBrains Mono, then fall back to system sans/mono. This is a deliberate, documented deviation required by the offline-first product constraint. Fonts that must be available offline are cached by the service worker.

## Brand assets

| Asset | Path | Use |
|---|---|---|
| Mark (shield, car, check, pulse) | `web/public/logo-mark.svg` | Header, PWA icon, favicon |
| Original lockup | `web/public/brand/checkmoto-logo.jpg` | About page, marketing, press |
| Wordmark | `.wordmark` class | "Check" in ink, "Moto" in `--logo-accent` |

The mark is redrawn as SVG from `Logo design/image_804c7366.jpg`, so it stays crisp at
36–40 px and carries no background. The wordmark uses Space Grotesk where installed,
then the system sans, per the offline font policy.

## Consent pattern

Consent is part of the interface, not a checkbox buried in settings:

- Audio and photo are separate, optional, and off by default.
- A plain-language card states purpose, storage, retention, and the right to skip.
- The browser permission prompt only appears after in-app consent.
- The consent version and timestamp are stored locally and sent with the inspection.

## Inspection flow

The checklist is a **focus mode**, one question per screen with four labelled options,
a segmented progress bar, and automatic advance. The earlier single-page list read as a
survey and was replaced.

## Screens in scope

- Onboarding: persona selector (beginner, everyday driver, enthusiast).
- Checklist runner: Yes/No/Unsure for beginners; Optimal/Minor Wear/Faulty for enthusiasts.
- Capture: 15-second engine audio and dashboard photo.
- Result: grade badge, verdict, repair total, fair offer price, and negotiation script.
- Audit history: list of past inspections.

Admin console, role management, login lockout, and HTML export are **not in scope** for the MVP. The earlier `admin-standard.json` and HTML report guidance do not apply.

## Files not related to CheckMoto

The following files in `design/` were copied from other projects and are not used here. They should be archived or deleted before the first build:

- `linkpass-onprem-deployment.json` (LinkPass, SyncGlide)
- `onprem-deployment-standard.json`
- `Generic_OnPrem_Deployment_Standard_Template.json`
- `deployment-standard.json`
- `admin-standard.json` (console guidance, not applicable)
- `legal_standard.json`, `marketing-standard.json`, `publication-standard.json` (review before use)
