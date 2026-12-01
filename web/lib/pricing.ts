// Launch pricing for paid verdicts. One payment, no subscription.
// The API must own these values at checkout; keep this file in sync with docs/payments.md.

export interface VerdictPackage {
  id: "single" | "five" | "ten";
  name: string;
  verdicts: number;
  priceNgn: number;
  perVerdictNgn: number;
  savingNgn: number;
  discountLabel: string | null;
  bestValue: boolean;
  note: string;
}

export const SINGLE_VERDICT_NGN = 2_000;

export const VERDICT_PACKAGES: VerdictPackage[] = [
  {
    id: "single",
    name: "One verdict",
    verdicts: 1,
    priceNgn: 2_000,
    perVerdictNgn: 2_000,
    savingNgn: 0,
    discountLabel: null,
    bestValue: false,
    note: "For the car you are looking at today.",
  },
  {
    id: "five",
    name: "Five verdicts",
    verdicts: 5,
    priceNgn: 7_000,
    perVerdictNgn: 1_400,
    savingNgn: 3_000,
    discountLabel: "30% off",
    bestValue: true,
    note: "Best value per verdict. For comparing a shortlist.",
  },
  {
    id: "ten",
    name: "Ten verdicts",
    verdicts: 10,
    priceNgn: 16_000,
    perVerdictNgn: 1_600,
    savingNgn: 4_000,
    discountLabel: "20% off",
    bestValue: false,
    note: "For dealers and repeat buyers.",
  },
];
