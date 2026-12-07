"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import {
  api,
  type ConditionType,
  type Finding,
  type InspectionDetail,
  type InspectionRow,
  type Report,
} from "@/lib/api";
import { deleteAudit, listAudits, updateAudit, type LocalAudit } from "@/lib/db";
import { gradeColor } from "@/lib/local";
import VerdictScreen, { viewFromDetail, type VerdictView } from "./VerdictScreen";
import { RowsSkeleton } from "./Skeletons";

const naira = new Intl.NumberFormat("en-NG", { style: "currency", currency: "NGN", maximumFractionDigits: 0 });

interface Row {
  key: string;
  kind: "server" | "local";
  id: string;
  localId?: number;
  label: string;
  searchText: string;
  grade: string;
  score: number;
  headline: string;
  offer: number;
  noBenchmark: boolean;
  locked: boolean;
  savedAt: number;
  synced: boolean;
  queuedMedia?: boolean;
  local?: LocalAudit;
}

export default function VerdictsPage({
  online,
  onInspect,
  openId,
  onOpened,
  onBuyCredits,
}: {
  online: boolean;
  onInspect: () => void;
  /** Saved verdict to open on arrival, e.g. after a checkout return. */
  openId?: string | null;
  onOpened?: () => void;
  onBuyCredits?: () => void;
}) {
  const [server, setServer] = useState<InspectionRow[]>([]);
  const [local, setLocal] = useState<LocalAudit[]>([]);
  const [query, setQuery] = useState("");
  const [detail, setDetail] = useState<{ view: VerdictView; findings: Finding[] } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    const audits = await listAudits();
    setLocal(audits.filter((audit) => !audit.synced));
    if (online) {
      try {
        setServer(await api.inspections());
      } catch {
        setError("Could not reach the server. Showing verdicts saved on this phone.");
        setServer([]);
      }
    } else {
      setServer([]);
    }
    setLoading(false);
  }, [online]);

  useEffect(() => {
    void load();
  }, [load]);

  // Push offline verdicts once connectivity returns.
  useEffect(() => {
    if (!online) return;
    const pending = local.filter((audit) => !audit.synced && audit.localId !== undefined);
    if (!pending.length) return;
    let cancelled = false;

    async function sync() {
      for (const audit of pending) {
        try {
          const media = audit.media ?? {};
          const input = {
            vehicleId: audit.vehicleId,
            condition: audit.condition as ConditionType,
            modelYear: audit.modelYear,
            askingPrice: audit.askingPrice,
            persona: audit.persona,
            answers: audit.answers,
            vin: audit.vin ?? null,
            vinUnavailableReason: audit.vinUnavailableReason ?? null,
            skipPrice: audit.skipPrice,
            odometerValue: audit.odometerValue ?? null,
            odometerUnit: audit.odometerUnit,
            consent: audit.consent,
            audio: media.audio ?? null,
            dashboard: media.dashboard ?? null,
            dashboardRunning: media.dashboardRunning ?? null,
            vinPhoto: media.vinPhoto ?? null,
            itemEvidence: audit.itemEvidence,
          };
          let response: import("@/lib/api").GradeResponse;
          try {
            response = await api.grade(input);
          } catch (error) {
            // Media consent may have been withdrawn since capture. Never keep the
            // verdict pending forever over that: sync the report, drop the media.
            if (!String(error).includes("Media analysis is off")) throw error;
            response = await api.grade({
              ...input,
              audio: null,
              dashboard: null,
              dashboardRunning: null,
              vinPhoto: null,
              itemEvidence: undefined,
            });
          }
          if (cancelled || audit.localId === undefined) return;
          await updateAudit(audit.localId, {
            synced: true,
            serverId: response.inspection_id,
            media: undefined,
            itemEvidence: undefined,
          });
        } catch {
          return; // stay pending; try again next visit
        }
      }
      if (!cancelled) await load();
    }

    void sync();
    return () => {
      cancelled = true;
    };
  }, [local, online, load]);

  const rows = useMemo(() => {
    const merged: Row[] = [
      ...local.map((audit) => ({
        key: `local-${audit.localId}`,
        kind: "local" as const,
        id: `local-${audit.localId}`,
        localId: audit.localId,
        label: audit.vehicleLabel,
        searchText: audit.vehicleLabel.toLowerCase(),
        grade: (audit.report as Report).grade,
        score: (audit.report as Report).composite_score,
        headline: (audit.report as Report).headline,
        offer: (audit.report as Report).fair_offer_price_ngn,
        noBenchmark: (audit.report as Report).price_label === "Price unavailable",
        locked: false, // computed on this phone; cannot be gated
        savedAt: audit.savedAt,
        synced: false,
        queuedMedia: Boolean(
          (audit.media && Object.values(audit.media).some(Boolean)) || audit.itemEvidence?.length,
        ),
        local: audit,
      })),
      ...server.map((row) => ({
        key: row.id,
        kind: "server" as const,
        id: row.id,
        label: `${row.model_year} ${row.make ?? ""} ${row.model ?? ""}`.trim(),
        searchText: `${row.make ?? ""} ${row.model ?? ""}`.toLowerCase(),
        grade: row.final_grade,
        score: row.composite_score,
        headline: row.headline ?? "",
        offer: row.fair_offer_price_ngn,
        noBenchmark: row.price_label === "Price unavailable",
        locked: row.paid === false,
        savedAt: new Date(row.created_at).getTime(),
        synced: true,
      })),
    ];
    const needle = query.trim().toLowerCase();
    return merged
      .filter((row) => !needle || row.searchText.includes(needle) || row.label.toLowerCase().includes(needle))
      .sort((a, b) => b.savedAt - a.savedAt);
  }, [local, server, query]);

  async function open(row: Row) {
    setError(null);
    if (row.kind === "local" && row.local) {
      const report = row.local.report as Report;
      setDetail({
        view: {
          report,
          summary: row.local.summary ?? "",
          script: row.local.script ?? "",
          label: row.local.vehicleLabel,
          median: row.local.median ?? 0,
          offline: true,
        },
        findings: (row.local.findings ?? []) as Finding[],
      });
      return;
    }
    await openServer(row.id);
  }

  async function openServer(id: string) {
    try {
      const payload: InspectionDetail = await api.inspection(id);
      setDetail({ view: viewFromDetail(payload, id), findings: payload.findings ?? [] });
    } catch {
      setError("That verdict could not be opened.");
    }
  }

  // Open a specific saved verdict once, e.g. after returning from checkout.
  useEffect(() => {
    if (!openId || !online) return;
    void openServer(openId).finally(() => onOpened?.());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [openId, online]);

  async function share(row: Row) {
    try {
      let script = row.local?.script;
      if (!script) {
        const payload = await api.inspection(row.id);
        script = payload.negotiation_script;
      }
      if (!script) return;
      if (navigator.share) await navigator.share({ text: script });
      else await navigator.clipboard?.writeText(script);
    } catch {
      setError("Could not share that verdict.");
    }
  }

  async function remove(row: Row) {
    if (!window.confirm(`Delete the verdict for ${row.label}? Its audio and photo are deleted too.`)) return;
    try {
      if (row.kind === "local" && row.localId !== undefined) {
        await deleteAudit(row.localId);
      } else {
        await api.deleteInspection(row.id);
      }
      await load();
    } catch {
      setError("Could not delete that verdict.");
    }
  }

  if (detail) {
    return (
      <VerdictScreen
        result={detail.view}
        findings={detail.findings}
        onBack={() => {
          setDetail(null);
          void load();
        }}
        onUnlocked={async () => {
          if (detail.view.inspectionId) await openServer(detail.view.inspectionId);
        }}
        onBuyCredits={onBuyCredits}
      />
    );
  }

  return (
    <section className="flex flex-col gap-4">
      <div className="flex items-baseline justify-between">
        <h1 className="text-xl font-bold">Verdicts</h1>
        <span className="muted text-xs">{rows.length} saved</span>
      </div>

      <input
        className="input"
        placeholder="Search by car, e.g. Camry"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
      />

      {error && <div className="notice" style={{ borderColor: "var(--warning)", color: "var(--warning)" }}>{error}</div>}

      {loading && <RowsSkeleton rows={3} />}

      {!loading && rows.length === 0 && (
        <div className="card p-6 text-center">
          <p className="text-sm font-semibold">No verdicts yet</p>
          <p className="muted mt-1 text-sm">Grade a car and it is saved here automatically.</p>
          <button className="btn btn-primary mt-4" type="button" onClick={onInspect}>
            Inspect a car
          </button>
        </div>
      )}

      {rows.map((row) => (
        <div key={row.key} className="verdict-row" onClick={() => void open(row)} role="button" tabIndex={0}
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === " ") void open(row);
          }}
        >
          <div className="verdict-badge" style={{ color: gradeColor(row.grade), borderColor: gradeColor(row.grade) }}>
            <span className="grade">{row.grade}</span>
            <span className="grade-score">{row.score}</span>
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold">{row.label}</p>
            <p className="muted truncate text-xs">{row.headline || "Saved verdict"}</p>
            <p className="muted mt-1 text-xs">
              {row.noBenchmark
                ? "No price benchmark"
                : row.locked
                  ? "Offer locked"
                  : `${naira.format(row.offer)} offer`}{" "}
              ·{" "}
              {new Date(row.savedAt).toLocaleDateString("en-NG", { day: "2-digit", month: "short" })}
            </p>
          </div>
          <div className="flex flex-col items-end gap-1">
            {!row.synced && (
              <span className="chip" style={{ borderColor: "var(--warning)", color: "var(--warning)" }}>
                {row.queuedMedia ? "Not synced · media queued" : "Not synced"}
              </span>
            )}
            <div className="flex gap-1">
              {!row.locked && (
                <button
                  type="button"
                  className="icon-btn"
                  aria-label={`Share ${row.label}`}
                  onClick={(event) => {
                    event.stopPropagation();
                    void share(row);
                  }}
                >
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8">
                    <path d="M12 3v12M7 8l5-5 5 5M5 14v5a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-5" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </button>
              )}
              <button
                type="button"
                className="icon-btn"
                aria-label={`Delete ${row.label}`}
                onClick={(event) => {
                  event.stopPropagation();
                  void remove(row);
                }}
              >
                <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8">
                  <path d="M4 7h16M9 7V5h6v2M6 7l1 12h10l1-12M10 11v5M14 11v5" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </button>
            </div>
          </div>
        </div>
      ))}
    </section>
  );
}
