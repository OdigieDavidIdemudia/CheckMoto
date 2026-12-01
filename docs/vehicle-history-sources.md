# Vehicle history: what to leverage, what to skip

Status: **research note, nothing implemented.** The goal is to decide what is worth
building before adding a title/lien/auction product.

## Short recommendation

| When | What | Why |
|---|---|---|
| **Now (free)** | Add NHTSA **Safety Ratings** to the VIN preview; link out to **NICB VINCheck** | **Done.** Ratings are US-only and not every year is rated; the UI omits the block when there is no rating |
| **Next (spike)** | Get a **VinAudit** trial key, pull 10 US-market VINs, measure price, latency and coverage | Self-serve, NMVTIS-approved, and it is the only way to know the real cost before pricing |
| **Later (paid add-on)** | Integrate one NMVTIS provider behind an entitlement, priced separately from the ₦2,000 verdict | A $3–$10 lookup cannot fit inside a ₦2,000 verdict |
| **Later (Europe)** | Vincario for EU-market VINs, only if tokunbo demand justifies it | Different coverage, different contract |
| **Never** | Scrape Copart, IAAI or auto.ria; copy AGPL code; show a stock image as the car; claim Nigerian history coverage | Terms of service, licensing, and honesty |

## What each repository actually gives us

| Repository | What it is | Leverage | Constraint |
|---|---|---|---|
| **haoran-wu/OpenCarDueDiligence** | FastAPI + Next.js, local-first US due-diligence toolkit (NJ/NY/CT), evidence-first reports | **Ideas**: evidence provenance (provider, page, locator, ID), "unknown stays unknown", PDF with evidence references, no background scraping, no seller judgements | **AGPL-3.0.** CheckMoto has no open-source licence, so we cannot copy code without relicensing the whole product. Read it, do not paste it |
| **romkravets/freecartop** | Ukrainian AI car assistant: VIN decode, Copart/IAAI checks, odometer red flags, trust score | **Ideas**: odometer-fraud framing, listing snapshot, one "trust" summary | No licence shown; scrapes marketplaces and auctions; Ukraine-specific. Do not copy or scrape |
| **api-evangelist/vinaudit** | Independent API profile of VinAudit: NMVTIS report, market value, ownership cost, **vehicle image**, specs | **Integration candidate**: the report and image APIs | It is documentation, not access. Requires a VinAudit key and contract terms |
| **michaelholst/vehicle-maintenance-tracker** | Not found (404 on 1 Dec 2026) | Nothing | Unavailable |
| **javedh-dev/tracktor** | MIT fleet maintenance dashboard, 1k+ stars | Post-purchase service tracking, if CheckMoto ever expands beyond pre-purchase | Out of scope now; fleet-shaped, not buyer-shaped |

The pattern worth stealing is not code. It is **evidence discipline**: every external fact
carries its provider, retrieval time and reference, and an empty result is never presented
as a clean car.

## Data sources

| Source | Coverage | Access | Cost | Fit |
|---|---|---|---|---|
| **NHTSA recalls/complaints** | US | Free JSON API | Free | **Already integrated** |
| **NHTSA Safety Ratings** | US, roughly 2011+ | Free JSON: model lookup → vehicle ID → ratings | Free | **Integrated** in the preview; omitted when not rated |
| **NICB VINCheck** | US theft and total-loss | Web form only; blocks bots (403) | Free | **Linked out** from the preview; no scraping |
| **VinAudit** | US, NMVTIS title brands, odometer, liens, market value, stock images | REST, API key, free trial | Flexible, quote-based | **Best first paid candidate** |
| **Vitu** | US, NMVTIS title/odometer/red flags | Contract/enterprise | Quote | Fallback if VinAudit coverage disappoints |
| **ClearVIN** | US, NMVTIS consumer reports | API/account | Per report | Consumer-facing alternative |
| **Vehicle Databases** | US, NMVTIS + salvage auction photos | REST | Per report | Auction photos are useful for tokunbo |
| **Auto.dev** | US VIN, salvage history, listings | REST | Per call | Listing/market data, not title |
| **Vincario** | Europe and international | REST | Per report | Add only for EU tokunbo |

None of these cover Nigerian registration, customs, or local accident records. A local-used
car may legitimately return nothing. The product must say “no US record found”, never
“clean”.

## The cost problem

The verdict sells for **₦2,000**. Paid history lookups are commonly several US dollars per
report. Bundling one into every verdict would lose money on every sale.

Two viable shapes:

1. **Separate add-on**: “US title and auction history — ₦X” once the provider cost is known.
   The free verdict stays ₦2,000; the buyer opts in only for a tokunbo car.
2. **Premium verdict**: a higher-priced verdict that includes history, priced after the
   provider quote. Do not guess the price before the trial.

Keep the 5-pack and 10-pack for verdicts only. History add-ons are per car and should not
consume verdict credits unless the economics are proven.

## Architecture, if we proceed

- `app/history_providers/` with a small interface: `supports(vin)`, `fetch(vin)`,
  `normalize(raw)`. One adapter per provider.
- Route by VIN origin: US VINs (WMI/plant country) to the US provider; EU VINs to Vincario;
  unknown origin shows “no provider covers this VIN”.
- Normalize to title brands, salvage/auction events, odometer readings, theft, liens.
- Cache the normalized result per VIN with a TTL. Store the raw payload only if the
  contract allows it.
- Keep the provider key server-side. The client never sees it.
- Entitlement on the inspection: `history_paid_at`, separate from the verdict unlock.
- Report PDF carries provider name, report id, retrieval time and the disclosure that a
  missing record is not proof of a clean history.
- Failure is explicit: timeout or provider error shows “could not check”, never a green
  result.
- Cost cap and per-user rate limit, like the VIN preview.

## Odometer fraud

Odometer analysis is only as good as the mileage events. NMVTIS title and inspection records
give dated readings; our own inspection adds one more. A rollback signal is a **possible
rollback**, not proof, and must be phrased that way. Do not scrape auction sites to fill
gaps.

## Phased plan

1. **Free enrichment (about a day).** Add Safety Ratings to the preview and a NICB link-out
   with the VIN copied. No new contract, no cost.
2. **Provider trial (about a day).** VinAudit trial key, 10 VINs from real tokunbo listings,
   record cost, latency, coverage and failure modes. Decide with numbers, not guesses.
3. **Paid add-on (only after step 2).** Adapter, entitlement, report section, PDF, price.
4. **Europe (optional).** Vincario if EU imports matter.
5. **Odometer feature (optional).** Build on provider mileage events plus inspection data.

## Decision needed

1. Is the first target **tokunbo (US/EU)** or **Nigerian-used**? Only the first has data.
2. What is the maximum provider cost per lookup that still leaves a margin at the planned
   add-on price?
3. Is the history a **separate add-on** or a **premium verdict**?
4. Do we accept a US-only disclosure for now, or wait until a European provider is added?
