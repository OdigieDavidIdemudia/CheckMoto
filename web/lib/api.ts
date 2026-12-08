export const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

export type Persona = "beginner" | "everyday_driver" | "enthusiast";
export type ConditionType = "tokunbo" | "nigerian_used";
export type Status = "pass" | "fail" | "minor_wear" | "unsure";

export interface VehicleOut {
  id: string;
  make: string;
  model: string;
  year_start: number;
  year_end: number;
  brand_tier: string;
  ngn_price_local_median: number;
  ngn_price_tokunbo_median: number;
  price_source: string;
}

export interface ChecklistItemOut {
  id: string;
  item_key?: string | null;
  category: string;
  prompt: string;
  weight: number;
  is_dealbreaker: boolean;
  repair_cost_ngn: number;
  repair_cost_base_ngn: number;
  tier_multiplier: number;
}

export interface Answer {
  item_id: string;
  status: Status;
}

export interface Report {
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

export interface ConsentState {
  scope: string;
  granted: boolean;
  version: string;
  updated_at: string;
}

export interface Me {
  uid: string;
  email: string | null;
  persona: Persona;
  audit_credits: number;
  city?: string | null;
  onboarding_complete: boolean;
  consents: Record<string, ConsentState>;
  owner?: boolean;
}

export interface VinDecoded {
  make?: string | null;
  model?: string | null;
  year?: number | null;
  trim?: string | null;
  displacement_l?: string | null;
  cylinders?: string | null;
  fuel?: string | null;
  transmission?: string | null;
  drive?: string | null;
  body_class?: string | null;
  plant_country?: string | null;
}

export interface VinResult {
  vin: string;
  valid: boolean;
  warnings: string[];
  decoded: VinDecoded;
  cached: boolean;
  decoded_at?: string | null;
}

export interface VinCheck {
  available: boolean;
  mismatch?: boolean;
  issues: string[];
  decoded: VinDecoded;
  warnings?: string[];
}

export interface VinResolve {
  vehicle: VehicleOut;
  adhoc: boolean;
  warnings: string[];
  decoded: VinDecoded;
}

export interface VinPreview {
  preview: true;
  downloadable: false;
  vin: string;
  valid: boolean;
  warnings: string[];
  decoded: VinDecoded;
  label: string;
  in_index: boolean;
  adhoc: boolean;
  prices: { year: number; nigerian_used: number; tokunbo: number; source: string } | null;
  history: {
    /** false when NHTSA could not be reached; the counts are then meaningless. */
    available?: boolean;
    year?: number | null;
    recall_count: number;
    complaint_count: number;
    recalls: { component?: string | null; summary?: string | null }[];
    source?: string | null;
    note?: string | null;
  } | null;
  safety: {
    vehicle?: string | null;
    overall: string | null;
    front: string | null;
    side: string | null;
    rollover: string | null;
    side_pole?: string | null;
    esc?: string | null;
    forward_collision?: string | null;
    lane_departure?: string | null;
    source: string;
    note: string;
  } | null;
  /** Present only when earlier shared inspections exist. Count, latest and flags; no findings. */
  community?: CommunityHistory | null;
  links: { nicb: string; nhtsa: string };
  locked: string[];
  note: string;
  /** Maker and country read from the VIN's first three characters, offline. */
  maker?: { make: string | null; country: string | null; region: string | null; wmi: string | null } | null;
  /** True when NHTSA could not be reached and only the VIN's own codes were read. */
  offline_decode?: boolean;
}

export interface VehicleHistory {
  recalls: { campaign?: string; component?: string; summary?: string; remedy?: string; report_date?: string }[];
  recall_count: number;
  complaints: { component?: string; summary?: string; date?: string }[];
  complaint_count: number;
  source: string;
  year?: number;
  available?: boolean;
  complete?: boolean;
  cached?: boolean;
  fetched_at?: string;
  note?: string | null;
}

export interface Suggestion {
  item_key: string;
  status: Status;
  source: "audio" | "image" | "self";
  confidence: number;
  rationale: string;
}

export interface EvidenceBundle {
  kind: "audio" | "image";
  seconds?: number;
  photos?: number;
  title: string;
  hint: string;
  items: string[];
}

export interface EvidenceBundles {
  bundles: Record<string, EvidenceBundle>;
}

export interface CommunityInspection {
  /** First day of the month, e.g. "2026-03-01". Month precision only. */
  inspected_at: string;
  grade: string;
  composite_score: number;
  odometer_km: number | null;
  model_year: number | null;
  vehicle_label: string;
  dealbreakers: boolean;
  city?: string | null;
  frequent_inspector?: boolean;
}

/** A fault an earlier shared inspection found on one checklist item. */
export interface CommunityFinding {
  item_key: string;
  status: "fail" | "minor_wear";
  source: "answer" | "audio" | "photo";
  inspected_at: string;
}

export interface CommunityFlag {
  type: "mileage_down" | "disagree";
  message: string;
  items?: string[];
}

export interface CommunityHistory {
  available: boolean;
  vin: string;
  count: number;
  inspections: CommunityInspection[];
  findings: CommunityFinding[];
  flags: CommunityFlag[];
  /** Only on the public preview: the newest shared inspection. */
  latest?: Pick<CommunityInspection, "inspected_at" | "grade" | "odometer_km">;
  note: string;
}

export type OdometerUnit = "km" | "mi";

export interface MyCommunity {
  helped: number;
  credits_earned: number;
}

export interface AdminPayment {
  reference: string;
  email?: string | null;
  package: string;
  verdicts: number;
  amount_ngn: number;
  status?: string;
  created_at?: string | null;
  paid_at: string | null;
}

export interface AdminSummary {
  users: number;
  users_30d: number;
  onboarded: number;
  inspections: number;
  paid_verdicts: number;
  payments: number;
  revenue_ngn: number;
  credits_outstanding: number;
  community_views: number;
  community_rewards: number;
  promo: { cap: number; granted: number; remaining: number };
  generated_at: string;
  recent: AdminPayment[];
}

export interface AdminUserRow {
  uid: string;
  email: string | null;
  persona: string;
  created_at: string | null;
  city: string | null;
  onboarding_complete: boolean;
  inspections: number;
  paid_verdicts: number;
  paid_ngn: number;
  credits: number;
}

export interface AdminInspection {
  id: string;
  vin: string | null;
  email?: string | null;
  created_at: string | null;
  vehicle_label: string;
  model_year: number | null;
  grade: string;
  score: number;
  repair_cost_ngn: number;
  paid: boolean;
}

export interface AdminAuditRow {
  admin_email: string | null;
  admin_uid: string;
  action: string;
  target_uid: string | null;
  detail: Record<string, unknown>;
  created_at: string | null;
}

export interface AdminUserDetail {
  user: AdminUserRow;
  consents: Record<string, { granted: boolean; version: string; updated_at: string | null }>;
  community: { helped: number; credits_earned: number };
  inspections: AdminInspection[];
  payments: AdminPayment[];
  audit: { action: string; detail: Record<string, unknown>; created_at: string | null }[];
}

export interface AdminCommunity {
  helped: number;
  credits_earned: number;
  rewards: { email: string | null; credits: number; created_at: string | null }[];
}

export interface AdminAudit {
  audit: AdminAuditRow[];
}

export interface InspectionRow {
  id: string;
  vehicle_id: string;
  make?: string | null;
  model?: string | null;
  model_year: number;
  condition_type: ConditionType;
  asking_price_ngn: number;
  final_grade: string;
  composite_score: number;
  mechanical_score: number;
  total_repair_cost_ngn: number;
  fair_offer_price_ngn: number;
  headline?: string | null;
  price_label?: string | null;
  created_at: string;
  paid?: boolean;
}

/** Fields the server withholds from an unpaid verdict. Set by the server only. */
export type LockedField = "fair_offer" | "findings" | "script" | "download";

/** sessionStorage key set before a single-verdict checkout so the return can reopen it. */
export const PENDING_UNLOCK_KEY = "checkmoto.pendingUnlock";

const SUPPORT_WHATSAPP = (process.env.NEXT_PUBLIC_SUPPORT_WHATSAPP || "").replace(/\D/g, "");
/** Support link for payment problems: WhatsApp when configured, else the contact email. */
export const SUPPORT_HREF = SUPPORT_WHATSAPP
  ? `https://wa.me/${SUPPORT_WHATSAPP}?text=${encodeURIComponent("Hi CheckMoto, I need help with a verdict payment.")}`
  : "mailto:privacy@checkmoto.ng";

export interface Finding {
  prompt: string;
  status: Status;
  repair_cost_ngn: number;
}

export interface IntegritySeal {
  version: string;
  report_sha256: string;
  sealed_at: string;
}

export interface ItemEvidence {
  item_id: string;
  kind: "image" | "audio";
  url: string | null;
  receipt_key?: string;
}

export interface IntegrityVerification {
  available: boolean;
  ok: boolean;
  note?: string;
  version?: string;
  sealed_at?: string | null;
  checked_at?: string;
  report?: { ok: boolean; expected?: string; actual: string };
  media_retained?: boolean;
  media?: Array<{
    kind: string;
    ok: boolean | null;
    retained?: boolean;
    expected?: string;
    actual: string | null;
    bytes?: number;
    reason?: string;
  }>;
}

export interface InspectionDetail {
  inspection: InspectionRow;
  report: Report;
  ai_summary: string;
  negotiation_script: string;
  findings: Finding[];
  market_median_ngn?: number | null;
  vin_check?: VinCheck | null;
  verification?: { verified: string[]; unverified: string[]; note?: string | null } | null;
  integrity?: IntegritySeal | null;
  item_evidence?: ItemEvidence[];
  paid?: boolean;
  launch_offer?: boolean;
  locked_fields?: LockedField[];
  credits?: number;
  /** Set when this car's mileage is lower than an earlier shared inspection's. Free. */
  mileage_flag?: CommunityFlag | null;
}

export interface GradeResponse {
  report: Report;
  ai: {
    audio_severity: string;
    dashboard_severity: string;
    ai_audio_penalty: number;
    ai_dashboard_penalty: number;
    critical_fault: string | null;
    notes: string | null;
    audio_metrics?: Record<string, unknown> | null;
  };
  ai_summary: string;
  negotiation_script: string;
  inspection_id: string;
  market_median_ngn: number;
  asking_price_ngn: number;
  vehicle_label: string;
  vin_check?: VinCheck | null;
  verification?: { verified: string[]; unverified: string[]; note?: string | null } | null;
  integrity?: IntegritySeal | null;
  paid?: boolean;
  launch_offer?: boolean;
  locked_fields?: LockedField[];
  mileage_flag?: CommunityFlag | null;
}

/** Public launch-promo state. The UI reads only `active`; it never shows a count. */
export interface PromoStatus {
  active: boolean;
  cap: number;
  granted: number;
  remaining: number;
}

let tokenProvider: (() => Promise<string | null>) | null = null;

export function setTokenProvider(provider: () => Promise<string | null>): void {
  tokenProvider = provider;
}

async function authHeaders(): Promise<Record<string, string>> {
  if (!tokenProvider) return {};
  try {
    const token = await tokenProvider();
    return token ? { Authorization: `Bearer ${token}` } : {};
  } catch {
    return {};
  }
}

/** The server answered with an error status. The message is the server's `detail`. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** The server could not be reached, or did not answer in time. Safe to treat as offline. */
export class NetworkError extends Error {
  constructor(
    message: string,
    readonly timedOut = false,
  ) {
    super(message);
    this.name = "NetworkError";
  }
}

export function isNetworkError(error: unknown): error is NetworkError {
  return error instanceof NetworkError;
}

/** Default wait for a JSON call. VIN checks call NHTSA, which can be slow. */
const DEFAULT_TIMEOUT_MS = 30_000;

async function fetchWithTimeout(url: string, init: RequestInit, timeoutMs: number): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } catch (error) {
    const timedOut = controller.signal.aborted;
    throw new NetworkError(
      timedOut
        ? "The server is taking too long to answer. Check your signal and try again."
        : "Could not reach the server. Check your connection and try again.",
      timedOut,
    );
  } finally {
    clearTimeout(timer);
  }
}

async function errorFrom(response: Response, fallback: string): Promise<ApiError> {
  let detail = fallback || `${response.status} ${response.statusText}`;
  try {
    const text = await response.text();
    try {
      const body = JSON.parse(text);
      const detailValue = body?.detail;
      if (typeof detailValue === "string") {
        detail = detailValue;
      } else if (detailValue !== undefined) {
        detail = JSON.stringify(detailValue);
      } else {
        detail = text || detail;
      }
    } catch {
      detail = text || detail;
    }
  } catch {
    /* keep fallback */
  }
  return new ApiError(detail, response.status);
}

async function request<T>(path: string, init?: RequestInit & { timeoutMs?: number }): Promise<T> {
  const { timeoutMs = DEFAULT_TIMEOUT_MS, ...rest } = init ?? {};
  const method = (rest.method ?? "GET").toUpperCase();
  const attempt = async () =>
    fetchWithTimeout(
      `${API_BASE}${path}`,
      {
        ...rest,
        headers: { "Content-Type": "application/json", ...(await authHeaders()), ...(rest.headers || {}) },
      },
      timeoutMs,
    );
  let response: Response;
  try {
    response = await attempt();
  } catch (error) {
    // One retry for reads only; a repeated POST could charge or save twice.
    if (method !== "GET" || !isNetworkError(error) || error.timedOut) throw error;
    await new Promise((resolve) => setTimeout(resolve, 1200));
    response = await attempt();
  }
  if (!response.ok) throw await errorFrom(response, `${response.status} ${response.statusText}`);
  return (await response.json()) as T;
}

let warmed = false;
/** Wake a sleeping API host before the buyer presses a button. Fire and forget. */
export function warmApi(): void {
  if (warmed || typeof window === "undefined") return;
  warmed = true;
  void fetchWithTimeout(`${API_BASE}/healthz`, { method: "GET" }, 60_000)
    .then((response) => {
      if (!response.ok) warmed = false;
    })
    .catch(() => {
      warmed = false;
    });
}

export const api = {
  health: () => request<{ ok: boolean; vehicles: number }>("/healthz"),
  vehicles: (q?: string) => request<VehicleOut[]>(`/api/vehicles${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  checklist: (vehicleId: string, persona: Persona) =>
    request<{ persona: Persona; voice?: string; items: ChecklistItemOut[] }>(
      `/api/vehicles/${vehicleId}/checklist?persona=${persona}`,
    ),
  me: () => request<Me>("/api/me"),
  promo: () => request<PromoStatus>("/api/promo"),
  vin: (vin: string) => request<VinResult>(`/api/vin/${encodeURIComponent(vin)}`),
  preview: (vin: string) => request<VinPreview>(`/api/preview/${encodeURIComponent(vin)}`),
  resolveVin: (vin: string) =>
    request<VinResolve>("/api/vin/resolve", { method: "POST", body: JSON.stringify({ vin }) }),
  history: (vehicleId: string, year?: number) =>
    request<VehicleHistory>(`/api/history/${vehicleId}${year ? `?year=${year}` : ""}`),
  community: (vin: string) => request<CommunityHistory>(`/api/vin/${encodeURIComponent(vin)}/community`),
  myCommunity: () => request<MyCommunity>("/api/me/community"),
  paymentPackages: () =>
    request<{ currency: string; packages: { id: string; verdicts: number; amount_ngn: number }[] }>(
      "/api/payments/packages",
    ),
  initializePayment: (packageId: string, inspectionId?: string) =>
    request<{ reference: string; mock: boolean; authorization_url: string }>("/api/payments/initialize", {
      method: "POST",
      body: JSON.stringify({ package: packageId, inspection_id: inspectionId }),
    }),
  verifyPayment: (reference: string) =>
    request<{ paid: boolean; credits: number; inspection_id: string | null; entitled: boolean }>(
      `/api/payments/verify/${encodeURIComponent(reference)}`,
    ),
  paymentMe: () => request<{ credits: number }>("/api/payments/me"),
  unlockInspection: (inspectionId: string) =>
    request<{ paid: boolean; credits: number }>(`/api/inspections/${encodeURIComponent(inspectionId)}/unlock`, {
      method: "POST",
    }),
  adminMe: () => request<{ admin: boolean; uid: string; email: string | null }>("/api/admin/me"),
  adminStats: () =>
    request<{
      users: number;
      inspections: number;
      paid_verdicts: number;
      payments: number;
      revenue_ngn: number;
      credits_outstanding: number;
      recent: { reference: string; package: string; verdicts: number; amount_ngn: number; paid_at: string | null }[];
    }>("/api/admin/stats"),
  adminSummary: () => request<AdminSummary>("/api/admin/summary"),
  adminUsers: (search = "") =>
    request<{ users: AdminUserRow[]; total: number }>(
      `/api/admin/users?limit=100&search=${encodeURIComponent(search)}`,
    ),
  adminUser: (uid: string) => request<AdminUserDetail>(`/api/admin/users/${encodeURIComponent(uid)}`),
  adminPayments: () => request<{ payments: AdminPayment[]; total: number }>("/api/admin/payments?limit=100"),
  adminInspections: () =>
    request<{ inspections: AdminInspection[]; total: number }>("/api/admin/inspections?limit=100"),
  adminCommunity: () => request<AdminCommunity>("/api/admin/community?limit=100"),
  adminAudit: () => request<AdminAudit>("/api/admin/audit?limit=100"),
  evidenceBundles: () => request<EvidenceBundles>("/api/evidence/bundles"),
  analyzeEvidence: async (bundle: string, files: Blob[]) => {
    const form = new FormData();
    form.append("bundle", bundle);
    files.forEach((file, index) => form.append("files", file, `capture-${index}`));
    const response = await fetchWithTimeout(
      `${API_BASE}/api/evidence/analyze`,
      { method: "POST", body: form, headers: await authHeaders() },
      90_000,
    );
    if (!response.ok) throw await errorFrom(response, "Analysis failed");
    return (await response.json()) as { bundle: string; suggestions: Suggestion[] };
  },
  onboarding: (payload: {
    persona: Persona;
    city: string | null;
    processing_consent: boolean;
    contribution_consent: boolean;
    version: string;
  }) =>
    request<Me>("/api/me/onboarding", { method: "PUT", body: JSON.stringify(payload) }),
  setConsent: (scope: "processing" | "contribution", granted: boolean, version: string) =>
    request<Me>("/api/me/consents", {
      method: "POST",
      body: JSON.stringify({ scope, granted, version }),
    }),
  updateProfile: (payload: { persona?: Persona; city?: string }) =>
    request<Me>("/api/me/profile", { method: "PUT", body: JSON.stringify(payload) }),
  inspections: (q?: string) =>
    request<InspectionRow[]>(`/api/inspections${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  inspection: (id: string) => request<InspectionDetail>(`/api/inspections/${id}`),
  verifyInspection: (id: string) =>
    request<IntegrityVerification>(`/api/inspections/${id}/verify`),
  deleteInspection: (id: string) =>
    request<{ deleted: boolean }>(`/api/inspections/${id}`, { method: "DELETE" }),
  deleteAccount: (confirm: string) =>
    request<{ deleted: boolean }>("/api/account", {
      method: "DELETE",
      body: JSON.stringify({ confirm }),
    }),
  async grade(input: {
    vehicleId: string;
    condition: ConditionType;
    modelYear: number;
    askingPrice: number;
    persona: Persona;
    answers: Answer[];
    vin?: string | null;
    vinUnavailableReason?: string | null;
    vinPhoto?: Blob | null;
    skipPrice?: boolean;
    odometerValue?: number | null;
    odometerUnit?: OdometerUnit;
    audio?: Blob | null;
    dashboard?: Blob | null;
    dashboardRunning?: Blob | null;
    consent?: Record<string, unknown>;
    itemEvidence?: { itemId: string; kind: "image" | "audio"; blob: Blob }[];
  }): Promise<GradeResponse> {
    const hasFiles = Boolean(
      input.audio || input.dashboard || input.dashboardRunning || input.vinPhoto || input.itemEvidence?.length,
    );
    if (!hasFiles) {
      return request<GradeResponse>("/api/grade", {
        method: "POST",
        // Grading can call Gemini after a Render cold start; give it more than the
        // default read timeout before treating the car as offline.
        timeoutMs: 60_000,
        body: JSON.stringify({
          vehicle_id: input.vehicleId,
          condition_type: input.condition,
          model_year: input.modelYear,
          asking_price_ngn: input.askingPrice,
          answers: input.answers,
          persona: input.persona,
          vin: input.vin || null,
          vin_unavailable_reason: input.vinUnavailableReason || null,
          skip_price: Boolean(input.skipPrice),
          odometer_value: input.odometerValue ?? null,
          odometer_unit: input.odometerUnit ?? "km",
          consent: input.consent,
        }),
      });
    }
    const form = new FormData();
    form.append("vehicle_id", input.vehicleId);
    form.append("condition_type", input.condition);
    form.append("model_year", String(input.modelYear));
    form.append("asking_price_ngn", String(input.askingPrice));
    form.append("persona", input.persona);
    form.append("answers", JSON.stringify(input.answers));
    if (input.vin) form.append("vin", input.vin);
    if (input.vinUnavailableReason) form.append("vin_reason", input.vinUnavailableReason);
    if (input.skipPrice) form.append("skip_price", "true");
    if (input.odometerValue != null) {
      form.append("odometer_value", String(input.odometerValue));
      form.append("odometer_unit", input.odometerUnit ?? "km");
    }
    if (input.consent) form.append("consent", JSON.stringify(input.consent));
    if (input.vinPhoto) form.append("vin_photo", input.vinPhoto, "vin_plate.jpg");
    if (input.audio) form.append("audio", input.audio, "engine.webm");
    if (input.dashboard) form.append("dashboard", input.dashboard, "dashboard.jpg");
    if (input.dashboardRunning) form.append("dashboard_running", input.dashboardRunning, "dashboard_running.jpg");
    if (input.itemEvidence?.length) {
      form.append(
        "item_media",
        JSON.stringify(input.itemEvidence.map((entry) => ({ item_id: entry.itemId, kind: entry.kind }))),
      );
      input.itemEvidence.forEach((entry, index) => {
        form.append(
          "item_files",
          entry.blob,
          `item-${index}.${entry.kind === "image" ? "jpg" : "webm"}`,
        );
      });
    }

    const response = await fetchWithTimeout(
      `${API_BASE}/api/grade/upload`,
      { method: "POST", body: form, headers: await authHeaders() },
      120_000,
    );
    if (!response.ok) throw await errorFrom(response, "Upload failed");
    return (await response.json()) as GradeResponse;
  },
};
