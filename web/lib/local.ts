import { evaluateVehicleAudit, type ChecklistItemResult } from "../../lib/grading";
import type { Answer, ChecklistItemOut, ConditionType, Report, VehicleOut } from "./api";

const YEAR_GROWTH = 0.045;
const YEAR_FLOOR = 0.55;
const BASIS_YEAR = 2022;

export function marketMedian(vehicle: VehicleOut, condition: ConditionType, year: number): number {
  const base = condition === "tokunbo" ? vehicle.ngn_price_tokunbo_median : vehicle.ngn_price_local_median;
  const factor = Math.max(YEAR_FLOOR, 1 - YEAR_GROWTH * Math.max(0, BASIS_YEAR - year));
  return Math.round((base * factor) / 1000) * 1000;
}

export function gradeLocally(input: {
  vehicle: VehicleOut;
  condition: ConditionType;
  year: number;
  askingPrice: number;
  items: ChecklistItemOut[];
  answers: Record<string, Answer["status"]>;
  skipPrice?: boolean;
  unverifiedDealbreakers?: boolean;
}): Report {
  const results: ChecklistItemResult[] = input.items.map((item) => ({
    item_id: item.id,
    category: item.category,
    question: item.prompt,
    status: input.answers[item.id] ?? "unsure",
    weight: item.weight,
    is_dealbreaker: item.is_dealbreaker,
    repair_cost_ngn: item.repair_cost_ngn,
  }));

  const report = evaluateVehicleAudit({
    items: results,
    asking_price_ngn: input.askingPrice,
    market_median_ngn: marketMedian(input.vehicle, input.condition, input.year),
    skip_price: input.skipPrice,
    unverified_dealbreakers: input.unverifiedDealbreakers,
  });

  return report;
}

export function gradeColor(grade: string): string {
  if (grade.startsWith("A")) return "var(--ready)";
  if (grade.startsWith("B")) return "var(--ink)";
  if (grade === "F") return "var(--blocker)";
  return "var(--warning)";
}
