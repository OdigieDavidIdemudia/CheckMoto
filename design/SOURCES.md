# Design sources and provenance

Every rule in this folder comes from one of three places: a named rule in a reference
repository, a project brief recorded in `projects/<name>.json`, or an explicit override
with a reason. This file records which.

Retrieved **1 December 2026** from each repository's default branch (`README.md` and,
where present, `SKILL.md`). Repositories change; re-read the source before quoting a rule
as current.

---

## 1. Sources

| ID | Repository | Type | What it contributes |
|---|---|---|---|
| AS | [Vanszs/AntiSlopUI](https://github.com/Vanszs/AntiSlopUI) | agent skill | Banned-pattern gates, motion table, contrast floors, audit format |
| UX | [arham777/ui-ux-kit](https://github.com/arham777/ui-ux-kit) | agent skill | Hard bans, countable limits, depth-before-borders, direction document |
| AAD | [huyhoangnhh98/anti-ai-design](https://github.com/huyhoangnhh98/anti-ai-design) | agent skill | Responsive rules, utility-screen composition, interaction states |
| CP | [debgotwired/clean-and-personal](https://github.com/debgotwired/clean-and-personal) | builder + QA checklist | Mobile-first, 320px floor, semantics, reduced motion |
| NS | [agshinrajabov/no-slop-design](https://github.com/agshinrajabov/no-slop-design) | agent skill + linter | Register R1-R4, interaction depth, six-axis score, over-correction ban |
| TS | [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) | agent skill | Classify the business, plan screens before markup, real product imagery |
| GJ | [AThevon/genjutsu](https://github.com/AThevon/genjutsu) | agent skills | Interaction thesis approved before code, motion and design-system gates |
| MS | [miqdadbadjuber/anti-slop](https://github.com/miqdadbadjuber/anti-slop) | agent skill | Direction file mandatory before ship; UI/copy/code rule split |
| AV | [funboy322/avoid-ai-design](https://github.com/funboy322/avoid-ai-design) | agent skill + scanner | Second-order defaults, 81-tell catalogue, React/Tailwind fixes |
| IM | [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | agent tooling | shape/init/document, critique/audit, polish/harden, empty states |
| RD | [radix-ui/primitives](https://github.com/radix-ui/primitives) | component library | Accessible dialog, menu, tabs and focus behaviour |
| RS | [adobe/react-spectrum](https://github.com/adobe/react-spectrum) | component libraries | React Aria accessibility model, adaptive components |
| REF-1 | [bradtraversy/design-resources-for-developers](https://github.com/bradtraversy/design-resources-for-developers) | catalogue | Asset sourcing only |
| REF-2 | [hqasmei/awesome-design-resources](https://github.com/hqasmei/awesome-design-resources) | catalogue | Pattern comparison only |
| REF-3 | [nicolesaidy/awesome-web-design](https://github.com/nicolesaidy/awesome-web-design) | catalogue | Pattern comparison only |
| REF-4 | [noahelhadedy/347-design-inspiration-sites](https://github.com/noahelhadedy/347-design-inspiration-sites) | catalogue | Composition comparison only |

Unavailable: **html5up/html5up** returned 404 from the GitHub API on 1 Dec 2026. No rules
are attributed to it. If it reappears, re-read it before adding anything.

---

## 2. Rules adopted, by source

### AntiSlopUI (AS)

| Rule | Source rule | Lives in |
|---|---|---|
| No gradient text or headlines | H2 / T2 | `standard.json` 2_bans |
| No purple/indigo accent, no blue-cyan gradient | C1, C2 | `standard.json` 2_bans |
| 4.5:1 body, 3:1 large/UI | C7 | `standard.json` 8_accessibility, audit A8 |
| No repeated identical three-column grid | K1 | `standard.json` 2_bans, audit A17 |
| No hover scaling | K3 | `standard.json` 2_bans |
| No emoji icons | I1 | `standard.json` 2_bans |
| Pills only for status | B3 | `standard.json` 5_components |
| Reduced motion is P0 | MO10 | `standard.json` 7_motion, audit A9 |
| Hover 100-150ms, enter/exit 150-250ms, route ≤300ms | Motion table | `standard.json` 7_motion |
| PASS/FAIL/N-A/UNVERIFIED audit with evidence | Pre-Delivery Audit | `standard.json` 9_review_and_audit |
| Unknown proof omitted | Copy axis | `standard.json` 6_content_and_trust |

### ui-ux-kit (UX)

| Rule | Source rule | Lives in |
|---|---|---|
| No sub-16px body, no low contrast | Hard bans | `standard.json` 3_responsive, 8_accessibility |
| One icon family | Hard bans | `standard.json` 2_bans |
| No nested surfaces | Hard bans | `standard.json` 2_bans, 5_components |
| No static controls; states required | Hard bans | `standard.json` 5_components |
| No clipped or truncated text | Hard bans | `standard.json` 2_bans, audit A7 |
| Eyebrow cap, one CTA intent, one primary style | Countable limits | `marketing-standard.json` |
| At least three layout families | Countable limits | `marketing-standard.json`, audit A17 |
| No fake numbers | Countable limits | `standard.json` 6_content_and_trust |
| Separate by depth, borders are not the default | Depth first | `standard.json` 5_components, override in profile |
| Document the direction in one file | Step 5 | `standard.json` 1_audience_and_register.directionFile |

### anti-ai-design (AAD)

| Rule | Source rule | Lives in |
|---|---|---|
| `100dvh`, no `h-screen` | Responsive rules | `standard.json` 2_bans, 3_responsive |
| No flex percentage layout maths | Responsive rules | `standard.json` 2_bans |
| Grid collapse under 640px | Responsive rules | `standard.json` 3_responsive |
| No hover-only actions | Responsive rules | `standard.json` 2_bans |
| 44x44 targets | Responsive rules | `standard.json` 8_accessibility, audit A5 |
| `clamp()` type | Responsive rules | `standard.json` 3_responsive |
| Utility screens in normal flow | Utility Composition | `standard.json` 1_audience_and_register, 5_components |
| No `transition: all` | Banned patterns | `standard.json` 2_bans |
| No shadow blur above 20px | Banned patterns | `standard.json` 2_bans |
| No placeholder or stock imagery | Banned patterns | `standard.json` 2_bans |

### clean-and-personal (CP)

| Rule | Source rule | Lives in |
|---|---|---|
| Mobile-first; test 375/768/1280 plus 320 floor | SKILL.md, QA checklist | `standard.json` 3_responsive |
| No horizontal scroll at any width | QA checklist | `standard.json` 3_responsive, audit A4 |
| Readable without zoom | QA checklist | `standard.json` 3_responsive |
| Semantic HTML, landmarks, focus states | SKILL.md | `standard.json` 8_accessibility, audit A10 |
| `prefers-reduced-motion` | SKILL.md | `standard.json` 7_motion |

### no-slop-design (NS)

| Rule | Source rule | Lives in |
|---|---|---|
| Four registers: utility, composed, expressive, experimental | "The two axes" | `standard.json` 1_audience_and_register |
| Every persuasive page ships one signature interaction | "Interaction depth" | `standard.json` 1_audience_and_register |
| Ban over-corrections: text-only pages, label-value walls | "What it refuses" | `standard.json` 2_bans.overCorrections |
| Six-axis craft score, 1-5 each | "How it judges quality" | `standard.json` 9_review_and_audit.craftReview |
| A+ means every axis ≥4 and total ≥26 | "How it judges quality" | same |
| ~100 tells, 64 checked mechanically | "What it refuses" | `standard.json` 2_bans, source name only |
| Industry/category tone classification | "ten-industry test" | `standard.json` 1_audience_and_register.projectTheme, audit A19 |

### taste-skill (TS)

| Rule | Source rule | Lives in |
|---|---|---|
| Classify the business before choosing a direction | "How 2.5 works" | `0_discovery` brief, audience and theme |
| Plan screens before markup | same | `0_discovery`, marketing process |
| Show real product UI or real photographs, not filler | same | `2_bans`, `6_content_and_trust` |
| Run the checker before handover | same | `9_review_and_audit` |

### genjutsu (GJ)

| Rule | Source rule | Lives in |
|---|---|---|
| Approve an interaction thesis before code | "How it works" | `standard.json` 1_audience_and_register.interactionThesis, audit A1 |
| Motion and visual identity are gates, not afterthoughts | same | `7_motion`, audit A1 |
| Catalogue the defaults a model reaches for | Tells field guide | `2_bans.secondOrderDefaults` |

### miqdad anti-slop (MS)

| Rule | Source rule | Lives in |
|---|---|---|
| A direction file is mandatory before UI ships | "UI" section | `1_audience_and_register.directionFile`, audit A0/A1 |
| Remove slop and add direction; neither alone is the answer | "UI" before/after | `0_discovery`, `2_bans.overCorrections` |
| Audit UI, copy, accessibility, mobile and code | section headings | `9_review_and_audit` |
| Empty, loading and error states are part of done | rules | audit A15, `5_components.feedback` |

### avoid-ai-design (AV)

| Rule | Source rule | Lives in |
|---|---|---|
| Ban second-order defaults: cream/terracotta, acid green, emerald by reflex | "What it catches" | `standard.json` 2_bans.secondOrderDefaults |
| Ban reflex fonts: Inter, Geist, Space Grotesk, Instrument Serif, Fraunces | same | same; profile may fix with a reason |
| Ban decorative 01/02/03, fake window dots, accented headline word | same | same |
| Ban stock section order and four-column footer by reflex | same | same, `marketing-standard.json` |
| Ban pulsing dots, checks in tinted circles, rounded-2xl shadow-lg everywhere | same | same |
| Scan the code before shipping | "Scan in one command" | `9_review_and_audit` |

### impeccable (IM)

| Rule | Source rule | Lives in |
|---|---|---|
| Shape the UX before code | 24 commands | `0_discovery`, `1_audience_and_register` |
| A direction document exists and is maintained | `init`, `document` | `directionFile` |
| Scored critique plus technical audit before ship | `critique`, `audit` | `9_review_and_audit` |
| Harden edge cases, overflow, i18n | `harden` | audit A7, A15, `3_responsive` |
| Design empty and first-run states | `onboard` | `5_components.feedback`, audit A15 |

### Radix Primitives (RD) and React Aria / Spectrum (RS)

| Rule | Source rule | Lives in |
|---|---|---|
| Use accessible primitives for dialogs, menus, tabs, comboboxes | library scope | `standard.json` 2_bans.code, 5_components.behavior |
| Focus trap, Escape to close, return focus | Radix behaviour | audit A11 |
| Do not hand-roll focus management | same | same |
| Adaptive, accessible component patterns | React Aria | `5_components`, audit A10 |

---

## 3. Rules rejected or overridden

| Source rule | Decision | Reason |
|---|---|---|
| AAD allows aurora/mesh gradients and glass as premium | Rejected | Illegible outdoors; conflicts with AS C2 |
| AAD requires a surprise element on every landing page | Rejected | The signature interaction is the moment; extra motion competes |
| UX discourages borders as the default elevation device | Overridable per profile | Flat borders read better in daylight; UX exempts dense data UIs |
| AS T1 discourages Inter for display and body | Overridable per profile | A profile may fix a display face with a reason |
| AV bans emerald and Space Grotesk outright | Narrowed to "by reflex" | Hue is a brand decision; the ban targets defaulting, not the colour |
| NS/TS prescribe specific registers, palettes and layouts | Rejected | Only the process is portable; values come from the brief |
| GJ requires a motion proof render for every page | Conditional | Required only when motion is in the interaction thesis |
| IM's 24 commands as literal dependencies | Rejected | The gates are adopted; the tool names are not |
| HTML5 UP templates as a visual source | Not adopted | `html5up/html5up` returned 404; nothing verifiable |

---

## 4. Project profiles

The standards contain no product values. Each project records its own in
`projects/<name>.json`:

- `discovery` — the answers from `DISCOVERY.md`, with date and confirmer.
- `brand` — palette with rationale, type pairing, logo, radius, separation choice.
- `voice` — language, reading level, banned words, CTA labels.
- `content` — proof policy, sample label, absence wording, retention.
- `overrides` — any exception to a standard rule, with a reason.
- `decisions` — dated choices worth remembering.

CheckMoto's profile is `projects/checkmoto.json`. It is an example, not part of the
standard.

---

## 5. Implementation status (CheckMoto profile)

Checked against the app on 1 Dec 2026.

| Rule | Status | Evidence |
|---|---|---|
| Discovery recorded | Retrospective | `projects/checkmoto.json`; three legal fields remain open |
| 12px minimum text | Implemented | `globals.css` has no 10px or 11px sizes |
| No hash or internal key on a verdict | Implemented | `VerdictScreen.tsx`, `web/lib/labels.ts` |
| 44px targets | Implemented | `.btn` min-height; measured on phone |
| No clipped text at 320px | Implemented | stepper shows active label only; header chip collapses |
| Reduced motion | Implemented | `globals.css` media query |
| Accessible primitives | N/A | no dialog, menu or combobox yet; if added, use Radix |
| Contrast sweep | PASS | homepage, verdicts and app in both themes; 0 failures |
| Keyboard pass | PASS | focus ring 2px on every stop; no trap found |
| Touch targets | PASS | icon buttons 44px, tabs 48px, inputs and buttons 44px |
| Craft review | 26/30 | homepage R2: idea 5, memorability 4, imagery 4, type 4, completeness 5, interaction 4 |
| Legal placeholders complete | Open | operator registration details unconfirmed |

Not yet measured: a screen-reader pass (VoiceOver or TalkBack) and a real-device camera/mic test.
