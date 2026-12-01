# Discovery questions

**Ask these before any design or UI code.** This file is the working copy of
`standard.json` → `0_discovery`. The gate is blocking.

Rules:

1. Ask in batches, not one question at a time.
2. Every answer is recorded in `projects/<name>.json` → `discovery`, with the date.
3. If the user says "you decide", offer two or three options with trade-offs and ask them
   to pick. Record the pick and the reason.
4. If an answer is missing or vague, ask again. Do not infer it.
5. If a question does not apply, record `N/A` and why. A blank is not an answer.
6. A build without a completed record is a draft. It cannot ship.

---

## 1. Brief

- [ ] What is the product, in one sentence a stranger would understand?
- [ ] What problem does it remove for that person?
- [ ] What is the single most important action on the main screen?
- [ ] What does success look like, measurably?
- [ ] What is explicitly out of scope for this round?

## 2. Audience

- [ ] Who is the primary user: role, age range, technical comfort?
- [ ] What device and width do they use most?
- [ ] Where are they when they use it: desk, street, car lot, low light, weak signal?
- [ ] What language and reading level?
- [ ] Who is the secondary user, if any?

## 3. Surfaces, register and theme

- [ ] Which surfaces are in scope: marketing, app, admin, publication, legal?
- [ ] For each surface, which register fits: R1 utility, R2 composed, R3 expressive, R4 experimental?
- [ ] Which category does the product sit in: beauty/fashion, security/infrastructure, productivity, finance/legal, commerce, health/care/education, culture/hospitality, industrial/automotive?
- [ ] What tone does that audience expect: reassure, excite, explain, or get out of the way?
- [ ] What is the emotional job on the main screen?
- [ ] Which category clichés must we avoid (for example pink-washed beauty, matrix-green security, purple SaaS gradients)?
- [ ] Is there a second category that should influence type or colour, and which one wins?
- [ ] Is there a persuasive page? If so, what is its one signature interaction?
- [ ] Is there motion beyond hover and state feedback? If so, approve an interaction thesis before code.

## 4. Brand and assets

- [ ] What exists today: logo, colours, fonts, photography, illustrations, copy?
- [ ] Is there a brand guide or must the palette be derived from the subject?
- [ ] What must never be used: colours, fonts, imagery, competitor references?
- [ ] Is there a one-colour logo fallback and an app icon?
- [ ] Which fonts are licensed and can be self-hosted?

## 5. Content and proof

- [ ] What content is real today, and what is sample?
- [ ] What claims are regulated or legally sensitive?
- [ ] What proof exists (data, customers, metrics)? If none, what is omitted?
- [ ] What must be labelled "Sample" wherever it appears?
- [ ] What should the product say it cannot know?

## 6. Technical constraints

- [ ] Framework, language, hosting and database?
- [ ] Offline requirement? Which screens must work with no network?
- [ ] Integrations, auth providers, payment providers?
- [ ] Supported browsers and minimum viewport?
- [ ] Any performance budget or data cap?

## 7. Legal and data

- [ ] Which jurisdiction applies?
- [ ] What personal data is collected, and what is the retention rule per type?
- [ ] Which third-party processors are used?
- [ ] Is there a consent requirement, and which consents are separate?
- [ ] Who is the operator of record: legal name, address, contact?

## 8. Constraints and taste

- [ ] What do you dislike in existing products in this category?
- [ ] What must this not look like?
- [ ] Is there a reference you like, and what specifically do you like about it?
- [ ] Any deadline or scope ceiling that changes the plan?

---

## Recording format

Add to `projects/<name>.json`:

```json
"discovery": {
  "date": "YYYY-MM-DD",
  "confirmedBy": "name",
  "brief": "...",
  "audience": "...",
  "surfaces": [{ "name": "app", "register": "R1" }],
  "brandAssets": ["..."],
  "proof": "...",
  "constraints": ["..."],
  "legal": { "jurisdiction": "...", "operator": "..." },
  "outOfScope": ["..."],
  "open": []
}
```

`open` must be empty before build starts. If something is still unknown, it stays in
`open` and the build waits, or the user explicitly accepts the risk in `overrides`.
