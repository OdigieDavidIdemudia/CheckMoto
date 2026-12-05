# VIN community history — requirements

## Goal
Every shared CheckMoto inspection becomes part of a Nigerian history for that VIN. The next
buyer who enters the same VIN sees, for free, that the car was inspected before, what was
found and the mileage at the time, and their own inspection starts with those faults first.
This is the history a US report cannot give, and it costs CheckMoto nothing per lookup.

A past verdict is never sold as a substitute for a new one. The car may have changed, the
checklist answers are self-reported, and the fair offer depended on the earlier asking price.

## User stories
1. As a buyer, when I enter a VIN CheckMoto has seen, I see how many times it was inspected,
   when, where, the grade and the mileage, before I pay anything.
2. As a buyer, during my inspection I see what earlier buyers found on each check, so I look
   at those first.
3. As a buyer, I am warned when the mileage went down between inspections, or when earlier
   inspections disagree with each other.
4. As a contributor, I choose whether my inspections are shared, and I am rewarded when they
   help other buyers.
5. As the owner, I can see how many VINs have history and how often it is shown.

## Mileage
- The car step asks for the odometer reading: a number plus a unit (km or miles). Optional,
  but the field is shown with "Helps the next buyer spot a clocked car."
- Stored with the inspection. A reading is only compared with another in the same unit after
  conversion (1 mile = 1.609344 km).
- Reject obviously wrong values: below 0, above 2,000,000 km.

## "Seen before" summary (free)
Shown on the app's VIN step result and on the public landing VIN preview.
- Count of shared inspections for the VIN, newest first.
- For each, at most 5 shown: month and year, city, grade and score, mileage if recorded, and
  whether a critical fault was found.
- The public preview shows the count, the latest date, grade and mileage only; no fault list.
- Copy: "This car has been inspected with CheckMoto before. A past inspection may be out of
  date; run your own." Never "clean", never "verified history".
- When there is no shared inspection, show nothing. Do not show "0 inspections".

## Past findings inside the inspection (free)
- On each checklist item, if an earlier shared inspection marked it `fail` or `minor_wear`,
  show one line under the question: "Found before (Mar 2026): Faulty · answer only" or
  "· backed by audio / photo".
- On the car step, list the past findings in one short block: "Check these first".
- Past findings never change the new grade. The buyer answers every item themselves.

## Flags
- **Mileage went down**: a later inspection's mileage is more than 2% below an earlier one.
  Show "Mileage went down since an earlier inspection (61,000 km in Mar 2026, now 48,000 km).
  Possible rollback." in the summary and on the new verdict.
- **Inspections disagree**: an item was `fail` in one inspection and `pass` in a later one,
  with no media on the `pass`. Show "Earlier inspections disagree on: gearbox. Check it
  yourself."
- **Frequent inspector**: an account that inspected 5 or more different VINs in 30 days is
  labelled "frequent inspector (often a dealer)" on its rows. No name is shown.

## Sharing and reward
- Sharing stays governed by the existing `contribution` consent: opt-in, off by default,
  withdrawable; withdrawal hides that user's rows everywhere, as today.
- A contributor earns **1 verdict credit for every 3 distinct buyers** whose own saved
  inspection of the same VIN was shown their shared history.
- A "helped buyer" counts only when that buyer completes and saves their own inspection of the
  same VIN. Viewing alone does not count. A buyer cannot help themselves.
- Cap: 3 reward credits per contributor per calendar month.
- Settings shows "Your shared inspections helped N buyers" and credits earned. Real counts
  only.

## Privacy
- Never shown: names, emails, account IDs, photos, audio, notes, asking price, fair offer,
  seller script.
- City is shown only at city level, from the contributor's profile.
- The public preview is unauthenticated and rate limited as today.

## Out of scope
- US history integration (needs a paid provider; later).
- Selling a previous buyer's verdict.
- Price changes.

## Acceptance
- A shared inspection with mileage appears in the next buyer's summary for the same VIN, with
  date, city, grade and mileage.
- An unshared inspection never appears; withdrawing consent hides earlier rows.
- The public preview shows count, latest date, grade and mileage, and no findings.
- A past `fail` appears under the matching checklist item and does not change the new grade.
- A lower mileage on a later inspection raises the rollback flag; equal or higher does not.
- Conflicting `fail`/`pass` raises the disagreement flag.
- The third distinct helped buyer grants the contributor exactly one credit; the same buyer
  twice counts once; the monthly cap holds.
- No new dependency. Existing tests, `tsc` and `npm run build` pass.
