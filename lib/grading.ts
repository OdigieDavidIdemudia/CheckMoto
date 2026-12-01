/**
 * CheckMoto offline grading engine.
 *
 * This is the Layer 1 scorer that runs in the browser (and is cached by the
 * service worker) so a buyer gets a grade at the car lot with no network.
 * It MUST produce the same output as backend/grading_engine.py. Both are
 * verified against shared/grading_fixtures.json — change one, change both.
 */

export type Status = "pass" | "fail" | "minor_wear" | "unsure";

// The grading engine is named Ofure (Esan/Edo: peace).
export const ENGINE_NAME = "Ofure";
export const ENGINE_VERSION = "0.1.0";

export const STATUS_MULTIPLIER: Record<Status, number> = {
  fail: 1.0,
  minor_wear: 0.5,
  unsure: 0.25,
  pass: 0.0,
};

export const MIN_ADJUSTED_VALUE_NGN = 500_000;
export const OFFER_ROUNDING_NGN = 50_000;
export const OFFER_FACTOR = 0.97;
export const DEALBREAKER_COMPOSITE_CAP = 35.0;
export const DEALBREAKER_HEADLINE = "Critical fault - walk away";

export const GRADE_SCALE: ReadonlyArray<readonly [number, string, string]> = [
  [95, "A+", "Superb Condition & Great Deal"],
  [90, "A", "Great Condition"],
  [86, "A-", "Great Condition (Slightly Overpriced)"],
  [82, "B+", "Very Good Condition & Fair Value"],
  [76, "B", "Good Condition"],
  [70, "B-", "Good Core (Negotiate Price Down)"],
  [65, "C+", "Manageable (Budget for Immediate Fixes)"],
  [58, "C", "Fair / Manageable Only at Discount"],
  [50, "D", "Risky — Heavy Deferred Maintenance"],
  [0, "F", "Bad / Walk Away"],
];

export const PRICE_BRACKETS: ReadonlyArray<readonly [number, number, string]> = [
  [-8.0, 6.0, "Great Deal / Below Adjusted Value"],
  [3.0, 2.0, "Fair Market Price"],
  [10.0, -4.0, "Slightly Overpriced"],
  [20.0, -9.0, "Overpriced"],
  [Number.POSITIVE_INFINITY, -15.0, "Severely Overpriced"],
];

export interface ChecklistItemResult {
  item_id: string;
  category: string;
  question: string;
  status: Status;
  weight: number;
  is_dealbreaker: boolean;
  repair_cost_ngn: number;
}

export interface EvaluationInput {
  items: ChecklistItemResult[];
  asking_price_ngn: number;
  market_median_ngn: number;
  ai_audio_penalty?: number;
  ai_dashboard_penalty?: number;
  ai_critical_fault?: string | null;
  skip_price?: boolean;
  unverified_dealbreakers?: boolean;
}

export interface CorrelationReport {
  grade: string;
  headline: string;
  composite_score: number;
  mechanical_score: number;
  price_modifier: number;
  price_label: string;
  total_repair_cost_ngn: number;
  fair_offer_price_ngn: number;
  price_variance_pct: number;
  dealbreakers_triggered: string[];
}

/** Round half up to `digits` decimals, matching Python's round_half_up helper. */
export function roundHalfUp(value: number, digits = 0): number {
  const factor = 10 ** digits;
  return Math.floor(value * factor + 0.5) / factor;
}

export function clamp(value: number, low: number, high: number): number {
  return Math.max(low, Math.min(high, value));
}

export function gradeForScore(score: number): [string, string] {
  for (const [threshold, grade, headline] of GRADE_SCALE) {
    if (score >= threshold) return [grade, headline];
  }
  return ["F", "Bad / Walk Away"];
}

export function priceModifierFor(variancePct: number): [number, string] {
  for (const [upperBound, modifier, label] of PRICE_BRACKETS) {
    if (variancePct <= upperBound) return [modifier, label];
  }
  const last = PRICE_BRACKETS[PRICE_BRACKETS.length - 1];
  return [last[1], last[2]];
}

export function evaluateVehicleAudit(input: EvaluationInput): CorrelationReport {
  const {
    items,
    asking_price_ngn,
    market_median_ngn,
    ai_audio_penalty = 0,
    ai_dashboard_penalty = 0,
    ai_critical_fault = null,
    skip_price = false,
    unverified_dealbreakers = false,
  } = input;

  // Same summation order as the Python engine: AI penalties first, then items.
  let penalty = ai_audio_penalty + ai_dashboard_penalty;
  let repairTotal = 0;
  for (const item of items) {
    const multiplier = STATUS_MULTIPLIER[item.status];
    penalty += item.weight * multiplier;
    repairTotal += item.repair_cost_ngn * multiplier;
  }

  const mechanical = Math.max(0, 100 - penalty);
  const totalRepairNgn = roundHalfUp(repairTotal);

  const dealbreakers = items
    .filter((item) => item.is_dealbreaker && item.status === "fail")
    .map((item) => item.question);
  if (ai_critical_fault) {
    dealbreakers.push(`Seen in your photos or audio: ${ai_critical_fault}`);
  }

  const adjustedValue = skip_price
    ? 0
    : Math.max(MIN_ADJUSTED_VALUE_NGN, market_median_ngn - totalRepairNgn);
  const fairOffer = skip_price
    ? 0
    : roundHalfUp((adjustedValue * OFFER_FACTOR) / OFFER_ROUNDING_NGN) * OFFER_ROUNDING_NGN;

  const variance = skip_price ? 0 : ((asking_price_ngn - adjustedValue) / adjustedValue) * 100;
  const [priceMod, priceLabel]: [number, string] = skip_price
    ? [0, "Price unavailable"]
    : priceModifierFor(variance);

  // Round before grading so the displayed score always matches the grade.
  let composite = roundHalfUp(clamp(mechanical + priceMod, 0, 100), 1);
  if (unverified_dealbreakers) {
    // A+ is reserved for dealbreakers confirmed by media, not self-report alone.
    composite = Math.min(composite, 94);
  }

  let grade: string;
  let headline: string;
  if (dealbreakers.length > 0) {
    composite = Math.min(composite, DEALBREAKER_COMPOSITE_CAP);
    grade = "F";
    headline = DEALBREAKER_HEADLINE;
  } else {
    [grade, headline] = gradeForScore(composite);
  }

  return {
    grade,
    headline,
    composite_score: composite,
    mechanical_score: roundHalfUp(mechanical, 1),
    price_modifier: priceMod,
    price_label: priceLabel,
    total_repair_cost_ngn: totalRepairNgn,
    fair_offer_price_ngn: fairOffer,
    price_variance_pct: roundHalfUp(variance, 1),
    dealbreakers_triggered: dealbreakers,
  };
}
