# Design sources and provenance

Every rule in `standard.json`, `marketing-standard.json`, `legal_standard.json` and
`publication-standard.json` comes from one of three places: a named rule in one of the
reference repositories below, a CheckMoto product decision, or an explicit override.
This file records which.

Retrieved: **1 Dec 2026**, from each repository's default branch (`README.md` and, where
present, `SKILL.md`). A repository changes; re-read the source before quoting a rule as
current.

---

## 1. Repositories

| ID | Repository | What it is | What we used it for |
|---|---|---|---|
| AS | [Vanszs/AntiSlopUI](https://github.com/Vanszs/AntiSlopUI) | Agent skill with deterministic anti-slop gates | Banned-pattern table, motion table, contrast floors, audit format |
| UX | [arham777/ui-ux-kit](https://github.com/arham777/ui-ux-kit) | Agent skill with a routed design workflow | Hard bans, countable limits, depth-before-borders, documentation rule |
| AAD | [huyhoangnhh98/anti-ai-design](https://github.com/huyhoangnhh98/anti-ai-design) | Agent skill for cross-platform UI | Responsive rules, utility-screen composition, interaction states |
| CP | [debgotwired/clean-and-personal](https://github.com/debgotwired/clean-and-personal) | Site builder with a published QA checklist | Mobile-first, 320px floor, semantics, reduced motion |
| REF-1 | [bradtraversy/design-resources-for-developers](https://github.com/bradtraversy/design-resources-for-developers) | Resource catalogue | Asset-sourcing checklist only |
| REF-2 | [hqasmei/awesome-design-resources](https://github.com/hqasmei/awesome-design-resources) | Resource catalogue | Pattern comparison only |
| REF-3 | [nicolesaidy/awesome-web-design](https://github.com/nicolesaidy/awesome-web-design) | Resource catalogue | Pattern comparison only |
| REF-4 | [noahelhadedy/347-design-inspiration-sites](https://github.com/noahelhadedy/347-design-inspiration-sites) | Gallery index | Composition comparison only |

The last four are lists, not standards. Nothing in the design files is attributed to them,
and nothing should be. They were used to check that the verdict, checklist and onboarding
patterns read as current, not to derive rules.

---

## 2. Rules adopted, with the source rule name

### AntiSlopUI (AS)

| Rule adopted | Source rule | Where it lives |
|---|---|---|
| No gradient text or gradient headlines | H2 / T2 | `standard.json` 2_bans.visual |
| No purple/indigo accent, no blue-cyan gradient | C1, C2 | `standard.json` 2_bans.visual |
| Body text 4.5:1, large/UI 3:1 | C7 | `standard.json` 8_accessibility, audit A7 |
| No repeated identical three-column grid | K1 | `standard.json` 2_bans.visual, audit A18 |
| No `hover:scale-*` | K3 | `standard.json` 2_bans.visual |
| No emoji as functional icons | I1 | `standard.json` 2_bans.visual |
| Pills only when semantic | B3 | `standard.json` 5_components |
| `prefers-reduced-motion` is P0 | MO10 | `standard.json` 7_motion, audit A8 |
| Hover 100-150ms, enter/exit 150-250ms, route ≤300ms | Motion table | `standard.json` 7_motion |
| Report the audit as PASS/FAIL/N-A/UNVERIFIED with evidence | Pre-Delivery Audit | `standard.json` 9_audit |
| Unknown proof is omitted, not invented | Copy axis | `standard.json` 1_audience, audit A13 |

### ui-ux-kit (UX)

| Rule adopted | Source rule | Where it lives |
|---|---|---|
| No low-contrast text, no body text under 16px | Hard bans | `standard.json` 3_responsive, 8_accessibility |
| One icon family; no mixed sets | Hard bans | `standard.json` 2_bans.visual |
| No nested elevated surfaces | Hard bans | `standard.json` 2_bans.visual, 5_components.card |
| No static controls; every control has states | Hard bans | `standard.json` 5_components.button |
| No clipped or truncated text at any breakpoint | Hard bans | `standard.json` 2_bans.code, audit A6 |
| Eyebrows capped at one per three sections | Countable limits | `marketing-standard.json` |
| One CTA label per intent; one primary CTA style | Countable limits | `marketing-standard.json` cta_rules, audit A12 |
| At least three layout families on a long page | Countable limits | `marketing-standard.json`, audit A18 |
| No fake-precise numbers or filler names | Countable limits | `standard.json` 1_audience |
| Separate surfaces by depth, borders are not the default | Depth first | `standard.json` 5_components.card `override` |
| Document the system in one place | Step 5 | This folder |

### anti-ai-design (AAD)

| Rule adopted | Source rule | Where it lives |
|---|---|---|
| Ban `h-screen`; use `min-h-[100dvh]` | Responsive rules | `standard.json` 2_bans.code, 3_responsive |
| No flex percentage maths for layout | Responsive rules | `standard.json` 2_bans.code |
| Grids collapse to one column under 640px | Responsive rules | `standard.json` 3_responsive |
| No hover-only actions on mobile | Responsive rules | `standard.json` 2_bans.code |
| 44x44px touch targets | Responsive rules | `standard.json` 8_accessibility, audit A4 |
| `clamp()` fluid type | Responsive rules | `standard.json` 3_responsive |
| Utility screens stay in normal flow; no overlapping content cards | Utility Screen Composition | `standard.json` 5_components, marketing layout |
| List transition properties; never `transition: all` | Banned patterns | `standard.json` 2_bans.code |
| No shadow blur above 20px | Banned patterns | `standard.json` 2_bans.visual |
| No placeholder or stock imagery | Banned patterns | `standard.json` 2_bans.visual, marketing-standard |

### clean-and-personal (CP)

| Rule adopted | Source rule | Where it lives |
|---|---|---|
| Mobile-first, test 375/768/1280 | SKILL.md guidelines | `standard.json` 3_responsive |
| 320px floor, no horizontal scroll | QA checklist | `standard.json` 3_responsive, audit A3 |
| Text readable without zoom | QA checklist | `standard.json` 3_responsive |
| 44x44px targets on mobile | QA checklist | `standard.json` 8_accessibility |
| Semantic HTML, ARIA landmarks, focus states | SKILL.md guidelines | `standard.json` 8_accessibility, audit A9 |
| `prefers-reduced-motion` | SKILL.md guidelines | `standard.json` 7_motion |

---

## 3. Rules rejected or overridden

| Source rule | Decision | Reason |
|---|---|---|
| AAD allows aurora/mesh gradients and glass cards as "premium" | Rejected | Illegible on a phone in daylight; conflicts with the navy/emerald brand and AS C2 |
| AAD requires a "surprise" element on every landing page | Rejected | The sample verdict is the designed moment; extra motion competes with the CTA |
| UX discourages borders as the default elevation device | Overridden, documented | Flat bordered cards read better outdoors than shadows; UX exempts dense data UIs, and this is a utility screen |
| AS T1 discourages Inter for display and body | Overridden, documented | Space Grotesk is the display face; Inter is body only. The pairing is chosen, not reflexive |
| Marketing templates put a display serif in the hero | Rejected | The brand is technical-mono; a serif reads as a generic SaaS template |
| Optional stats and social proof as default sections | Rejected | CheckMoto has no real customer proof yet; omission is honest |
| Publication standard: numbered margin numerals, hard offset shadows | Rejected | That was another product's identity; CheckMoto has one type system |

Overrides are also listed in `standard.json` → `10_provenance.rejected`, so a machine
reading the standard sees them without opening this file.

---

## 4. CheckMoto rules that come from the product, not a repo

- No hash, receipt ID, internal key or model name on a buyer screen.
- "No records found" must be followed by "this is not a clean bill of health".
- "No price benchmark" must never render as "₦0".
- Media is deleted when the verdict is saved; only hashes remain.
- The four critical-fault checks need two independent signals before A+.
- Offline queue, guest demo and sample verdict labelling.
- The grade, the fair offer and the next step come before detail.

---

## 5. Implementation status

Checked against the code on 1 Dec 2026.

| Rule | Status | Evidence |
|---|---|---|
| 12px minimum visible text | Fixed this pass | `globals.css` no longer contains 10px or 11px sizes; `text-[10px]`/`text-[11px]` classes replaced with `text-xs` |
| Phone stepper shows only the active label | Implemented | `globals.css`, verified at 360/390px |
| Action rows wrap, labels stay on one line | Implemented | `globals.css` `.action-row` |
| No hash on the verdict | Implemented | `VerdictScreen.tsx`, browser and Android checks |
| No internal keys in copy | Implemented | `web/lib/labels.ts` + `app/service.py`, `tests/test_labels.py` |
| 44px touch targets | Implemented | `.btn` min-height; measured on phone |
| No `transition: all`, no `h-screen` | Verified absent | `grep` over `web/` |
| Reduced motion | Implemented | `globals.css` media query |
| Sidebar at 1024px, tabs on phone | Implemented | verified at 390 and 1440px |
| Sample verdict labelled | Implemented | homepage sample card says "Sample only" |
| 320px header fits | Fixed this pass | status chip collapses to a dot under 380px; header gap measured at 8px |
| Design standards carry provenance | Done this pass | `SOURCES.md` plus `provenance` in each JSON |
| Legal standard matches CheckMoto | Fixed this pass | `legal_standard.json` v2 replaced AssetPulse placeholder |
| Publication standard matches CheckMoto | Fixed this pass | `publication-standard.json` v2 replaced AgentIde placeholder |

Not yet measured: full contrast sweep of every muted pairing in both themes, and a
keyboard-only pass. Both are listed in `docs/ui-pass-2026-12-01.md`.

---

## 6. How to refresh

1. Re-read each `SKILL.md` or `README.md` at the default branch.
2. If a source rule changed, update the rule in the table above and the matching entry in
   `standard.json` → `10_provenance`.
3. If a rule is dropped, remove it from the standard and note why.
4. Re-run the audit in `standard.json` section 9 on the screens the rule affects.
