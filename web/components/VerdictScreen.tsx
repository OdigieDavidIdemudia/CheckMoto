"use client";

import { useState } from "react";

import {
  api,
  type Finding,
  type IntegritySeal,
  type IntegrityVerification,
  type Report,
  type VinCheck,
} from "@/lib/api";
import { gradeColor } from "@/lib/local";

export interface VerdictView {
  report: Report;
  summary: string;
  script: string;
  label: string;
  median: number;
  offline: boolean;
  vinCheck?: VinCheck | null;
  verification?: { verified: string[]; unverified: string[]; note?: string | null } | null;
  integrity?: IntegritySeal | null;
  inspectionId?: string | null;
}

const naira = new Intl.NumberFormat("en-NG", { style: "currency", currency: "NGN", maximumFractionDigits: 0 });

export default function VerdictScreen({
  result,
  findings,
  onNew,
  onBack,
  saved,
}: {
  result: VerdictView;
  findings: Finding[];
  onNew?: () => void;
  onBack?: () => void;
  saved?: boolean;
}) {
  const priceUnavailable = result.report.price_label === "Price unavailable";
  const [check, setCheck] = useState<IntegrityVerification | null>(null);
  const [checking, setChecking] = useState(false);
  const [checkError, setCheckError] = useState<string | null>(null);
  const seal = result.integrity;

  async function verify() {
    if (!result.inspectionId) return;
    setChecking(true);
    setCheckError(null);
    try {
      setCheck(await api.verifyInspection(result.inspectionId));
    } catch {
      setCheckError("Could not reach the verification service. Try again when you are online.");
    } finally {
      setChecking(false);
    }
  }

  return (
    <section className="flex flex-col gap-4">
      {onBack && (
        <button className="btn btn-ghost self-start" type="button" onClick={onBack}>
          ← Back to verdicts
        </button>
      )}

      {result.offline && (
        <div className="notice" style={{ borderColor: "var(--warning)", color: "var(--warning)" }}>
          Offline verdict computed on this phone. It is saved and matches the server grading.
        </div>
      )}

      <div className="card verdict p-5">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="eyebrow ink">{result.label}</p>
            <h2 className="mt-2 text-2xl font-bold leading-tight">{result.report.headline}</h2>
            <p className="muted mt-1 text-sm">{result.report.price_label}</p>
          </div>
          <div
            className="grade-ring"
            style={{ color: gradeColor(result.report.grade), borderColor: gradeColor(result.report.grade) }}
          >
            <span className="grade">{result.report.grade}</span>
            <span className="grade-score">{result.report.composite_score}</span>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-2">
          <Stat label="Repair estimate" value={naira.format(result.report.total_repair_cost_ngn)} />
          <Stat
            label="Fair offer"
            value={priceUnavailable ? "—" : naira.format(result.report.fair_offer_price_ngn)}
            strong
          />
          <Stat label="Asking gap" value={priceUnavailable ? "—" : `${result.report.price_variance_pct}%`} />
          <Stat label="Market median" value={priceUnavailable ? "—" : naira.format(result.median)} />
        </div>

        {priceUnavailable && (
          <p className="muted mt-2 text-xs">
            No price benchmark for this model. The grade covers mechanical condition only.
          </p>
        )}

        {result.report.dealbreakers_triggered.length > 0 && (
          <div className="walkaway mt-4">
            <strong>Walk away.</strong> {result.report.dealbreakers_triggered[0]}
          </div>
        )}

        <p className="mt-4 text-sm leading-relaxed">{result.summary}</p>

        {saved && <p className="muted mt-2 text-[11px]">Saved to Verdicts.</p>}
      </div>

      {seal && (
        <div className="receipt">
          <div className="receipt-head">
            <div>
              <p className="eyebrow ink">Evidence receipt</p>
              <p className="muted mt-1 text-xs">
                Report sealed{" "}
                {new Date(seal.sealed_at).toLocaleString("en-NG", {
                  day: "numeric",
                  month: "short",
                  year: "numeric",
                  hour: "2-digit",
                  minute: "2-digit",
                })}
                .
              </p>
            </div>
            <button className="btn whitespace-nowrap text-xs" type="button" onClick={verify} disabled={checking || !result.inspectionId}>
              {checking ? "Checking…" : "Verify integrity"}
            </button>
          </div>
          <p className="receipt-hash" title={seal.report_sha256}>
            SHA-256 {seal.report_sha256.slice(0, 12)}…{seal.report_sha256.slice(-8)}
          </p>

          {check?.available && (
            <p className={check.ok ? "receipt-status ok" : "receipt-status bad"}>
              {check.ok
                ? check.media_retained === false
                  ? "Verified. The report matches its sealed hash. The media was deleted as soon as the verdict was saved, so only its fingerprints remain."
                  : (check.media?.length ?? 0) === 0
                    ? "Verified. The report still matches its sealed hash. No media was attached to this check."
                    : `Verified. The report and ${check.media?.length} media file${
                        (check.media?.length ?? 0) === 1 ? "" : "s"
                      } still match the sealed hashes.`
                : `Integrity check failed. ${
                    check.media?.find((item) => item.ok === false)
                      ? `The ${check.media.find((item) => item.ok === false)?.kind} file does not match its receipt.`
                      : "The report contents do not match the sealed hash."
                  }`}
            </p>
          )}
          {check && !check.available && (
            <p className="receipt-status bad">{check.note ?? "No integrity receipt for this inspection."}</p>
          )}
          {checkError && <p className="receipt-status bad">{checkError}</p>}
        </div>
      )}

      {result.verification?.unverified &&
        result.verification.unverified.length > 0 &&
        result.report.dealbreakers_triggered.length === 0 && (
        <div className="notice" style={{ borderColor: "var(--warning)", color: "var(--warning)" }}>
          {result.verification.note ??
            `Self-reported dealbreaker${
              result.verification.unverified.length > 1 ? "s" : ""
            }: ${result.verification.unverified.join(", ").replaceAll("_", " ")}. A+ is withheld until media confirms ${
              result.verification.unverified.length > 1 ? "them" : "it"
            }.`}
        </div>
      )}

      {result.vinCheck?.available && result.vinCheck.mismatch && (
        <div className="walkaway">
          <strong>VIN mismatch.</strong> {result.vinCheck.issues.join(" ")}
        </div>
      )}

      {result.vinCheck?.warnings && result.vinCheck.warnings.length > 0 && (
        <div className="notice" style={{ borderColor: "var(--warning)", color: "var(--warning)" }}>
          {result.vinCheck.warnings.join(" ")}
        </div>
      )}

      {findings.length > 0 && (
        <div className="card p-4">
          <h3 className="mb-2 text-sm font-bold">What needs attention</h3>
          <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
            {findings.map((finding, index) => (
              <li key={`${finding.prompt}-${index}`} className="flex items-start justify-between gap-3 py-2 text-sm">
                <span>{finding.prompt}</span>
                <span className="shrink-0 text-right">
                  <span className="chip" style={{ color: finding.status === "fail" ? "var(--blocker)" : "var(--warning)" }}>
                    {finding.status === "fail" ? "Faulty" : "Minor wear"}
                  </span>
                  <span className="muted mt-1 block text-[11px]">{naira.format(finding.repair_cost_ngn)}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="card p-4">
        <h3 className="mb-2 text-sm font-bold">Say this to the seller</h3>
        <p className="bubble">{result.script}</p>
        <div className="mt-3 flex gap-2">
          <button className="btn" type="button" onClick={() => navigator.clipboard?.writeText(result.script)}>
            Copy
          </button>
          <button className="btn" type="button" onClick={() => navigator.share?.({ text: result.script })}>
            Share
          </button>
        </div>
      </div>

      {onNew && (
        <button className="btn btn-primary w-full" type="button" onClick={onNew}>
          Inspect another car
        </button>
      )}
    </section>
  );
}

function Stat({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className="stat">
      <p className="muted text-[11px] uppercase tracking-wide">{label}</p>
      <p className={strong ? "font-mono text-[15px] font-bold" : "font-mono text-[15px]"}>{value}</p>
    </div>
  );
}
