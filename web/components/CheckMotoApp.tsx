"use client";

import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import dynamic from "next/dynamic";

import {
  api,
  isNetworkError,
  PENDING_UNLOCK_KEY,
  SUPPORT_HREF,
  setTokenProvider,
  warmApi,
  type ChecklistItemOut,
  type CommunityFinding,
  type CommunityHistory,
  type ConditionType,
  type EvidenceBundle,
  type Me,
  type OdometerUnit,
  type Persona,
  type Report,
  type Status,
  type Suggestion,
  type VehicleOut,
  type VinPreview,
  type VinResult,
} from "@/lib/api";
import { CONSENT_VERSION, loadConsent, recordConsent, type ConsentState } from "@/lib/consent";
import { cacheChecklist, cacheVehicles, readChecklist, readVehicles, saveAudit } from "@/lib/db";
import { firebaseEnabled, getAccessToken, watchAuth } from "@/lib/firebase";
import { gradeLocally, marketMedian } from "@/lib/local";
import { humanKey, humanList, statusWord } from "@/lib/labels";
import { SINGLE_VERDICT_NGN, VERDICT_PACKAGES } from "@/lib/pricing";
import PublicFooter from "./PublicFooter";
import BrandLoader from "./BrandLoader";
import Reveal from "./Reveal";
import ThemeToggle from "./ThemeToggle";
import { PageSkeleton, RowsSkeleton, VinPreviewSkeleton } from "./Skeletons";

// Secondary screens are loaded on demand so the public page and VIN gate stay light.
const Onboarding = dynamic(() => import("./Onboarding"), {
  ssr: false,
  loading: () => <PageSkeleton label="Loading onboarding" />,
});
const SettingsPage = dynamic(() => import("./SettingsPage"), {
  ssr: false,
  loading: () => <PageSkeleton label="Loading settings" />,
});
const SignIn = dynamic(() => import("./SignIn"), {
  ssr: false,
  loading: () => <PageSkeleton label="Loading sign-in" />,
});
const VerdictsPage = dynamic(() => import("./VerdictsPage"), {
  ssr: false,
  loading: () => <PageSkeleton label="Loading your verdicts" />,
});
const VerdictScreen = dynamic(() => import("./VerdictScreen"), {
  ssr: false,
  loading: () => <PageSkeleton label="Preparing your verdict" />,
});

type Step = "vin" | "start" | "inspect" | "evidence" | "verdict";
type Tab = "inspect" | "verdicts" | "settings";

const STEPS: { id: Step; label: string }[] = [
  { id: "start", label: "Car" },
  { id: "inspect", label: "Inspect" },
  { id: "evidence", label: "Evidence" },
  { id: "verdict", label: "Verdict" },
];

const PERSONAS: { id: Persona; label: string; blurb: string; icon: string }[] = [
  { id: "beginner", label: "First-time buyer", blurb: "Plain language, no jargon", icon: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm-7 8a7 7 0 0 1 14 0" },
  { id: "everyday_driver", label: "Everyday driver", blurb: "Practical checks", icon: "M3 14l2-5a3 3 0 0 1 3-2h8a3 3 0 0 1 3 2l2 5v4h-3a2 2 0 0 1-4 0H10a2 2 0 0 1-4 0H3z" },
  { id: "enthusiast", label: "Enthusiast", blurb: "Component-level detail", icon: "M14 3l7 7-3 3-2-2-6 6v3H7v-3l6-6-2-2z" },
];

const CATEGORY_LABEL: Record<string, string> = {
  engine_sound: "Engine and sound",
  transmission: "Transmission",
  suspension: "Suspension and steering",
  electronics: "Electronics and dashboard",
  body_flood: "Body, flood and tyres",
};

const STATUS_COPY: Record<Persona, Record<Status, { label: string; hint: string }>> = {
  beginner: {
    pass: { label: "Looks fine", hint: "No issue" },
    minor_wear: { label: "Small issue", hint: "Fix soon" },
    fail: { label: "Problem found", hint: "Repair now" },
    unsure: { label: "Not sure", hint: "I can't tell" },
  },
  everyday_driver: {
    pass: { label: "Good", hint: "No issue" },
    minor_wear: { label: "Minor wear", hint: "Fix soon" },
    fail: { label: "Faulty", hint: "Repair now" },
    unsure: { label: "Not sure", hint: "I can't tell" },
  },
  enthusiast: {
    pass: { label: "Optimal", hint: "Within spec" },
    minor_wear: { label: "Wear", hint: "Monitor" },
    fail: { label: "Faulty", hint: "Replace" },
    unsure: { label: "Not sure", hint: "I can't tell" },
  },
};

const naira = new Intl.NumberFormat("en-NG", { style: "currency", currency: "NGN", maximumFractionDigits: 0 });

/** Suggested asking price: the year-adjusted median, rounded to ₦100,000. 0 when unpriced. */
function roundedMedian(vehicle: VehicleOut, condition: ConditionType, year: number): number {
  const median = marketMedian(vehicle, condition, year);
  return median ? Math.round(median / 100000) * 100000 : 0;
}

/** "2026-03-01" -> "Mar 2026". The server sends month precision, so read it as UTC. */
function monthYear(iso: string): string {
  return new Date(iso).toLocaleDateString("en-NG", { month: "short", year: "numeric", timeZone: "UTC" });
}

function timesLabel(count: number): string {
  return count === 1 ? "once" : count === 2 ? "twice" : `${count} times`;
}

const FINDING_STATUS: Record<CommunityFinding["status"], string> = { fail: "Faulty", minor_wear: "Minor wear" };
const FINDING_SOURCE: Record<CommunityFinding["source"], string> = {
  answer: "answer only",
  audio: "backed by audio",
  photo: "backed by photo",
};

/** One line under a checklist question, from an earlier shared inspection. */
function findingLine(finding: CommunityFinding): string {
  return `Found before (${monthYear(finding.inspected_at)}): ${FINDING_STATUS[finding.status]} · ${FINDING_SOURCE[finding.source]}`;
}

/** Free "seen before" summary for a VIN. Renders nothing when no shared inspection exists. */
function SeenBefore({ community }: { community: CommunityHistory }) {
  if (!community.available || community.count === 0) return null;
  return (
    <div className="mt-3 border-t pt-2" style={{ borderColor: "var(--border)" }}>
      <p className="text-sm font-semibold">Seen before</p>
      <p className="muted text-xs">
        This car has been inspected with CheckMoto before. A past inspection may be out of date; run your own.
      </p>
      {community.flags.map((flag) => (
        <p key={flag.type} className="mt-2 text-xs font-semibold" role="note" style={{ color: "var(--warning)" }}>
          {flag.message}
        </p>
      ))}
      <ul className="mt-2 flex flex-col gap-2">
        {community.inspections.map((row) => (
          <li key={`${row.inspected_at}-${row.grade}-${row.composite_score}-${row.odometer_km ?? ""}`} className="text-xs">
            <span className="font-semibold">{monthYear(row.inspected_at)}</span>
            <span className="muted">
              {row.city ? ` · ${row.city}` : ""}
              {row.odometer_km != null ? ` · ${row.odometer_km.toLocaleString("en-NG")} km` : ""}
            </span>
            <span style={{ color: row.dealbreakers ? "var(--blocker)" : "var(--ready)" }}>
              {` · Grade ${row.grade} (${row.composite_score})`}
              {row.dealbreakers ? " · critical fault found" : ""}
            </span>
            {row.frequent_inspector && <span className="muted"> · frequent inspector (often a dealer)</span>}
          </li>
        ))}
      </ul>
      {community.count > community.inspections.length && (
        <p className="muted mt-1 text-xs">
          Showing the latest {community.inspections.length} of {community.count}.
        </p>
      )}
      {community.findings.length > 0 && (
        <div className="mt-2">
          <p className="text-xs font-semibold">Check these first</p>
          <ul className="mt-1 flex flex-col gap-1">
            {community.findings.map((finding) => (
              <li key={finding.item_key} className="muted text-xs">
                {humanKey(finding.item_key)}: {FINDING_STATUS[finding.status].toLowerCase()} in {monthYear(finding.inspected_at)} (
                {FINDING_SOURCE[finding.source]})
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

// Shown when the history request itself fails; never show zero counts for an outage.
const HISTORY_UNAVAILABLE: import("@/lib/api").VehicleHistory = {
  recalls: [],
  recall_count: 0,
  complaints: [],
  complaint_count: 0,
  source: "NHTSA (US records only)",
  available: false,
  note: "The US recall check is unavailable right now. Try again later.",
};

// Dealbreakers a capture can actually confirm. Matches app/service.py.
const MEDIA_CAPABLE_DEALBREAKERS = new Set(["engine_knock", "dashboard_lights"]);

interface ResultView {
  report: Report;
  summary: string;
  script: string;
  label: string;
  median: number;
  offline: boolean;
  vinCheck?: import("@/lib/api").VinCheck | null;
  verification?: { verified: string[]; unverified: string[]; note?: string | null } | null;
  integrity?: import("@/lib/api").IntegritySeal | null;
  inspectionId?: string | null;
  launchOffer?: boolean;
  paid?: boolean;
  lockedFields?: import("@/lib/api").LockedField[];
  mileageFlag?: import("@/lib/api").CommunityFlag | null;
}

function localScript(report: Report, label: string, asking: number): { summary: string; script: string } {
  if (report.dealbreakers_triggered.length) {
    const fault = report.dealbreakers_triggered[0].replace(/\.\s*$/, "");
    return {
      summary: `Do not buy this ${label}. A critical fault was found: ${fault}.`,
      script: `I inspected the ${label}. It has a critical issue: ${fault}. I will not proceed unless it is fixed and re-inspected.`,
    };
  }
  if (report.price_label === "Price unavailable") {
    return {
      summary: `Offline check: ${report.composite_score}/100 (${report.grade}). No price benchmark for this model.`,
      script: `I inspected the ${label}. The mechanical grade is ${report.grade} (${report.composite_score}/100). I do not have a market benchmark for this model, so I am not making a price offer.`,
    };
  }
  return {
    summary: `Offline check: ${report.composite_score}/100 (${report.grade}). Repair exposure about ${naira.format(report.total_repair_cost_ngn)}.`,
    script: `I inspected the ${label}. It scored ${report.composite_score}/100 (${report.grade}). Repairs come to about ${naira.format(report.total_repair_cost_ngn)}, so I am offering ${naira.format(report.fair_offer_price_ngn)} rather than ${naira.format(asking)}.`,
  };
}

export default function CheckMotoApp() {
  const [tab, setTab] = useState<Tab>("inspect");
  const [step, setStep] = useState<Step>("vin");
  const [authReady, setAuthReady] = useState(false);
  const [paymentNotice, setPaymentNotice] = useState<{ kind: "pending" | "ok" | "error"; text: string } | null>(
    null,
  );
  const [paymentOpenId, setPaymentOpenId] = useState<string | null>(null);
  const [paymentAttempt, setPaymentAttempt] = useState(0);
  const [authUser, setAuthUser] = useState<{ uid: string; email: string | null } | null>(null);
  const [me, setMe] = useState<Me | null>(null);
  const [meLoading, setMeLoading] = useState(true);
  const [meError, setMeError] = useState<string | null>(null);
  const [persona, setPersona] = useState<Persona>("beginner");
  const [vehicles, setVehicles] = useState<VehicleOut[]>([]);
  const [query, setQuery] = useState("");
  const [vehicle, setVehicle] = useState<VehicleOut | null>(null);
  const [condition, setCondition] = useState<ConditionType>("tokunbo");
  const [year, setYear] = useState<number>(2018);
  const [asking, setAsking] = useState<number>(0);
  const [vin, setVin] = useState("");
  const [vinResult, setVinResult] = useState<VinResult | null>(null);
  const [vinBusy, setVinBusy] = useState(false);
  const [vinError, setVinError] = useState<string | null>(null);
  const [vinAdhoc, setVinAdhoc] = useState(false);
  const [vinUnavailable, setVinUnavailable] = useState(false);
  const [vinReason, setVinReason] = useState("Plate is unreadable");
  const [vinPlate, setVinPlate] = useState<Blob | null>(null);
  const [history, setHistory] = useState<import("@/lib/api").VehicleHistory | null>(null);
  const [community, setCommunity] = useState<CommunityHistory | null>(null);
  const [odometer, setOdometer] = useState("");
  const [odometerUnit, setOdometerUnit] = useState<OdometerUnit>("km");
  const [items, setItems] = useState<ChecklistItemOut[]>([]);
  const [answers, setAnswers] = useState<Record<string, Status>>({});
  const [sources, setSources] = useState<Record<string, "self" | "audio" | "image">>({});
  const [bundles, setBundles] = useState<Record<string, EvidenceBundle> | null>(null);
  const [evidenceFiles, setEvidenceFiles] = useState<Record<string, Blob[]>>({});
  const [evidenceUrls, setEvidenceUrls] = useState<Record<string, string[]>>({});
  const [evidenceResults, setEvidenceResults] = useState<Record<string, Suggestion[]>>({});
  const [analysisBusy, setAnalysisBusy] = useState<string | null>(null);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [itemFiles, setItemFiles] = useState<Record<string, Blob>>({});
  const [itemUrls, setItemUrls] = useState<Record<string, string>>({});
  const [itemSuggestions, setItemSuggestions] = useState<Record<string, Suggestion>>({});
  const [itemBusy, setItemBusy] = useState<string | null>(null);
  const [index, setIndex] = useState(0);
  const [result, setResult] = useState<ResultView | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [online, setOnline] = useState(true);
  const [showAuth, setShowAuth] = useState(false);
  const [showApp, setShowApp] = useState(false);

  const [audio, setAudio] = useState<Blob | null>(null);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [dashboard, setDashboard] = useState<Blob | null>(null);
  const [dashboardUrl, setDashboardUrl] = useState<string | null>(null);
  const [dashboardRunning, setDashboardRunning] = useState<Blob | null>(null);
  const [dashboardRunningUrl, setDashboardRunningUrl] = useState<string | null>(null);
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [consent, setConsent] = useState<ConsentState>({
    audio: false,
    photo: false,
    version: CONSENT_VERSION,
    acceptedAt: null,
  });
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const demoMode = process.env.NEXT_PUBLIC_DEMO === "1";
  // Optional. A blank field sends nothing; an invalid one blocks the start button.
  const odometerValue = odometer.trim() === "" ? null : Number(odometer);
  const odometerError =
    odometerValue === null
      ? null
      : !Number.isInteger(odometerValue) || odometerValue < 0
        ? "Enter the reading as a whole number."
        : odometerValue * (odometerUnit === "mi" ? 1.609344 : 1) > 2_000_000
          ? "That reading is too high. Check the number and the unit."
          : null;

  useEffect(() => {
    const pending = typeof window === "undefined" ? null : sessionStorage.getItem("checkmoto.pendingVin");
    if (pending) {
      setVin(pending);
      sessionStorage.removeItem("checkmoto.pendingVin");
    }
  }, []);

  useEffect(() => {
    setTokenProvider(getAccessToken);
    let unsubscribe: () => void = () => undefined;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | null = null;

    const start = () => {
      if (cancelled) return;
      watchAuth((user) => {
        if (cancelled) return;
        if (user) localStorage.setItem("checkmoto.authHint", "1");
        else localStorage.removeItem("checkmoto.authHint");
        setAuthUser(user ? { uid: user.uid, email: user.email } : null);
        setAuthReady(true);
      }).then((fn) => {
        unsubscribe = fn;
      });
    };

    const params = new URLSearchParams(window.location.search);
    const hasHint =
      localStorage.getItem("checkmoto.authHint") === "1" || params.get("app") === "1" || params.has("payment");

    if (hasHint) {
      start();
    } else {
      // New visitors: let the page paint before Firebase loads its auth iframe.
      timer = setTimeout(start, 2500);
    }

    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
      unsubscribe();
    };
  }, []);

  async function loadMe() {
    setMeLoading(true);
    setMeError(null);
    try {
      const profile = await api.me();
      setMe(profile);
      setPersona(profile.persona);
    } catch (err) {
      setMeError(err instanceof Error ? err.message : "Could not load your profile.");
    } finally {
      setMeLoading(false);
    }
  }

  useEffect(() => {
    if (!authReady) return;
    if (!authUser) {
      setMe(null);
      setMeLoading(false);
      return;
    }
    void loadMe();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authReady, authUser]);

  // A failed Google redirect must not dump the buyer back on the homepage with
  // no explanation. Reopen the sign-in form so it can show the stored error and
  // offer the popup fallback.
  useEffect(() => {
    if (!authReady || authUser) return;
    if (sessionStorage.getItem("checkmoto.authError")) setShowAuth(true);
  }, [authReady, authUser]);

  // Checkout return: /?payment=<reference>. The server verifies; the client never decides.
  useEffect(() => {
    if (!authReady) return;
    const reference = new URLSearchParams(window.location.search).get("payment");
    if (!reference) return;
    if (firebaseEnabled && !authUser) return; // wait for sign-in; the reference stays in the URL
    if (!firebaseEnabled) setShowApp(true);
    let cancelled = false;
    setPaymentNotice({ kind: "pending", text: "Confirming your payment…" });
    api
      .verifyPayment(reference)
      .then((result) => {
        if (cancelled) return;
        if (!result.paid) throw new Error("not paid");
        window.history.replaceState({}, "", window.location.pathname);
        // The server's record of the payment decides which verdict opens, not the browser.
        sessionStorage.removeItem(PENDING_UNLOCK_KEY);
        const inspectionId = result.entitled ? result.inspection_id : null;
        if (inspectionId) {
          setPaymentNotice({ kind: "ok", text: "Payment confirmed. Your verdict is unlocked." });
          setPaymentOpenId(inspectionId);
          setTab("verdicts");
        } else {
          setPaymentNotice({
            kind: "ok",
            text: `Payment confirmed. You have ${result.credits} ${result.credits === 1 ? "credit" : "credits"}.`,
          });
        }
      })
      .catch(() => {
        if (cancelled) return;
        setPaymentNotice({
          kind: "error",
          text: "We could not confirm that payment yet. If you were charged, do not pay again.",
        });
      });
    return () => {
      cancelled = true;
    };
  }, [authReady, authUser, paymentAttempt]);

  useEffect(() => {
    setConsent(loadConsent());
    setShowApp(new URLSearchParams(window.location.search).get("app") === "1");
    const sync = () => setOnline(navigator.onLine);
    sync();
    window.addEventListener("online", sync);
    window.addEventListener("offline", sync);
    return () => {
      window.removeEventListener("online", sync);
      window.removeEventListener("offline", sync);
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    api
      .vehicles()
      .then((rows) => {
        if (cancelled) return;
        setVehicles(rows);
        void cacheVehicles(rows);
      })
      .catch(async () => {
        const cached = await readVehicles();
        if (!cancelled && cached.length) setVehicles(cached);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!["inspect", "evidence"].includes(step) || bundles) return;
    api
      .evidenceBundles()
      .then((payload) => setBundles(payload.bundles))
      .catch((err) => setAnalysisError(err instanceof Error ? err.message : "Could not load capture options."));
  }, [step, bundles]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return vehicles;
    return vehicles.filter((row) => `${row.make} ${row.model}`.toLowerCase().includes(needle));
  }, [vehicles, query]);

  const current = items[index];
  // An earlier shared inspection's finding for this check. It never changes the new grade.
  const pastFinding = current
    ? community?.findings?.find((finding) => finding.item_key === current.item_key)
    : undefined;
  const currentBundle = current ? bundleForItemKey(current.item_key) : null;
  const currentItemUrl = current ? itemUrls[current.id] : undefined;
  const currentSuggestion = current ? itemSuggestions[current.id] : undefined;
  const answeredCount = Object.keys(answers).length;
  const complete = items.length > 0 && answeredCount === items.length;
  const label = vehicle ? `${year} ${vehicle.make} ${vehicle.model}` : "";
  const stepIndex = STEPS.findIndex((row) => row.id === step);

  function chooseVehicle(row: VehicleOut) {
    setVehicle(row);
    setYear(row.year_end);
    setVinResult(null);
    setVinError(null);
    setAsking(roundedMedian(row, condition, row.year_end));
  }

  async function resolveVin() {
    setVinBusy(true);
    setVinError(null);
    try {
      const normalised = vin.trim().toUpperCase();
      const resolved = await api.resolveVin(normalised);
      setVinResult({
        vin: normalised,
        valid: true,
        warnings: resolved.warnings,
        decoded: resolved.decoded,
        cached: false,
      });
      setVehicle(resolved.vehicle);
      setVinAdhoc(resolved.adhoc);
      setVinUnavailable(false);
      const decodedYear = resolved.decoded.year ?? resolved.vehicle.year_end;
      setYear(decodedYear);
      setAsking(roundedMedian(resolved.vehicle, condition, decodedYear));
      setHistory(null);
      setCommunity(null);
      api
        .history(resolved.vehicle.id, decodedYear)
        .then(setHistory)
        .catch(() => setHistory(HISTORY_UNAVAILABLE));
      api
        .community(normalised)
        .then(setCommunity)
        .catch(() => setCommunity(null));
      setStep("start");
    } catch (err) {
      setVinResult(null);
      setVinError(err instanceof Error ? err.message : "Could not resolve that VIN.");
    } finally {
      setVinBusy(false);
    }
  }

  function continueWithoutVin() {
    if (vinReason.trim().length < 5 || !vinPlate) {
      setVinError("Record a reason (5+ characters) and attach a photo of the VIN plate or engine number.");
      return;
    }
    setVinUnavailable(true);
    setVinAdhoc(false);
    setVinResult(null);
    setVinError(null);
    setStep("start");
  }

  async function beginChecklist() {
    if (!vehicle) return;
    setBusy(true);
    setError(null);
    try {
      let rows: ChecklistItemOut[];
      try {
        const payload = await api.checklist(vehicle.id, persona);
        rows = payload.items;
        void cacheChecklist(vehicle.id, persona, rows);
      } catch {
        const cached = (await readChecklist(vehicle.id, persona)) as ChecklistItemOut[] | null;
        if (!cached) throw new Error("Checklist is not cached and the server is unreachable.");
        rows = cached;
      }
      setItems(rows);
      setAnswers({});
      setIndex(0);
      setStep("inspect");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load the checklist.");
    } finally {
      setBusy(false);
    }
  }

  function answer(status: Status) {
    if (!current) return;
    setAnswers((value) => ({ ...value, [current.id]: status }));
    setSources((value) => ({ ...value, [current.id]: "self" }));
    if (index < items.length - 1) {
      window.setTimeout(() => setIndex((value) => Math.min(value + 1, items.length - 1)), 160);
    }
  }

  async function analyzeBundle(bundleKey: string) {
    const files = evidenceFiles[bundleKey] ?? [];
    if (!files.length) return;
    setAnalysisBusy(bundleKey);
    setAnalysisError(null);
    try {
      const response = await api.analyzeEvidence(bundleKey, files);
      setEvidenceResults((value) => ({ ...value, [bundleKey]: response.suggestions }));
    } catch (err) {
      setAnalysisError(err instanceof Error ? err.message : "Analysis failed.");
    } finally {
      setAnalysisBusy(null);
    }
  }

  function applySuggestions(bundleKey: string) {
    const rows = evidenceResults[bundleKey];
    if (!rows) return;
    const byKey = new Map(items.map((item) => [item.item_key ?? "", item.id]));
    setAnswers((value) => {
      const next = { ...value };
      for (const suggestion of rows) {
        const id = byKey.get(suggestion.item_key);
        if (id) next[id] = suggestion.status;
      }
      return next;
    });
    setSources((value) => {
      const next = { ...value };
      for (const suggestion of rows) {
        const id = byKey.get(suggestion.item_key);
        if (id) next[id] = suggestion.source === "audio" ? "audio" : "image";
      }
      return next;
    });
    setEvidenceResults((value) => {
      const next = { ...value };
      delete next[bundleKey];
      return next;
    });
  }

  function setCapture(bundleKey: string, blobs: Blob[]) {
    (evidenceUrls[bundleKey] ?? []).forEach((url) => URL.revokeObjectURL(url));
    setEvidenceUrls((value) => ({ ...value, [bundleKey]: blobs.map((blob) => URL.createObjectURL(blob)) }));
    setEvidenceFiles((value) => ({ ...value, [bundleKey]: blobs }));
    setEvidenceResults((value) => {
      const next = { ...value };
      delete next[bundleKey];
      return next;
    });
    if (bundleKey === "cold_start") {
      if (audioUrl) URL.revokeObjectURL(audioUrl);
      setAudio(blobs[0] ?? null);
      setAudioUrl(blobs[0] ? URL.createObjectURL(blobs[0]) : null);
    }
    if (bundleKey === "cluster") {
      if (dashboardUrl) URL.revokeObjectURL(dashboardUrl);
      if (dashboardRunningUrl) URL.revokeObjectURL(dashboardRunningUrl);
      setDashboard(blobs[0] ?? null);
      setDashboardRunning(blobs[1] ?? null);
      setDashboardUrl(blobs[0] ? URL.createObjectURL(blobs[0]) : null);
      setDashboardRunningUrl(blobs[1] ? URL.createObjectURL(blobs[1]) : null);
    }
  }

  function addFiles(bundleKey: string, list: FileList | null) {
    if (!list || list.length === 0) return;
    const definition = bundles?.[bundleKey];
    const limit = definition?.kind === "audio" ? 1 : definition?.photos ?? 1;
    const current = evidenceFiles[bundleKey] ?? [];
    const room = Math.max(0, limit - current.length);
    const incoming = Array.from(list).slice(0, room);
    if (incoming.length === 0) return;
    setCapture(bundleKey, [...current, ...incoming]);
  }

  function bundleForItemKey(itemKey: string | null | undefined): [string, EvidenceBundle] | null {
    if (!bundles || !itemKey) return null;
    for (const entry of Object.entries(bundles)) {
      if (entry[1].items.includes(itemKey)) return entry;
    }
    return null;
  }

  function setItemCapture(itemId: string, list: FileList | null) {
    const blob = list?.[0];
    if (!blob) return;
    const old = itemUrls[itemId];
    if (old) URL.revokeObjectURL(old);
    setItemFiles((value) => ({ ...value, [itemId]: blob }));
    setItemUrls((value) => ({ ...value, [itemId]: URL.createObjectURL(blob) }));
    setItemSuggestions((value) => {
      const next = { ...value };
      delete next[itemId];
      return next;
    });
  }

  function clearItemCapture(itemId: string) {
    const old = itemUrls[itemId];
    if (old) URL.revokeObjectURL(old);
    setItemFiles((value) => {
      const next = { ...value };
      delete next[itemId];
      return next;
    });
    setItemUrls((value) => {
      const next = { ...value };
      delete next[itemId];
      return next;
    });
    setItemSuggestions((value) => {
      const next = { ...value };
      delete next[itemId];
      return next;
    });
  }

  async function analyzeItem(item: ChecklistItemOut, bundleKey: string) {
    const blob = itemFiles[item.id];
    if (!blob) return;
    setItemBusy(item.id);
    setAnalysisError(null);
    try {
      const response = await api.analyzeEvidence(bundleKey, [blob]);
      const match = response.suggestions.find((row) => row.item_key === item.item_key);
      if (!match) {
        setAnalysisError("That photo could not be matched to this checklist item.");
        return;
      }
      setItemSuggestions((value) => ({ ...value, [item.id]: match }));
    } catch (err) {
      setAnalysisError(err instanceof Error ? err.message : "Could not check that photo.");
    } finally {
      setItemBusy(null);
    }
  }

  function applyItemSuggestion(item: ChecklistItemOut) {
    const suggestion = itemSuggestions[item.id];
    if (!suggestion) return;
    setAnswers((value) => ({ ...value, [item.id]: suggestion.status }));
    setSources((value) => ({ ...value, [item.id]: suggestion.source }));
  }

  function fillAll() {
    setAnswers(Object.fromEntries(items.map((item) => [item.id, "pass" as Status])));
    setIndex(items.length - 1);
  }

  function acceptConsent(kind: "audio" | "photo") {
    setConsent(recordConsent({ [kind]: true }));
  }

  async function startRecording() {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false } });
      const mime = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"].find((type) =>
        typeof MediaRecorder !== "undefined" && MediaRecorder.isTypeSupported(type),
      );
      const recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };
      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        stream.getTracks().forEach((track) => track.stop());
        setCapture("cold_start", [blob]);
        setRecording(false);
      };
      recorder.start();
      recorderRef.current = recorder;
      setRecording(true);
      setSeconds(0);
      timerRef.current = setInterval(() => {
        setSeconds((value) => {
          if (value + 1 >= 15) {
            recorderRef.current?.stop();
            if (timerRef.current) clearInterval(timerRef.current);
            return 15;
          }
          return value + 1;
        });
      }, 1000);
    } catch {
      setError("Microphone access was refused. You can still grade from the checklist.");
    }
  }

  function stopRecording() {
    recorderRef.current?.stop();
    if (timerRef.current) clearInterval(timerRef.current);
  }

  async function submit() {
    if (!vehicle) return;
    setBusy(true);
    setError(null);
    const payload = Object.entries(answers).map(([item_id, status]) => ({
      item_id,
      status,
      source: sources[item_id] ?? "self",
    }));
    const consentRecord = {
      audio: consent.audio,
      photo: consent.photo,
      version: consent.version,
      acceptedAt: consent.acceptedAt,
    };
    const itemEvidence = items.flatMap((item) => {
      const blob = itemFiles[item.id];
      const bundle = bundleForItemKey(item.item_key);
      return blob && bundle ? [{ itemId: item.id, kind: bundle[1].kind, blob }] : [];
    });
    let serverError = false;
    try {
      if (!online) throw new Error("offline");
      const response = await api.grade({
        vehicleId: vehicle.id,
        condition,
        modelYear: year,
        askingPrice: asking,
        persona,
        answers: payload,
        vin: vinUnavailable ? null : vin.trim() || null,
        vinUnavailableReason: vinUnavailable ? vinReason : null,
        vinPhoto: vinUnavailable ? vinPlate : null,
        skipPrice: vinAdhoc,
        odometerValue: odometerError ? null : odometerValue,
        odometerUnit,
        audio,
        dashboard,
        dashboardRunning,
        consent: consentRecord,
        itemEvidence,
      });
      setResult({
        report: response.report,
        summary: response.ai_summary,
        script: response.negotiation_script,
        label: response.vehicle_label,
        median: response.market_median_ngn,
        offline: false,
        vinCheck: response.vin_check ?? null,
        verification: response.verification ?? null,
        integrity: response.integrity ?? null,
        inspectionId: response.inspection_id,
        launchOffer: response.paid === true && response.launch_offer === true,
        paid: response.paid === true,
        lockedFields: response.locked_fields ?? [],
        mileageFlag: response.mileage_flag ?? null,
      });
      await saveAudit({
        vehicleId: vehicle.id,
        vehicleLabel: response.vehicle_label,
        persona,
        condition,
        modelYear: year,
        askingPrice: asking,
        answers: payload,
        report: response.report,
        summary: response.ai_summary,
        script: response.negotiation_script,
        median: response.market_median_ngn,
        findings: localFindings,
        synced: true,
        savedAt: Date.now(),
      });
    } catch (err) {
      // Only a real network failure falls back to grading on the phone. A server error
      // (bad input, consent off, rate limit, paywall) is shown as an error, so it can
      // neither be mistaken for "offline" nor bypass the server's verdict gate.
      if (online && !isNetworkError(err)) {
        serverError = true;
        setError(err instanceof Error ? err.message : "Could not grade this car. Try again.");
        return;
      }
      setOnline(false);
      const report = gradeLocally({
        vehicle,
        condition,
        year,
        askingPrice: asking,
        items,
        answers,
        skipPrice: vinAdhoc,
        unverifiedDealbreakers: offlineUnverified.length > 0,
      });
      const copy = localScript(report, label, asking);
      setResult({
        report,
        summary: copy.summary,
        script: copy.script,
        label,
        median: marketMedian(vehicle, condition, year),
        offline: true,
        verification: {
          verified: offlineVerified,
          unverified: offlineUnverified,
          note: offlineUnverified.length
            ? `A+ requires media confirmation for: ${humanList(offlineUnverified)}.`
            : null,
        },
      });
      await saveAudit({
        vehicleId: vehicle.id,
        vehicleLabel: label,
        persona,
        condition,
        modelYear: year,
        askingPrice: asking,
        answers: payload,
        report,
        summary: copy.summary,
        script: copy.script,
        median: marketMedian(vehicle, condition, year),
        findings: localFindings,
        synced: false,
        savedAt: Date.now(),
        vin: vinUnavailable ? null : vin.trim() || null,
        vinUnavailableReason: vinUnavailable ? vinReason : null,
        skipPrice: vinAdhoc,
        odometerValue: odometerError ? null : odometerValue,
        odometerUnit,
        consent: consentRecord,
        media:
          audio || dashboard || dashboardRunning || (vinUnavailable && vinPlate)
            ? {
                audio: audio ?? undefined,
                dashboard: dashboard ?? undefined,
                dashboardRunning: dashboardRunning ?? undefined,
                vinPhoto: vinUnavailable && vinPlate ? vinPlate : undefined,
              }
            : undefined,
        itemEvidence: itemEvidence.length ? itemEvidence : undefined,
      });
    } finally {
      setBusy(false);
      // Stay on the evidence step so the buyer can read the error and try again.
      if (!serverError) setStep("verdict");
    }
  }

  function restart() {
    setStep("vin");
    setResult(null);
    setAnswers({});
    setItems([]);
    setIndex(0);
    setSources({});
    Object.values(evidenceUrls).flat().forEach((url) => URL.revokeObjectURL(url));
    setEvidenceFiles({});
    setEvidenceUrls({});
    setEvidenceResults({});
    Object.values(itemUrls).forEach((url) => URL.revokeObjectURL(url));
    setItemFiles({});
    setItemUrls({});
    setItemSuggestions({});
    setItemBusy(null);
    setAnalysisError(null);
    setAnalysisBusy(null);
    setAudio(null);
    setDashboard(null);
    setDashboardRunning(null);
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    if (dashboardUrl) URL.revokeObjectURL(dashboardUrl);
    if (dashboardRunningUrl) URL.revokeObjectURL(dashboardRunningUrl);
    setAudioUrl(null);
    setDashboardUrl(null);
    setDashboardRunningUrl(null);
    setError(null);
    setSeconds(0);
    setVin("");
    setVinResult(null);
    setVinError(null);
    setVinAdhoc(false);
    setVinUnavailable(false);
    setVinPlate(null);
    setHistory(null);
    setCommunity(null);
    setOdometer("");
    setOdometerUnit("km");
    setVehicle(null);
  }

  const findings = items
    .filter((item) => answers[item.id] === "fail" || answers[item.id] === "minor_wear")
    .map((item) => ({ item, status: answers[item.id] }));

  // Stored on the local audit so an offline verdict can be reopened later.
  const localFindings = findings.map(({ item, status }) => ({
    prompt: item.prompt,
    status: status as string,
    repair_cost_ngn: item.repair_cost_ngn,
  }));

  const mediaAllowed = me?.consents.processing?.granted !== false;

  // Offline fallback: the same A+ rule, based on where the answer came from.
  const offlineVerified = items
    .filter(
      (item) =>
        item.item_key &&
        MEDIA_CAPABLE_DEALBREAKERS.has(item.item_key) &&
        answers[item.id] === "pass" &&
        (sources[item.id] ?? "self") !== "self",
    )
    .map((item) => item.item_key as string);
  const offlineUnverified = items
    .filter(
      (item) =>
        item.item_key &&
        MEDIA_CAPABLE_DEALBREAKERS.has(item.item_key) &&
        answers[item.id] === "pass" &&
        (sources[item.id] ?? "self") === "self",
    )
    .map((item) => item.item_key as string);

  if (!authUser && !showApp) {
    if (showAuth && firebaseEnabled) {
      return (
        <main className="mx-auto min-h-screen max-w-3xl px-4 py-6">
          <button className="btn btn-ghost mb-4" type="button" onClick={() => setShowAuth(false)}>
            ← Back
          </button>
          <SignIn onSignedIn={() => void loadMe()} />
        </main>
      );
    }
    return (
      <main className="app-main app-main--public">
        <PublicLanding
          onStart={() => {
            if (firebaseEnabled) setShowAuth(true);
            else setShowApp(true);
          }}
          onLogin={() => {
            if (firebaseEnabled) setShowAuth(true);
            else setShowApp(true);
          }}
        />
      </main>
    );
  }

  if (!authReady) {
    return (
      <main className="mx-auto flex min-h-screen max-w-3xl items-center justify-center px-4">
        <BrandLoader label="Loading CheckMoto" />
      </main>
    );
  }

  if (meLoading) {
    return (
      <main className="mx-auto flex min-h-screen max-w-3xl items-center justify-center px-4">
        <BrandLoader label="Loading your account" />
      </main>
    );
  }

  if (meError) {
    return (
      <main className="mx-auto min-h-screen max-w-3xl px-4 py-6">
        <div className="card p-5 text-center">
          <p className="text-sm font-semibold">Your profile could not be loaded</p>
          <p className="muted mt-1 text-sm">{meError}</p>
          <button className="btn btn-primary mt-4" type="button" onClick={() => void loadMe()}>
            Try again
          </button>
        </div>
      </main>
    );
  }

  if (me && !me.onboarding_complete) {
    return (
      <main className="mx-auto min-h-screen max-w-3xl px-4 py-6">
        <Onboarding
          me={me}
          onComplete={(profile) => {
            setMe(profile);
            setPersona(profile.persona);
          }}
        />
      </main>
    );
  }

  return (
    <div className="app-shell">
      <aside className="desktop-sidebar" aria-label="Desktop navigation">
        <div className="flex items-center gap-3">
          <img src="/logo-mark.svg" alt="CheckMoto" width={36} height={36} className="brand-mark rounded-lg" />
          <div className="leading-tight">
            <p className="wordmark text-[15px]">
              Check<span>Moto</span>
            </p>
            <p className="muted text-xs uppercase tracking-[0.14em]">No scanner needed</p>
          </div>
        </div>

        <nav className="sidebar-nav">
          <button
            type="button"
            className="sidebar-link"
            data-active={tab === "inspect"}
            onClick={() => setTab("inspect")}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
              <path d="M4 12l2-5a3 3 0 0 1 3-2h6a3 3 0 0 1 3 2l2 5v5h-3a2 2 0 0 1-4 0H9a2 2 0 0 1-4 0H4z" strokeLinejoin="round" />
            </svg>
            Inspect
          </button>
          <button
            type="button"
            className="sidebar-link"
            data-active={tab === "verdicts"}
            onClick={() => setTab("verdicts")}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
              <path d="M7 3h10a2 2 0 0 1 2 2v16l-7-4-7 4V5a2 2 0 0 1 2-2z" strokeLinejoin="round" />
            </svg>
            Verdicts
          </button>
          <button
            type="button"
            className="sidebar-link"
            data-active={tab === "settings"}
            onClick={() => setTab("settings")}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
              <circle cx="12" cy="12" r="3" />
              <path d="M19 12a7 7 0 0 0-.1-1l2-1.6-2-3.4-2.4 1a7 7 0 0 0-1.7-1L14.5 3h-5l-.3 2.6a7 7 0 0 0-1.7 1l-2.4-1-2 3.4L5 10.9a7 7 0 0 0 0 2.2l-2 1.6 2 3.4 2.4-1a7 7 0 0 0 1.7 1l.3 2.6h5l.3-2.6a7 7 0 0 0 1.7-1l2.4 1 2-3.4-2-1.6c0-.3.1-.7.1-1z" strokeLinejoin="round" />
            </svg>
            Settings
          </button>
        </nav>

        <div className="mt-auto flex flex-col gap-2">
          <span className="chip" style={{ color: "var(--ready)" }}>
            <span className="dot" style={{ background: "var(--ready)" }} />
            Ofure engine
          </span>
          <a href="/privacy" className="sidebar-link">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
              <path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z" strokeLinejoin="round" />
              <path d="M9.5 12.2l1.8 1.8 3.4-3.6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            Privacy
          </a>
          <a href="/terms" className="sidebar-link">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
              <path d="M7 3h7l4 4v14H7z" strokeLinejoin="round" />
              <path d="M14 3v5h5M10 12h5M10 16h5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            Terms
          </a>
        </div>
      </aside>

      <main className="with-tabs app-main">
      <header className="mb-4 flex items-center justify-between">
        <div className="flex items-center gap-3 lg:hidden">
          <img src="/logo-mark.svg" alt="CheckMoto" width={40} height={40} className="brand-mark rounded-lg" />
          <div className="leading-tight">
            <p className="wordmark text-[17px]">
              Check<span>Moto</span>
            </p>
            <p className="muted hidden text-xs uppercase tracking-[0.14em] sm:block">No scanner needed</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span
            className="chip"
            aria-label={online ? "Online" : "Offline"}
            style={{ color: online ? "var(--ready)" : "var(--warning)" }}
          >
            <span className="dot" style={{ background: online ? "var(--ready)" : "var(--warning)" }} />
            <span className="chip-text">{online ? "Online" : "Offline"}</span>
          </span>
          <ThemeToggle />
          <a href="/privacy" className="icon-btn" aria-label="Privacy and consent" title="Privacy and consent">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8">
              <path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z" />
              <path d="M9.5 12.2l1.8 1.8 3.4-3.6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </a>
        </div>
      </header>

      {paymentNotice && (
        <div
          className="notice mb-4"
          role={paymentNotice.kind === "error" ? "alert" : "status"}
          style={
            paymentNotice.kind === "error"
              ? { borderColor: "var(--blocker)", color: "var(--blocker)" }
              : paymentNotice.kind === "ok"
                ? { borderColor: "var(--ready)", color: "var(--ready)" }
                : undefined
          }
        >
          <p>{paymentNotice.text}</p>
          {paymentNotice.kind === "error" && (
            <div className="mt-2 flex flex-wrap gap-2">
              <button className="btn" type="button" onClick={() => setPaymentAttempt((n) => n + 1)}>
                Try again
              </button>
              <a className="btn" href={SUPPORT_HREF} target="_blank" rel="noreferrer noopener">
                Contact support
              </a>
            </div>
          )}
          {paymentNotice.kind === "ok" && (
            <button className="btn mt-2" type="button" onClick={() => setPaymentNotice(null)}>
              Dismiss
            </button>
          )}
        </div>
      )}

      {tab === "verdicts" ? (
        <VerdictsPage
          online={online}
          onInspect={() => setTab("inspect")}
          openId={paymentOpenId}
          onOpened={() => setPaymentOpenId(null)}
          onBuyCredits={() => setTab("settings")}
        />
      ) : tab === "settings" ? (
        <SettingsPage
          online={online}
          me={me}
          onUpdate={(profile) => {
            setMe(profile);
            setPersona(profile.persona);
          }}
          onSignOut={() => {
            setMe(null);
            setAuthUser(null);
            setShowAuth(false);
            setShowApp(false);
          }}
        />
      ) : (
        <>
          {step !== "vin" && (
          <nav className="stepper mb-5" aria-label="Progress">
        {STEPS.map((row, i) => {
          const state = i < stepIndex ? "done" : i === stepIndex ? "active" : "todo";
          return (
            <div key={row.id} className="stepper-item" data-state={state}>
              <span className="stepper-dot">{i < stepIndex ? "✓" : i + 1}</span>
              <span className="stepper-label">{row.label}</span>
            </div>
          );
        })}
      </nav>
          )}

      {error && (
        <div className="notice mb-4" style={{ borderColor: "var(--warning)", color: "var(--warning)" }}>
          {error}
        </div>
      )}

      {step === "vin" && (
        <section className="flex flex-col gap-4">
          <div>
            <p className="eyebrow ink">Used-car inspection</p>
            <h1 className="mt-1 max-w-3xl text-3xl font-bold leading-[1.1] sm:text-4xl">
              Don&apos;t buy blind.
            </h1>
            <p className="muted mt-3 max-w-2xl text-sm leading-relaxed">
              Check the VIN free, grade the car with an 18-point inspection, and walk in with a Lagos
              repair estimate and a fair offer. No scanner needed.
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <span className="chip">Free VIN + recalls</span>
              <span className="chip">18-point check</span>
              <span className="chip">Lagos repair pricing</span>
              <span className="chip">Checklist works offline</span>
            </div>
          </div>

          <div className="card p-4">
            <h2 className="text-sm font-bold">Start with the VIN</h2>
            <p className="muted mb-3 mt-1 text-xs">
              A free decode and recall check. If the plate is missing, you can continue with a photo.
            </p>
            <label className="text-sm">
              <span className="muted mb-1 block text-xs">Vehicle identification number</span>
              <div className="flex gap-2">
                <input
                  id="vin-input"
                  className="input font-mono uppercase"
                  placeholder="17 characters"
                  maxLength={17}
                  autoComplete="off"
                  spellCheck={false}
                  onFocus={warmApi}
                  value={vin}
                  onChange={(event) => {
                    setVin(event.target.value.toUpperCase());
                    setVinError(null);
                  }}
                />
                <button
                  className="btn btn-primary shrink-0"
                  type="button"
                  disabled={vinBusy || vin.trim().length !== 17}
                  onClick={resolveVin}
                >
                  {vinBusy ? "Checking…" : "Check VIN"}
                </button>
              </div>
            </label>
            {vinBusy && (
              <p className="muted mt-2 text-xs" role="status">
                Checking with NHTSA. This can take up to 30 seconds on a slow connection.
              </p>
            )}
            {vinError && (
              <p className="mt-2 text-xs" style={{ color: "var(--blocker)" }} role="alert">
                {vinError}
              </p>
            )}
            <p className="muted mt-2 text-xs">
              We check the format and check digit, then decode the factory spec from the US NHTSA
              database. US and Canadian cars decode best. A failed decode on a Japanese or European
              import is not a red flag; a mismatch with the car in front of you is.
            </p>
          </div>

          <div className="card p-4">
            <h2 className="text-sm font-bold">Can&apos;t read the VIN?</h2>
            <p className="muted mt-1 text-xs leading-relaxed">
              If the plate is damaged or the seller refuses, record why and photograph the plate or engine
              number. The verdict will show the VIN as unverified.
            </p>
            <select className="input mt-2" value={vinReason} onChange={(event) => setVinReason(event.target.value)}>
              <option>Plate is unreadable</option>
              <option>Plate is missing</option>
              <option>Seller refused</option>
              <option>Vehicle is not here yet</option>
            </select>
            <input
              className="input mt-2"
              type="file"
              accept="image/*"
              capture="environment"
              disabled={!mediaAllowed}
              onChange={(event) => setVinPlate(event.target.files?.[0] ?? null)}
            />
            {!mediaAllowed && (
              <p className="mt-2 text-xs" style={{ color: "var(--warning)" }}>
                Photo upload is off for this account. Turn on photo analysis in Settings to use the
                plate photo.
              </p>
            )}
            {vinPlate && (
              <span className="chip mt-2" style={{ color: "var(--warning)" }}>
                Plate photo attached
              </span>
            )}
            <button
              className="btn mt-3 w-full"
              type="button"
              disabled={!mediaAllowed}
              onClick={continueWithoutVin}
            >
              Continue without a VIN
            </button>
          </div>
        </section>
      )}

      {step === "start" && (
        <section className="flex flex-col gap-4">
          <div>
            <p className="eyebrow ink">Step 1 · The car</p>
            <h1 className="mt-1 text-2xl font-bold">
              {vinResult
                ? `${vinResult.decoded.year ?? year} ${vinResult.decoded.make ?? ""} ${vinResult.decoded.model ?? ""}`.trim()
                : "Confirm the car"}
            </h1>
            <p className="muted mt-1 text-sm">
              Check the details, then start the 18-point inspection.
            </p>
          </div>

          <div>
            <div className="mb-2 flex items-baseline justify-between">
              <h2 className="text-sm font-bold">Your experience</h2>
              <span className="muted text-xs">Changes the wording, not the score</span>
            </div>
            <div className="grid grid-cols-3 gap-2">
              {PERSONAS.map((option) => (
                <button
                  key={option.id}
                  type="button"
                  onClick={() => setPersona(option.id)}
                  className="persona compact"
                  data-active={persona === option.id}
                  aria-pressed={persona === option.id}
                >
                  <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" strokeWidth="1.7">
                    <path d={option.icon} strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                  <span className="mt-1 block text-[12px] font-semibold leading-tight">{option.label}</span>
                  <span className="muted hidden text-xs sm:block">{option.blurb}</span>
                </button>
              ))}
            </div>
          </div>

          {vinUnavailable ? (
            <div className="notice" style={{ borderColor: "var(--blocker)", color: "var(--blocker)" }}>
              VIN unavailable: {vinReason}. The plate photo is attached at grading. This is a red flag the
              verdict will disclose.
            </div>
          ) : (
            vinResult && (
              <div className="card p-4">
                <p className="text-sm font-semibold">
                  {vinResult.decoded.year ?? "?"} {vinResult.decoded.make} {vinResult.decoded.model ?? ""}
                  {vinResult.decoded.trim ? ` ${vinResult.decoded.trim}` : ""}
                </p>
                <p className="muted text-xs">
                  {[
                    vinResult.decoded.displacement_l ? `${vinResult.decoded.displacement_l}L` : null,
                    vinResult.decoded.cylinders ? `${vinResult.decoded.cylinders} cyl` : null,
                    vinResult.decoded.fuel,
                    vinResult.decoded.drive,
                  ]
                    .filter(Boolean)
                    .join(" · ") || "—"}
                </p>
                <p className="mt-1 text-xs" style={{ color: vinAdhoc ? "var(--warning)" : "var(--ready)" }}>
                  {vinAdhoc
                    ? "Outside our 25-model price index — this grade will have no price benchmark."
                    : "VIN decoded. Check the year, condition and asking price below."}
                </p>
                {history && history.available === false && (
                  <p className="mt-2 text-xs" style={{ color: "var(--warning)" }}>
                    {history.note ?? HISTORY_UNAVAILABLE.note}
                  </p>
                )}
                {history && history.available !== false && (
                  <div className="mt-2 text-xs">
                    <p className="muted">
                      {history.recall_count} recalls · {history.complaint_count} complaints ·{" "}
                      {history.year ? `${history.year} model year · ` : ""}
                      {history.source}
                    </p>
                    <p className="muted mt-1">
                      Recalls and complaints cover every car of this make, model and year, not this
                      VIN. Ask the seller for proof that open recalls were fixed.
                    </p>
                    {history.recalls[0]?.summary && (
                      <p className="muted mt-1 line-clamp-2">{history.recalls[0].summary}</p>
                    )}
                    {history.note && (
                      <p className="mt-1" style={{ color: "var(--warning)" }}>
                        {history.note}
                      </p>
                    )}
                  </div>
                )}
                {community && <SeenBefore community={community} />}
                {vinResult.warnings.map((warning) => (
                  <p key={warning} className="mt-1 text-xs" style={{ color: "var(--warning)" }}>
                    {warning}
                  </p>
                ))}
                <button className="btn btn-ghost mt-2 text-xs" type="button" onClick={() => setStep("vin")}>
                  Change VIN
                </button>
              </div>
            )
          )}

          {!vinAdhoc && !vinResult && (
          <div className="card p-4">
            <div className="mb-3 flex items-baseline justify-between">
              <h2 className="text-sm font-bold">Which car?</h2>
              <span className="muted text-xs">{vehicles.length} in the catalogue</span>
            </div>
            <input
              className="input mb-3"
              placeholder="Search make or model, e.g. Camry"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
            <div className="car-list">
              {filtered.length === 0 && (
                <p className="muted p-3 text-sm">
                  {vehicles.length === 0 ? "No cars loaded. Check the API connection." : "No match. Try another name."}
                </p>
              )}
              {filtered.map((row) => (
                <button
                  key={row.id}
                  type="button"
                  onClick={() => chooseVehicle(row)}
                  className="car-row"
                  data-active={vehicle?.id === row.id}
                >
                  <span>
                    <strong>{row.make}</strong> {row.model}
                  </span>
                  <span className="muted text-xs">
                    {row.brand_tier.replace("_", " ")} · {row.year_start}–{row.year_end}
                  </span>
                </button>
              ))}
            </div>
          </div>
          )}

          {vehicle && (
            <div className="card p-4">
              <div className="grid gap-3 sm:grid-cols-3">
                <label className="text-sm">
                  <span className="muted mb-1 block text-xs">Condition</span>
                  <select
                    className="input"
                    value={condition}
                    onChange={(event) => {
                      const next = event.target.value as ConditionType;
                      // Keep the suggested price in step, unless the buyer typed their own.
                      if (vehicle && asking === roundedMedian(vehicle, condition, year)) {
                        setAsking(roundedMedian(vehicle, next, year));
                      }
                      setCondition(next);
                    }}
                  >
                    <option value="tokunbo">Tokunbo</option>
                    <option value="nigerian_used">Nigerian used</option>
                  </select>
                </label>
                <label className="text-sm">
                  <span className="muted mb-1 block text-xs">Model year</span>
                  <select className="input" value={year} onChange={(event) => setYear(Number(event.target.value))}>
                    {Array.from({ length: vehicle.year_end - vehicle.year_start + 1 }, (_, i) => vehicle.year_end - i).map((value) => (
                      <option key={value} value={value}>
                        {value}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="text-sm">
                  <span className="muted mb-1 block text-xs">Asking price</span>
                  <input
                    className="input"
                    type="number"
                    inputMode="numeric"
                    min={0}
                    step={100000}
                    value={asking}
                    onChange={(event) => setAsking(Number(event.target.value))}
                  />
                </label>
              </div>
              <div className="mt-3 grid grid-cols-[1fr_auto] items-end gap-2 sm:max-w-sm">
                <label className="min-w-0 text-sm">
                  <span className="muted mb-1 block text-xs">Odometer (optional)</span>
                  <input
                    className="input"
                    type="number"
                    inputMode="numeric"
                    min={0}
                    placeholder="e.g. 61000"
                    value={odometer}
                    aria-invalid={odometerError ? true : undefined}
                    aria-describedby="odometer-hint"
                    onChange={(event) => setOdometer(event.target.value)}
                  />
                </label>
                <select
                  className="input"
                  style={{ width: "auto" }}
                  aria-label="Odometer unit"
                  value={odometerUnit}
                  onChange={(event) => setOdometerUnit(event.target.value as OdometerUnit)}
                >
                  <option value="km">km</option>
                  <option value="mi">miles</option>
                </select>
              </div>
              <p
                id="odometer-hint"
                className="mt-1 text-xs"
                style={{ color: odometerError ? "var(--blocker)" : undefined }}
                role={odometerError ? "alert" : undefined}
              >
                {odometerError ?? <span className="muted">Helps the next buyer spot a clocked car.</span>}
              </p>
              <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
                <p className="muted text-xs">
                  {vinAdhoc
                    ? "Price benchmark unavailable for this model"
                    : `${naira.format(asking)} asked · median ${naira.format(marketMedian(vehicle, condition, year))}`}
                </p>
                <button className="btn btn-primary flex-1 sm:flex-none" type="button" disabled={busy || Boolean(odometerError) || (!vinAdhoc && asking <= 0)} onClick={beginChecklist}>
                  {busy ? "Loading…" : "Start inspection"}
                </button>
              </div>
            </div>
          )}
        </section>
      )}

      {step === "inspect" && current && (
        <section className="flex flex-col gap-3">
          <h1 className="sr-only">Inspection question {index + 1} of {items.length}</h1>
          <div className="flex items-center justify-between">
            <button type="button" className="btn btn-ghost" onClick={() => setStep("start")}>
              ← Exit
            </button>
            <span className="muted text-xs">
              {index + 1} of {items.length} · {CATEGORY_LABEL[current.category] ?? current.category}
            </span>
          </div>

          <div className="seg" aria-hidden>
            {items.map((item, i) => (
              <span key={item.id} data-state={answers[item.id] ? "done" : i === index ? "active" : "todo"} />
            ))}
          </div>

          <div className="card question p-5">
            <div className="mb-3 flex items-center justify-between gap-3">
              <span className="eyebrow ink">{CATEGORY_LABEL[current.category] ?? current.category}</span>
              {current.is_dealbreaker && <span className="pill-danger">Must pass</span>}
            </div>
            <p className="question-text">{current.prompt}</p>
            {pastFinding && (
              <p className="mt-2 text-xs font-semibold" style={{ color: "var(--warning)" }}>
                {findingLine(pastFinding)}
              </p>
            )}
            {sources[current.id] && sources[current.id] !== "self" && (
              <p className="mt-2 text-xs" style={{ color: "var(--ready)" }}>
                Media-checked by {sources[current.id]}.
              </p>
            )}

            <div className="mt-5 grid grid-cols-2 gap-2">
              {(["pass", "minor_wear", "fail", "unsure"] as Status[]).map((status) => (
                <button
                  key={status}
                  type="button"
                  className="option"
                  data-kind={status}
                  data-active={answers[current.id] === status}
                  onClick={() => answer(status)}
                  aria-pressed={answers[current.id] === status}
                >
                  <span className="option-label">{STATUS_COPY[persona][status].label}</span>
                  <span className="option-hint">{STATUS_COPY[persona][status].hint}</span>
                </button>
              ))}
            </div>

            {mediaAllowed && currentBundle && (
              <div className="item-evidence">
                <div className="flex items-center justify-between gap-2">
                  <p className="eyebrow ink">Evidence for this check</p>
                  <span className="muted text-xs uppercase tracking-wide">
                    {currentBundle[1].kind === "audio" ? "Audio" : "Photo"}
                  </span>
                </div>
                {(currentBundle[1].kind === "audio" ? !consent.audio : !consent.photo) ? (
                  <p className="muted mt-1 text-xs">
                    Turn on {currentBundle[1].kind === "audio" ? "engine audio" : "photo"} analysis in Settings
                    to attach evidence here.
                  </p>
                ) : (
                  <>
                    <div className="mt-2 flex flex-wrap items-center gap-2">
                      <FilePicker
                        accept={currentBundle[1].kind === "audio" ? "audio/*" : "image/*"}
                        capture={currentBundle[1].kind === "image" ? "environment" : undefined}
                        label={
                          itemFiles[current.id]
                            ? "Replace evidence"
                            : currentBundle[1].kind === "audio"
                              ? "Attach audio"
                              : "Take photo"
                        }
                        onPick={(list) => setItemCapture(current.id, list)}
                      />
                      {itemFiles[current.id] && (
                        <>
                          <button
                            className="btn text-xs"
                            type="button"
                            disabled={itemBusy === current.id}
                            onClick={() => void analyzeItem(current, currentBundle[0])}
                          >
                            {itemBusy === current.id ? "Checking…" : "Check this answer"}
                          </button>
                          <button
                            className="btn btn-ghost text-xs"
                            type="button"
                            onClick={() => clearItemCapture(current.id)}
                          >
                            Remove
                          </button>
                        </>
                      )}
                    </div>

                    {currentItemUrl && currentBundle[1].kind === "image" && (
                      <img src={currentItemUrl} alt="Evidence for this check" className="item-thumb" />
                    )}
                    {currentItemUrl && currentBundle[1].kind === "audio" && (
                      <audio controls src={currentItemUrl} className="mt-2 h-9" />
                    )}

                    {currentSuggestion && (
                      <div className="item-suggestion">
                        <p className="text-xs">
                          Media suggests <strong>{statusWord(currentSuggestion.status)}</strong> ·{" "}
                          {Math.round(currentSuggestion.confidence * 100)}%
                        </p>
                        <p className="muted mt-1 text-xs">{currentSuggestion.rationale}</p>
                        <div className="mt-2 flex gap-2">
                          <button
                            className="btn btn-primary text-xs"
                            type="button"
                            onClick={() => applyItemSuggestion(current)}
                          >
                            Use this answer
                          </button>
                          <button
                            className="btn text-xs"
                            type="button"
                            onClick={() =>
                              setItemSuggestions((value) => {
                                const next = { ...value };
                                delete next[current.id];
                                return next;
                              })
                            }
                          >
                            Dismiss
                          </button>
                        </div>
                      </div>
                    )}
                    {itemFiles[current.id] && (
                      <p className="muted mt-2 text-xs">
                        Used for this check only. It is deleted as soon as the verdict is saved.
                      </p>
                    )}
                  </>
                )}
              </div>
            )}
          </div>

          <div className="flex items-center justify-between">
            <button
              type="button"
              className="btn btn-ghost"
              disabled={index === 0}
              onClick={() => setIndex((value) => Math.max(0, value - 1))}
            >
              Back
            </button>
            <div className="flex items-center gap-2">
              {demoMode && (
                <button type="button" className="btn btn-ghost text-xs" onClick={fillAll}>
                  Fill demo answers
                </button>
              )}
              <button
                type="button"
                className="btn btn-primary"
                disabled={!complete}
                onClick={() => setStep("evidence")}
              >
                {complete ? "Evidence →" : `${answeredCount}/${items.length} answered`}
              </button>
            </div>
          </div>
        </section>
      )}

      {step === "evidence" && (
        <section className="flex flex-col gap-4">
          <div>
            <p className="eyebrow ink">Optional verification</p>
            <h1 className="mt-1 text-2xl font-bold">Back up your answers</h1>
            <p className="muted mt-1 text-sm">
              One capture can check several answers. Without media, a passed critical check caps the grade at A.
            </p>
          </div>

          {mediaAllowed && (!consent.audio || !consent.photo) && (
            <div className="grid gap-3 sm:grid-cols-2">
              {!consent.audio && (
                <ConsentCard
                  title="Allow engine audio analysis"
                  body="A clip is sent to our analyser to listen for knocks and rattles. It is used for this inspection only and deleted as soon as the verdict is saved. You can decline and still get a grade."
                  onAccept={() => acceptConsent("audio")}
                />
              )}
              {!consent.photo && (
                <ConsentCard
                  title="Allow photo analysis"
                  body="Photos are checked for visible condition. They are used for this inspection only and deleted as soon as the verdict is saved. You can decline and still get a grade."
                  onAccept={() => acceptConsent("photo")}
                />
              )}
            </div>
          )}

          {!mediaAllowed ? (
            <div className="notice" style={{ borderColor: "var(--warning)", color: "var(--warning)" }}>
              Media analysis is off for this account. You can still get a verdict from the checklist, or turn
              media on in Settings.
            </div>
          ) : bundles ? (
            <>
              {Object.entries(bundles).map(([bundleKey, definition]) => {
                const files = evidenceFiles[bundleKey] ?? [];
                const urls = evidenceUrls[bundleKey] ?? [];
                const rows = evidenceResults[bundleKey];
                const isBusy = analysisBusy === bundleKey;
                const needsConsent = definition.kind === "audio" ? !consent.audio : !consent.photo;
                const mediaChecked = definition.items.filter((key) => {
                  const item = items.find((row) => row.item_key === key);
                  return item ? Boolean(sources[item.id] && sources[item.id] !== "self") : false;
                }).length;

                return (
                  <div className="card p-4" key={bundleKey}>
                    <div className="mb-1 flex items-center justify-between gap-3">
                      <h2 className="text-sm font-bold">{definition.title}</h2>
                      <span
                        className="chip"
                        style={{ color: mediaChecked > 0 ? "var(--ready)" : undefined }}
                      >
                        {mediaChecked}/{definition.items.length} verified
                      </span>
                    </div>
                    <p className="muted mb-3 text-sm">{definition.hint}</p>

                    <ul className="mb-3 flex flex-col gap-1">
                      {definition.items.map((key) => {
                        const item = items.find((row) => row.item_key === key);
                        const status = item ? answers[item.id] : undefined;
                        const source = item ? sources[item.id] : undefined;
                        return (
                          <li key={key} className="flex items-baseline justify-between gap-2 text-xs">
                            <span className="muted">{item?.prompt ?? humanKey(key)}</span>
                            <span
                              style={{
                                color: source && source !== "self" ? "var(--ready)" : undefined,
                                whiteSpace: "nowrap",
                              }}
                            >
                              {status ? statusWord(status) : "Not answered"}
                              {source && source !== "self" ? ` · ${source === "audio" ? "audio" : "photo"} check` : ""}
                            </span>
                          </li>
                        );
                      })}
                    </ul>

                    {needsConsent ? (
                      <p className="muted text-xs">
                        Accept {definition.kind === "audio" ? "engine audio" : "photo"} analysis above to check
                        this bundle.
                      </p>
                    ) : (
                      <div className="flex flex-col gap-3">
                        <div className="flex flex-wrap items-center gap-2">
                          {definition.kind === "audio" ? (
                            <>
                              {!recording ? (
                                <button className="btn" type="button" onClick={startRecording}>
                                  {files.length ? "Record again" : "Record 15 seconds"}
                                </button>
                              ) : (
                                <button
                                  className="btn"
                                  type="button"
                                  onClick={stopRecording}
                                  style={{ borderColor: "var(--blocker)" }}
                                >
                                  Stop · {15 - seconds}s
                                </button>
                              )}
                              {recording && <span className="pill-danger">Recording</span>}
                              <FilePicker
                                accept="audio/*"
                                label={files.length ? "Replace recording" : "Upload a recording"}
                                onPick={(list) => addFiles(bundleKey, list)}
                              />
                            </>
                          ) : (
                            <FilePicker
                              accept="image/*"
                              multiple={(definition.photos ?? 1) > 1}
                              capture="environment"
                              label={files.length ? "Add photo" : definition.photos && definition.photos > 1 ? "Take photos" : "Take photo"}
                              onPick={(list) => addFiles(bundleKey, list)}
                            />
                          )}
                          {files.length > 0 && (
                            <button className="btn btn-ghost text-xs" type="button" onClick={() => setCapture(bundleKey, [])}>
                              Clear
                            </button>
                          )}
                          <span className="muted text-xs">
                            {files.length}/{definition.kind === "audio" ? 1 : definition.photos ?? 1} attached
                          </span>
                        </div>

                        {definition.kind === "audio" && urls[0] && (
                          <audio controls src={urls[0]} className="h-9" />
                        )}
                        {definition.kind === "image" && urls.length > 0 && (
                          <div className="flex flex-wrap gap-2">
                            {urls.map((url, i) => (
                              <img
                                key={url}
                                src={url}
                                alt={`${definition.title} ${i + 1}`}
                                className="h-20 w-28 rounded-lg object-cover"
                              />
                            ))}
                          </div>
                        )}

                        <div className="action-row">
                          <button
                            className="btn"
                            type="button"
                            disabled={files.length === 0 || isBusy}
                            onClick={() => void analyzeBundle(bundleKey)}
                          >
                            {isBusy ? "Analysing…" : "Check for me"}
                          </button>
                          <span className="muted text-xs">The suggestion is advisory; you apply it.</span>
                        </div>
                      </div>
                    )}

                    {rows && rows.length > 0 && (
                      <div className="mt-3 rounded-lg p-3" style={{ background: "var(--surface-muted)" }}>
                        <h3 className="mb-1 text-xs font-bold uppercase tracking-wide">Suggested answers</h3>
                        <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
                          {rows.map((suggestion) => {
                            const item = items.find((row) => row.item_key === suggestion.item_key);
                            return (
                              <li key={suggestion.item_key} className="py-2 text-sm">
                                <p>{item?.prompt ?? humanKey(suggestion.item_key)}</p>
                                <p className="muted text-xs">
                                  {statusWord(suggestion.status)} ·{" "}
                                  {Math.round(suggestion.confidence * 100)}% · {suggestion.rationale}
                                </p>
                              </li>
                            );
                          })}
                        </ul>
                        <div className="mt-2 flex gap-2">
                          <button className="btn btn-primary text-xs" type="button" onClick={() => applySuggestions(bundleKey)}>
                            Apply these answers
                          </button>
                          <button
                            className="btn text-xs"
                            type="button"
                            onClick={() =>
                              setEvidenceResults((value) => {
                                const next = { ...value };
                                delete next[bundleKey];
                                return next;
                              })
                            }
                          >
                            Dismiss
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </>
          ) : (
            <RowsSkeleton rows={2} />
          )}

          {analysisError && (
            <div className="notice" style={{ borderColor: "var(--warning)", color: "var(--warning)" }}>
              {analysisError}
            </div>
          )}

          <div className="notice">
            Audio and photos are optional. Answers alone are enough for a grade. Read the{" "}
            <a className="link" href="/privacy">
              privacy notice
            </a>
            .
          </div>

          <div className="flex gap-2">
            <button className="btn flex-1" type="button" onClick={() => setStep("inspect")}>
              Back
            </button>
            <button className="btn btn-primary flex-1" type="button" onClick={submit} disabled={busy}>
              {busy ? "Grading…" : "Get the verdict"}
            </button>
          </div>
        </section>
      )}

      {step === "verdict" && result && (
        <VerdictScreen
          result={result}
          findings={findings.map(({ item, status }) => ({
            prompt: item.prompt,
            status,
            repair_cost_ngn: item.repair_cost_ngn,
          }))}
          onNew={restart}
          onUnlocked={async () => {
            if (!result.inspectionId) return;
            const id = result.inspectionId;
            const [{ viewFromDetail }, detail] = await Promise.all([import("./VerdictScreen"), api.inspection(id)]);
            setResult(viewFromDetail(detail, id));
          }}
          onBuyCredits={() => setTab("settings")}
          saved
        />
      )}
        </>
      )}

      <nav className="tabbar" aria-label="Main">
        <button type="button" className="tab" data-active={tab === "inspect"} onClick={() => setTab("inspect")}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
            <path d="M4 12l2-5a3 3 0 0 1 3-2h6a3 3 0 0 1 3 2l2 5v5h-3a2 2 0 0 1-4 0H9a2 2 0 0 1-4 0H4z" strokeLinejoin="round" />
          </svg>
          Inspect
        </button>
        <button type="button" className="tab" data-active={tab === "verdicts"} onClick={() => setTab("verdicts")}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
            <path d="M7 3h10a2 2 0 0 1 2 2v16l-7-4-7 4V5a2 2 0 0 1 2-2z" strokeLinejoin="round" />
          </svg>
          Verdicts
        </button>
        <button type="button" className="tab" data-active={tab === "settings"} onClick={() => setTab("settings")}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
            <circle cx="12" cy="12" r="3" />
            <path d="M19 12a7 7 0 0 0-.1-1l2-1.6-2-3.4-2.4 1a7 7 0 0 0-1.7-1L14.5 3h-5l-.3 2.6a7 7 0 0 0-1.7 1l-2.4-1-2 3.4L5 10.9a7 7 0 0 0 0 2.2l-2 1.6 2 3.4 2.4-1a7 7 0 0 0 1.7 1l.3 2.6h5l.3-2.6a7 7 0 0 0 1.7-1l2.4 1 2-3.4-2-1.6c0-.3.1-.7.1-1z" strokeLinejoin="round" />
          </svg>
          Settings
        </button>
      </nav>
      </main>
    </div>
  );
}

// Launch promo: true only when the API says the offer is open. Any failure hides the copy.
function usePromo(): boolean {
  const [active, setActive] = useState(false);
  useEffect(() => {
    let cancelled = false;
    api
      .promo()
      .then((promo) => {
        if (!cancelled) setActive(promo.active === true);
      })
      .catch(() => {
        if (!cancelled) setActive(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);
  return active;
}

function MarketingHero({ promoActive }: { promoActive: boolean }) {
  const [evidence, setEvidence] = useState(false);
  return (
    <section className="marketing-hero">
      <div className="marketing-hero-copy">
        <span className="hero-kicker">
          {promoActive ? "Free VIN check · First verdict free" : "Free VIN check · You keep the file"}
        </span>
        <h1>
          Know the car.
          <br />
          <span>Know the price.</span>
        </h1>
        <p>
          You do the 18 checks. CheckMoto turns your answers into a grade, a Lagos repair estimate
          and a fair offer — a file that is yours, saved, and yours to keep.
        </p>
        <div className="hero-actions">
          <a className="btn btn-primary" href="#vin-preview">
            Check VIN
          </a>
          <a className="btn" href="#how">
            See how it works
          </a>
        </div>
        <ul className="hero-trust" aria-label="What you need">
          <li>No scanner needed</li>
          <li>No card to start</li>
          <li>Checklist works offline</li>
          <li>Your file stays yours</li>
        </ul>
      </div>

      <div className="marketing-hero-visual" aria-label="Illustrative sample verdict">
        <div className="verdict-preview">
          <div className="verdict-preview-head">
            <div>
              <p className="vp-eyebrow">Illustrative sample</p>
              <p className="vp-car">2015 Toyota Camry</p>
              <p className="vp-meta">Tokunbo · Lagos</p>
            </div>
            <div key={evidence ? "with" : "without"} className="vp-grade sample-swap">
              <span>{evidence ? "A+" : "A"}</span>
              <span>{evidence ? "97" : "94"}</span>
            </div>
          </div>

          <div className="vp-toggle" role="group" aria-label="Sample evidence state">
            <button type="button" aria-pressed={!evidence} onClick={() => setEvidence(false)}>
              Answers only
            </button>
            <button type="button" aria-pressed={evidence} onClick={() => setEvidence(true)}>
              With evidence
            </button>
          </div>

          <div className="vp-stats">
            <div>
              <span>Repairs</span>
              <strong>None</strong>
            </div>
            <div>
              <span>Fair offer</span>
              <strong>₦7.4m</strong>
            </div>
          </div>

          <div className="vp-risk">
            <span>Asking ₦7.9m</span>
            <strong>₦500k above fair</strong>
          </div>

          <div className="vp-checks">
            <div>
              <span className="vp-dot ok" />
              Engine and sound
              <span>Clear</span>
            </div>
            <div>
              <span className="vp-dot ok" />
              Dashboard warning lights
              <span>Clear</span>
            </div>
            <div>
              <span className="vp-dot ok" />
              Flood and interior
              <span>Clear</span>
            </div>
          </div>

          <p key={evidence ? "with" : "without"} className="vp-footer sample-swap">
            {evidence
              ? "A+ 97 confirmed by the engine recording and dashboard photos. The price is still ₦500k above the fair offer."
              : "A 94 until the engine recording and dashboard photos confirm it. The price is already ₦500k above the fair offer."}
          </p>
        </div>
      </div>
    </section>
  );
}

const SECTION_LINKS: [string, string][] = [
  ["#problem", "Why CheckMoto"],
  ["#how", "How it works"],
  ["#your-file", "Your file"],
  ["#what-you-get", "What you get"],
  ["#pricing", "Pricing"],
  ["#faq", "FAQ"],
];

/** Phone-only section menu. A native disclosure that opens in place (not an overlay),
 * closes on Escape and after a link is chosen. */
function SectionsMenu({ onLogin }: { onLogin: () => void }) {
  const ref = useRef<HTMLDetailsElement>(null);
  const close = () => {
    if (ref.current) ref.current.open = false;
  };
  return (
    <details
      ref={ref}
      className="sections-menu"
      onKeyDown={(event) => {
        if (event.key === "Escape" && ref.current?.open) {
          close();
          ref.current.querySelector("summary")?.focus();
        }
      }}
    >
      <summary className="btn btn-ghost" aria-label="Page sections">
        Menu <span className="menu-caret" aria-hidden="true">▾</span>
      </summary>
      <nav className="sections-menu-panel" aria-label="Homepage sections">
        {SECTION_LINKS.map(([href, label]) => (
          <a key={href} href={href} onClick={close}>
            {label}
          </a>
        ))}
        <button
          type="button"
          className="sections-menu-login"
          onClick={() => {
            close();
            onLogin();
          }}
        >
          Log in
        </button>
      </nav>
    </details>
  );
}

function PublicLanding({
  onStart,
  onLogin,
}: {
  onStart: () => void;
  onLogin: () => void;
}) {
  const promoActive = usePromo();
  return (
    <section className="flex flex-col gap-4">
      <header className="public-nav">
        <a href="/" className="flex shrink-0 items-center gap-3">
          <img src="/logo-mark.svg" alt="CheckMoto" width={40} height={40} className="brand-mark rounded-lg" />
          <div className="leading-tight">
            <p className="wordmark text-[17px]">
              Check<span>Moto</span>
            </p>
            <p className="muted hidden text-xs uppercase tracking-[0.14em] sm:block">No scanner needed</p>
          </div>
        </a>

        <nav className="public-nav-links" aria-label="Homepage sections">
          {SECTION_LINKS.map(([href, label]) => (
            <a key={href} href={href}>
              {label}
            </a>
          ))}
        </nav>

        <div className="public-nav-actions">
          <SectionsMenu onLogin={onLogin} />
          <ThemeToggle />
          <button className="btn btn-ghost nav-login whitespace-nowrap text-sm" type="button" onClick={onLogin}>
            Log in
          </button>
          <a className="btn btn-primary nav-cta whitespace-nowrap text-sm" href="#vin-preview">
            Check VIN
          </a>
        </div>
      </header>

      <MarketingHero promoActive={promoActive} />

      {/* Every figure here is a fact about the product, not a usage claim. */}
      <dl className="hero-facts">
        <div>
          <dt>Checks</dt>
          <dd>
            <strong>18</strong>
            <span>engine, gearbox, suspension, electrics, body and flood</span>
          </dd>
        </div>
        <div>
          <dt>Price benchmarks</dt>
          <dd>
            <strong>25</strong>
            <span>popular models, tokunbo and Nigerian used</span>
          </dd>
        </div>
        <div>
          <dt>Grade</dt>
          <dd>
            <strong>A+ to F</strong>
            <span>with the reasons listed</span>
          </dd>
        </div>
        <div>
          <dt>Repairs</dt>
          <dd>
            <strong>₦</strong>
            <span>repair estimates in naira for Lagos, by brand</span>
          </dd>
        </div>
      </dl>

      <HomeSections onStart={onStart} promoActive={promoActive} />
    </section>
  );
}

function bodyStyle(bodyClass?: string | null): { key: string; label: string } {
  const value = (bodyClass || "").toLowerCase();
  if (/suv|sport utility|crossover|utility/.test(value)) return { key: "suv", label: "SUV" };
  if (/pickup|truck/.test(value)) return { key: "pickup", label: "pickup" };
  if (/hatchback|liftback/.test(value)) return { key: "hatchback", label: "hatchback" };
  if (/coupe|convertible|roadster/.test(value)) return { key: "coupe", label: "coupe" };
  if (/van|minivan|wagon|passenger/.test(value)) return { key: "van", label: "van" };
  return { key: "sedan", label: "sedan" };
}

function CarSilhouette({
  bodyClass,
  className,
  style,
}: {
  bodyClass?: string | null;
  className?: string;
  style?: CSSProperties;
}) {
  const styleInfo = bodyStyle(bodyClass);
  const body = (() => {
    switch (styleInfo.key) {
      case "suv":
        return (
          <>
            <path d="M16 62c0-6 3-10 10-12l24-5 14-12c4-4 9-6 15-6h62c7 0 12 2 17 7l16 16 30 4c7 1 10 5 10 11v5H16z" />
            <path d="M80 28h64l16 16H70z" />
          </>
        );
      case "pickup":
        return (
          <>
            <path d="M16 62c0-6 3-10 10-11l28-3 6-14c2-4 5-6 9-6h34c4 0 7 2 8 6l6 12h44l34 4c8 1 12 5 12 11v5H16z" />
            <path d="M72 30h30l5 12H66z" />
            <path d="M120 34h82" />
          </>
        );
      case "hatchback":
        return (
          <>
            <path d="M18 62c0-7 4-12 11-14l28-6 18-14c4-3 8-4 13-4h38c7 0 12 2 17 6l22 18 34 4c7 1 11 5 11 12v4H18z" />
            <path d="M90 26h42l18 16H76z" />
          </>
        );
      case "coupe":
        return (
          <>
            <path d="M18 64c0-8 5-13 13-15l30-6 26-12c5-2 10-3 15-3h30c6 0 11 1 15 5l26 20 24 4c7 1 11 5 11 12v3H18z" />
            <path d="M92 30h40l18 16H80z" />
          </>
        );
      case "van":
        return (
          <>
            <path d="M18 62c0-7 3-11 10-13l18-4 8-16c2-4 6-6 11-6h94c8 0 13 3 18 8l24 22 18 3c7 1 11 5 11 12v4H18z" />
            <path d="M70 28h34l10 16H56z" />
            <path d="M118 28h54l18 16h-72z" />
          </>
        );
      default:
        return (
          <>
            <path d="M18 64c0-8 4-13 12-15l30-7 22-12c5-3 10-4 15-4h48c8 0 14 2 20 7l18 14 30 5c8 2 12 6 12 13v4H18z" />
            <path d="M92 30h54l20 16H82z" />
          </>
        );
    }
  })();

  return (
    <svg
      viewBox="0 0 240 96"
      className={className}
      style={style}
      fill="none"
      stroke="currentColor"
      strokeWidth={2.4}
      strokeLinecap="round"
      strokeLinejoin="round"
      role="img"
      aria-label={`Illustration of a ${styleInfo.label}, not this car`}
    >
      {body}
      <circle cx="58" cy="66" r="11" />
      <circle cx="58" cy="66" r="4" />
      <circle cx="188" cy="66" r="11" />
      <circle cx="188" cy="66" r="4" />
    </svg>
  );
}

function VinPreview({ onStart }: { onStart: () => void }) {
  const [vin, setVin] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<VinPreview | null>(null);

  async function submit() {
    const value = vin.replace(/\s+/g, "").toUpperCase();
    if (value.length !== 17) {
      setError(
        value.includes("-") || (value.length >= 9 && value.length <= 12)
          ? "That looks like a Japanese frame number. We can only check 17-character VINs for now; you can still inspect the car and photograph the plate."
          : "A VIN is exactly 17 characters.",
      );
      return;
    }
    setBusy(true);
    setError(null);
    try {
      setData(await api.preview(value));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not check that VIN. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-4">
      <form
        className="vin-preview-form"
        onSubmit={(event) => {
          event.preventDefault();
          void submit();
        }}
      >
        <label className="sr-only" htmlFor="preview-vin">
          Vehicle identification number
        </label>
        <input
          id="preview-vin"
          className="input font-mono"
          value={vin}
          maxLength={20}
          autoComplete="off"
          spellCheck={false}
          onFocus={warmApi}
          placeholder="17-character VIN"
          onChange={(event) => {
            setVin(event.target.value.toUpperCase());
            setError(null);
          }}
        />
        <button className="btn btn-primary whitespace-nowrap" type="submit" disabled={busy}>
          {busy ? "Checking…" : "Preview report"}
        </button>
      </form>
      <p className="muted mx-auto mt-2 max-w-md text-sm">
        The preview tells you what the car is. The verdict tells you what to pay. This preview
        cannot be saved or downloaded; the grade and offer come from the inspection.
      </p>
      {busy && (
        <>
          <p className="muted mt-2 text-xs" role="status">
            Checking with NHTSA. This can take up to 30 seconds on a slow connection.
          </p>
          <VinPreviewSkeleton />
        </>
      )}
      {error && (
        <p className="mt-2 text-xs" style={{ color: "var(--blocker)" }} role="alert">
          {error}
        </p>
      )}

      {data && (
        <div key={data.vin} className="card result-enter mx-auto mt-3 max-w-xl p-4 text-left">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p className="eyebrow ink">VIN preview</p>
              <p className="mt-1 text-base font-bold">{data.valid ? data.label : "VIN not recognised"}</p>
              <p className="muted font-mono text-xs">{data.vin}</p>
            </div>
            <span className="chip" style={{ color: "var(--ready)" }}>
              Free facts
            </span>
          </div>

          {data.valid && (
            <div
              className="mt-3 flex items-center gap-3 rounded-lg p-3"
              style={{ background: "var(--surface-muted)" }}
            >
              <CarSilhouette
                bodyClass={data.decoded.body_class}
                className="h-16 w-32 shrink-0"
                style={{ color: "var(--muted)" }}
              />
              <p className="muted text-xs leading-relaxed">
                Illustration of a {bodyStyle(data.decoded.body_class).label} — not this car. Photos
                come from the inspection.
              </p>
            </div>
          )}

          {!data.valid && (
            <p className="mt-2 text-xs" style={{ color: "var(--blocker)" }}>
              {data.warnings.join(" ") || "That VIN did not pass the format check."}
            </p>
          )}

          {data.valid && data.warnings.length > 0 && (
            <p className="mt-2 text-xs" style={{ color: "var(--warning)" }}>
              {data.warnings.join(" ")}
            </p>
          )}

          {data.valid && (
            <>
              {data.history && data.history.available !== false ? (
                <>
                  <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
                    <div className="rounded-lg p-3" style={{ background: "var(--surface-muted)" }}>
                      <span className="muted block">US recalls</span>
                      <strong className="font-mono">{data.history.recall_count}</strong>
                    </div>
                    <div className="rounded-lg p-3" style={{ background: "var(--surface-muted)" }}>
                      <span className="muted block">US owner complaints</span>
                      <strong className="font-mono">{data.history.complaint_count}</strong>
                    </div>
                  </div>
                  <p className="muted mt-2 text-xs">
                    For every {data.history.year ?? ""} car of this model, not this VIN.
                    {data.history.recalls[0]?.component ? ` Top recall: ${data.history.recalls[0].component.toLowerCase()}.` : ""}
                  </p>
                  {data.history.note && <p className="muted mt-1 text-xs">{data.history.note}</p>}
                </>
              ) : (
                <p className="mt-3 text-xs" style={{ color: "var(--warning)" }}>
                  {data.history?.note ??
                    "No US recall data for this VIN. Recalls are only available when the make, model and year decode."}
                </p>
              )}
              <p className="mt-2 text-xs">
                {data.prices
                  ? `Price benchmark (${data.prices.year}, estimate): ${naira.format(
                      data.prices.nigerian_used,
                    )} Nigerian used · ${naira.format(data.prices.tokunbo)} tokunbo.`
                  : "Outside our 25-model price index. The inspection still grades the car, but there is no price benchmark for this model."}
              </p>

              {data.community && data.community.count > 0 && (
                <div className="mt-3 rounded-lg p-3" style={{ background: "var(--surface-muted)" }}>
                  <p className="text-xs font-semibold">
                    Inspected with CheckMoto {timesLabel(data.community.count)}.
                    {data.community.latest
                      ? ` Latest: ${monthYear(data.community.latest.inspected_at)}, grade ${data.community.latest.grade}${
                          data.community.latest.odometer_km != null
                            ? `, ${data.community.latest.odometer_km.toLocaleString("en-NG")} km`
                            : ""
                        }.`
                      : ""}
                  </p>
                  {data.community.flags.map((flag) => (
                    <p key={flag.type} className="mt-1 text-xs font-semibold" style={{ color: "var(--warning)" }}>
                      {flag.message}
                    </p>
                  ))}
                  <p className="muted mt-1 text-xs">
                    A past inspection may be out of date. Start your own to see what was found.
                  </p>
                </div>
              )}

              {data.safety && (
                <div className="mt-3 rounded-lg p-3" style={{ background: "var(--surface-muted)" }}>
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-semibold">US crash rating</p>
                    <span className="font-mono text-xs">
                      {data.safety.overall ? `${data.safety.overall}/5` : "Not rated"}
                    </span>
                  </div>
                  <p className="muted mt-1 text-xs">
                    Front {data.safety.front ?? "—"} · Side {data.safety.side ?? "—"} · Rollover{" "}
                    {data.safety.rollover ?? "—"}
                  </p>
                  <p className="muted mt-1 text-xs">{data.safety.note}</p>
                </div>
              )}

              <div className="locked-block">
                <p>What the full verdict adds</p>
                <ul>
                  {data.locked.map((row) => (
                    <li key={row} className="locked-row">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                        <rect x="5" y="10" width="14" height="10" rx="2" />
                        <path d="M8 10V7a4 4 0 0 1 8 0v3" strokeLinecap="round" />
                      </svg>
                      <span>{row}</span>
                      <span>Locked</span>
                    </li>
                  ))}
                </ul>
                <p className="muted mt-2 text-xs">
                  The exact repairs, the fair offer and the seller script are generated from your
                  inspection, not from the VIN.
                </p>
              </div>

              <p className="muted mt-2 text-xs">
                Theft and total-loss check:{" "}
                <a
                  className="link"
                  href={data.links.nicb}
                  target="_blank"
                  rel="noreferrer noopener"
                >
                  open NICB VINCheck ↗
                </a>{" "}
                and paste the VIN above.
              </p>

              <div className="mt-3 flex flex-wrap items-center gap-2">
                <button
                  className="btn btn-primary"
                  type="button"
                  onClick={() => {
                    sessionStorage.setItem("checkmoto.pendingVin", data.vin);
                    onStart();
                  }}
                >
                  Start inspection
                </button>
                <span className="muted text-xs">
                  Preview only. Nothing is saved to an account and it cannot be downloaded.
                </span>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}

function PricingSection({ promoActive = false }: { promoActive?: boolean }) {
  return (
    <section id="pricing" className="home-band">
      <p className="eyebrow ink">Pricing</p>
      <h2 className="mt-1 text-2xl font-bold sm:text-3xl">Pay once per verdict.</h2>
      <p className="muted mt-2 max-w-2xl text-base leading-relaxed">
        The inspection and the grade are free. A verdict unlocks the fair offer, the repair breakdown
        and the seller script for one car, and stays open for you.
      </p>
      {promoActive && (
        <p className="mt-2 max-w-2xl text-base font-semibold">
          First verdict free for new accounts. Then {naira.format(SINGLE_VERDICT_NGN)} per car.
        </p>
      )}

      <div className="mt-4 grid gap-3 md:grid-cols-3">
        {VERDICT_PACKAGES.map((pkg) => (
          <div
            key={pkg.id}
            className="card pricing-card flex flex-col p-5"
            style={
              pkg.bestValue
                ? { borderColor: "var(--accent)", borderWidth: 2, background: "var(--surface)" }
                : undefined
            }
          >
            <div className="flex items-start justify-between gap-2">
              <h3 className="text-base font-bold">{pkg.name}</h3>
              {pkg.bestValue && (
                <span className="chip" style={{ color: "var(--ready)", whiteSpace: "nowrap" }}>
                  Best value
                </span>
              )}
            </div>
            <p className="mt-3 font-mono text-3xl font-bold">{naira.format(pkg.priceNgn)}</p>
            <p className="muted mt-1 text-sm">{naira.format(pkg.perVerdictNgn)} per verdict</p>
            {pkg.savingNgn > 0 && (
              <p className="mt-1 text-sm font-semibold" style={{ color: "var(--ready)" }}>
                Save {naira.format(pkg.savingNgn)} · {pkg.discountLabel}
              </p>
            )}
            <p className="muted mt-3 text-base leading-relaxed">{pkg.note}</p>
            <div className="flex-1" />
            {/* One primary action per decision: the highlighted pack. */}
            <a className={`btn mt-5 w-full ${pkg.bestValue ? "btn-primary" : ""}`} href="#vin-preview">
              Start with a VIN
            </a>
          </div>
        ))}
      </div>

      <p className="muted mt-4 text-sm leading-relaxed">
        One-time payment through Paystack, no subscription. Credits stay on your account until you
        use them. If you are checking one car, start with one verdict; a pack only saves money when
        you expect to check more.{" "}
        <a className="link inline-target" href="/terms#refunds">
          Terms and refund policy
        </a>
      </p>
    </section>
  );
}

function HomeSections({ onStart, promoActive = false }: { onStart?: () => void; promoActive?: boolean }) {
  const focusVin = () => {
    const input = document.getElementById("vin-input") as HTMLInputElement | null;
    input?.scrollIntoView({ behavior: "smooth", block: "center" });
    input?.focus();
  };
  const start = onStart ?? focusVin;

  const faqs = [
    ...(promoActive
      ? [
          {
            q: "Is the first verdict really free?",
            a: "For a new account created during the launch offer, yes. Your first saved verdict includes the full repair breakdown, fair offer and seller script. One per account, up to 100 accounts. Later verdicts are paid.",
          },
        ]
      : []),
    {
      q: "Is the VIN check free?",
      a: "Yes. VIN validation, the factory decode and US recall counts cost nothing and need no account. You need a free account to run the inspection and save the verdict.",
    },
    {
      q: "How much does a verdict cost?",
      // Prices come from web/lib/pricing.ts so this answer cannot drift from the cards.
      a: `${VERDICT_PACKAGES.map((pkg) => `${naira.format(pkg.priceNgn)} for ${pkg.name.toLowerCase()}`)
        .join(", ")
        .replace(/, ([^,]*)$/, ", or $1")}. It is a one-time payment, not a subscription. Credits stay on your account until you use them.`,
    },
    {
      q: "What does the free VIN preview show?",
      a: "The factory spec, US recalls and owner complaints for the make, model and year, plus a price benchmark when we have one. It does not know the condition of this car, so the grade, repairs and offer come from your inspection.",
    },
    {
      q: "Can I keep or share the verdict?",
      a: "Yes. The paid verdict is saved to your account and can be downloaded or shared. Raw photos and audio are deleted when grading finishes; the report stays until you delete the inspection.",
    },
    {
      q: "Will I see what other buyers found?",
      a: "Sometimes. If another buyer consented to share an inspection of the same VIN or model, the free preview shows the month, city, grade, mileage and failed checks, with no name, photos or price. It appears only with consent and it is not a reliability rating.",
    },
    {
      q: "Do you check accident or salvage history?",
      a: "Not yet. We decode the factory spec and show US recalls and owner complaints for the make, model and year. We do not have accident, salvage, auction or mileage records. A paid history report is planned; until then we will not call a car clean.",
    },
    {
      q: "Will it work for a Japanese or European import?",
      a: "Yes, the inspection works for any car. The VIN decode uses the US NHTSA database, so US and Canadian cars decode best and a European VIN may show the maker only. A Japanese frame number cannot be decoded yet: photograph it and the verdict marks the VIN unverified. Price benchmarks cover 25 popular models.",
    },
    {
      q: "Do I need a scanner?",
      a: "No. The 18-point checklist, phone audio and dashboard photos are enough. A scanner is not required.",
    },
    {
      q: "What if the VIN is missing or unreadable?",
      a: "Record why and attach a photo of the VIN plate or engine number. The verdict shows the VIN as unverified instead of pretending it passed.",
    },
    {
      q: "Does it work without signal?",
      a: "The checklist and local grading work offline. VIN decode, recalls and cloud media analysis need a connection.",
    },
  ];

  return (
    <div className="mt-6 flex flex-col gap-10">
      <section
        id="vin-preview"
        aria-labelledby="vin-preview-title"
        className="card vin-section p-5 text-center"
        style={{ background: "var(--surface-muted)" }}
      >
        <h2 id="vin-preview-title" className="text-2xl font-bold">
          Start with the VIN.
        </h2>
        <p className="muted mx-auto mt-1 max-w-xl text-base">
          Free, no account needed. See the factory spec, US recalls and the price benchmark before
          you travel to see the car.
        </p>
        <VinPreview onStart={start} />
        <div className="vin-where mx-auto mt-5 max-w-xl text-left">
          <h3 className="text-sm font-bold">Where to find the VIN</h3>
          <ul className="muted mt-2 text-sm leading-relaxed">
            <li>Through the windscreen, at the bottom corner on the driver&apos;s side.</li>
            <li>On the sticker inside the driver&apos;s door frame.</li>
            <li>On the customs papers and the vehicle licence. All three should match.</li>
          </ul>
        </div>
      </section>

      <Reveal>
      <section id="problem" className="home-band problem-split">
        <div>
          <p className="eyebrow ink">The problem</p>
          <h2 className="mt-1 text-2xl font-bold sm:text-3xl">
            The seller knows the car. You see a clean paint job.
          </h2>
          <p className="muted mt-3 text-base leading-relaxed">
            Paperwork and a quick test drive leave three questions open. CheckMoto is built to answer
            them at the car, before you pay.
          </p>
        </div>
        <ul className="problem-list">
          <li>
            <h3 className="text-base font-bold">Is something wrong with it?</h3>
            <p className="muted mt-1 text-base leading-relaxed">
              Papers say nothing about a cold-start knock, a slipping gearbox, worn mounts or flood
              damage. The checklist walks you through each one.
            </p>
          </li>
          <li>
            <h3 className="text-base font-bold">What will the repairs cost here?</h3>
            <p className="muted mt-1 text-base leading-relaxed">
              Every fault you find is priced in naira for Lagos, adjusted for the brand. A Mercedes
              part does not cost what a Corolla part costs.
            </p>
          </li>
          <li>
            <h3 className="text-base font-bold">What should I offer?</h3>
            <p className="muted mt-1 text-base leading-relaxed">
              The verdict turns condition and repairs into a fair offer, shows how far the asking
              price sits above it, and gives you the words to say to the seller. The gap is the
              money you would be overpaying.
            </p>
          </li>
        </ul>
      </section>
      </Reveal>

      <Reveal>
      <section id="how" className="how-section">
        <p className="eyebrow ink">How it works</p>
        <h2 className="mt-1 text-2xl font-bold sm:text-3xl">Three steps at the car, about ten minutes.</h2>
        <ol className="how-steps">
          {[
            [
              "Check the VIN",
              "Type the 17-character VIN. You get the factory spec and US recalls. No VIN plate? Photograph the chassis or engine number instead; the verdict marks it unverified.",
            ],
            [
              "Walk the car",
              "Answer 18 plain-language checks, one at a time. Record a cold start or photograph the dashboard if you want the answers backed by evidence.",
            ],
            [
              "Get the verdict",
              "A grade from A+ to F, the repair bill in naira, a fair offer and what to say to the seller. With no signal, the phone grades the car and saves the verdict until you are back online.",
            ],
          ].map(([title, copy]) => (
            <li key={title}>
              <h3 className="text-base font-bold">{title}</h3>
              <p className="muted mt-1 text-base leading-relaxed">{copy}</p>
            </li>
          ))}
        </ol>
      </section>
      </Reveal>

      <Reveal>
      <section id="your-file" className="home-band file-band">
        <div>
          <p className="eyebrow ink">Your inspection</p>
          <h2 className="mt-1 text-2xl font-bold sm:text-3xl">You do the checks. The file is yours.</h2>
          <p className="muted mt-3 text-base leading-relaxed">
            Eighteen answers, the evidence you choose to attach, and one report. It is saved to
            your account, so you can reopen it at the lot, download it after the verdict, or share
            it with the person who talked you into the car.
          </p>
        </div>
        <ul className="file-points">
          <li>
            <strong>Built by you</strong>
            <span>You walk the car and answer the checks; CheckMoto does the maths.</span>
          </li>
          <li>
            <strong>Saved, not lost</strong>
            <span>Finish at the car or leave and come back. The checklist works offline.</span>
          </li>
          <li>
            <strong>Yours to use</strong>
            <span>
              Download the paid verdict, share it, or read the seller script at the car. Raw photos
              and audio are deleted after grading; the report stays.
            </span>
          </li>
        </ul>
      </section>
      </Reveal>

      <Reveal>
      <section id="what-you-get" className="home-band">
        <p className="eyebrow ink">What you get</p>
        <h2 className="mt-1 text-2xl font-bold sm:text-3xl">What is free, and what the verdict adds.</h2>
        <div className="get-columns mt-5">
          <div>
            <h3 className="text-base font-bold">Free</h3>
            <ul className="tick-list mt-2">
              <li>VIN check: factory spec, US recalls and owner complaints</li>
              <li>A warning if the VIN does not match the car you selected</li>
              <li>The full 18-point inspection</li>
              <li>The grade, A+ to F, and the total repair estimate</li>
              <li>Saved to your account, with a check that it has not been changed</li>
            </ul>
          </div>
          <div>
            <h3 className="text-base font-bold">In the verdict</h3>
            <ul className="tick-list mt-2">
              <li>The fair offer, worked out from the price benchmark and the repairs</li>
              <li>How far the asking price is above or below what the car is worth after repairs</li>
              <li>Each fault with its repair cost in naira</li>
              <li>A short script to read to the seller</li>
            </ul>
          </div>
        </div>
        <div className="not-checked mt-5">
          <h3 className="text-base font-bold">What we do not check yet</h3>
          <p className="muted mt-1 text-base leading-relaxed">
            Accident, salvage, auction and mileage history. Recalls cover the model and year, not this
            exact car. We would rather tell you that than call a car clean. Ask the seller for the
            customs papers and check that the VIN matches.
          </p>
        </div>
      </section>
      </Reveal>

      <Reveal>
        <PricingSection promoActive={promoActive} />
      </Reveal>

      <Reveal>
      <section id="faq">
        <p className="eyebrow ink">FAQ</p>
        <h2 className="mt-1 text-2xl font-bold sm:text-3xl">Questions buyers ask.</h2>
        <div className="mt-4 flex flex-col gap-2">
          {faqs.map((item) => (
            <details key={item.q} className="card faq-item">
              {/* Padding sits on the summary so the whole row is a 44px+ tap target. */}
              <summary className="cursor-pointer p-4 text-base font-semibold">{item.q}</summary>
              <p className="muted max-w-3xl px-4 pb-4 text-base leading-relaxed">{item.a}</p>
            </details>
          ))}
        </div>
      </section>
      </Reveal>

      <section className="closing-cta" aria-labelledby="closing-cta-title">
        <div>
          <h2 id="closing-cta-title" className="text-2xl font-bold">
            Be the buyer who checks.
          </h2>
          <p className="muted mt-1 text-base">
            Check the VIN now, then run the 18 checks at the car. No card needed to start.
          </p>
        </div>
        <a className="btn btn-primary" href="#vin-preview">
          Check VIN
        </a>
      </section>

      <PublicFooter />
    </div>
  );
}

function FilePicker({
  accept,
  label,
  onPick,
  multiple,
  capture,
}: {
  accept: string;
  label: string;
  onPick: (list: FileList | null) => void;
  multiple?: boolean;
  capture?: "environment" | "user";
}) {
  const ref = useRef<HTMLInputElement>(null);
  return (
    <>
      <input
        ref={ref}
        type="file"
        accept={accept}
        multiple={multiple}
        capture={capture}
        className="hidden"
        onChange={(event) => {
          onPick(event.target.files);
          event.currentTarget.value = "";
        }}
      />
      <button className="btn text-xs" type="button" onClick={() => ref.current?.click()}>
        {label}
      </button>
    </>
  );
}

function ConsentCard({ title, body, onAccept }: { title: string; body: string; onAccept: () => void }) {
  return (
    <div className="consent">
      <div className="flex items-start gap-3">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8" className="mt-0.5 shrink-0">
          <path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z" strokeLinejoin="round" />
          <path d="M9.5 12.2l1.8 1.8 3.4-3.6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        <div>
          <p className="text-sm font-semibold">{title}</p>
          <p className="muted mt-1 text-xs leading-relaxed">{body}</p>
          <div className="mt-3 flex items-center gap-3">
            <button className="btn btn-primary text-xs" type="button" onClick={onAccept}>
              I agree
            </button>
            <a className="link text-xs" href="/privacy">
              Privacy notice
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}


