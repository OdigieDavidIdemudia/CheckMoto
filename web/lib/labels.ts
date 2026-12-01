// Buyer-facing names for internal keys. Keep in sync with app/service.py (ITEM_LABELS).
const ITEM_LABELS: Record<string, string> = {
  engine_oil: "engine oil",
  engine_knock: "engine knock",
  transmission_engagement: "gear engagement",
  transmission_fluid: "gearbox fluid",
  flood_damage: "flood damage",
  seat_belts: "seat belts",
  dashboard_lights: "dashboard warning lights",
  cabin_electronics: "cabin electronics",
  exterior_lights: "exterior lights",
  steering: "steering",
  suspension_bounce: "suspension",
  front_end_noise: "front-end noise",
  tyres_brakes: "tyres and brakes",
  timing_chain: "timing chain",
  oil_leaks: "oil leaks",
  engine_mounts: "engine mounts",
  ac_cooling: "air conditioning",
  cv_boots: "CV boots",
};

const STATUS_WORDS: Record<string, string> = {
  pass: "Clear",
  minor_wear: "Minor wear",
  fail: "Faulty",
  unsure: "Not sure",
};

export function humanKey(key: string): string {
  return ITEM_LABELS[key] ?? key.replaceAll("_", " ");
}

export function humanList(keys: string[]): string {
  const names = keys.map(humanKey);
  if (names.length <= 1) return names.join("");
  return `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
}

export function statusWord(status: string): string {
  return STATUS_WORDS[status] ?? status.replaceAll("_", " ");
}
