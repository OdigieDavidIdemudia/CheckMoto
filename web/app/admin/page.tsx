"use client";

import { useEffect, useState } from "react";

import GoogleIcon from "@/components/GoogleIcon";
import {
  api,
  setTokenProvider,
  type AdminAuditRow,
  type AdminCommunity,
  type AdminInspection,
  type AdminPayment,
  type AdminSummary,
  type AdminUserDetail,
  type AdminUserRow,
} from "@/lib/api";
import {
  firebaseEnabled,
  friendlyAuthError,
  getAccessToken,
  signInWithGooglePopup,
  signOutFirebase,
  watchAuth,
} from "@/lib/firebase";

const naira = new Intl.NumberFormat("en-NG", { style: "currency", currency: "NGN", maximumFractionDigits: 0 });
const dateTime = new Intl.DateTimeFormat("en-NG", { dateStyle: "medium", timeStyle: "short" });

function dateLabel(value: string | null | undefined): string {
  if (!value) return "—";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? "—" : dateTime.format(parsed);
}

const TABS = ["overview", "users", "inspections", "payments", "community", "audit"] as const;
type Tab = (typeof TABS)[number];

const TAB_LABELS: Record<Tab, string> = {
  overview: "Overview",
  users: "Users",
  inspections: "Inspections",
  payments: "Payments",
  community: "Community",
  audit: "Audit",
};

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="card p-4">
      <p className="muted text-xs">{label}</p>
      <p className="mt-1 font-mono text-lg font-bold">{value}</p>
      {hint && <p className="muted mt-1 text-xs">{hint}</p>}
    </div>
  );
}

function PaymentsTable({ rows }: { rows: AdminPayment[] }) {
  if (rows.length === 0) return <p className="muted mt-2 text-xs">No payments yet.</p>;
  return (
    <div className="mt-2 overflow-x-auto">
      <table className="w-full text-left text-xs">
        <thead className="muted">
          <tr>
            <th className="py-1 pr-3">Date</th>
            <th className="py-1 pr-3">Email</th>
            <th className="py-1 pr-3">Package</th>
            <th className="py-1 pr-3">Amount</th>
            <th className="py-1 pr-3">Status</th>
            <th className="py-1">Reference</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.reference} className="border-t" style={{ borderColor: "var(--border)" }}>
              <td className="py-1.5 pr-3">{dateLabel(row.paid_at ?? row.created_at)}</td>
              <td className="py-1.5 pr-3">{row.email ?? "—"}</td>
              <td className="py-1.5 pr-3">{row.package}</td>
              <td className="py-1.5 pr-3">{naira.format(row.amount_ngn)}</td>
              <td className="py-1.5 pr-3">{row.status ?? (row.paid_at ? "paid" : "—")}</td>
              <td className="py-1.5 font-mono">{row.reference}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function InspectionsTable({ rows }: { rows: AdminInspection[] }) {
  if (rows.length === 0) return <p className="muted mt-2 text-xs">No inspections yet.</p>;
  return (
    <div className="mt-2 overflow-x-auto">
      <table className="w-full text-left text-xs">
        <thead className="muted">
          <tr>
            <th className="py-1 pr-3">Date</th>
            <th className="py-1 pr-3">Email</th>
            <th className="py-1 pr-3">Vehicle</th>
            <th className="py-1 pr-3">Year</th>
            <th className="py-1 pr-3">Grade</th>
            <th className="py-1 pr-3">Repairs</th>
            <th className="py-1">Paid</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id} className="border-t" style={{ borderColor: "var(--border)" }}>
              <td className="py-1.5 pr-3">{dateLabel(row.created_at)}</td>
              <td className="py-1.5 pr-3">{row.email ?? "—"}</td>
              <td className="py-1.5 pr-3">{row.vehicle_label}</td>
              <td className="py-1.5 pr-3">{row.model_year ?? "—"}</td>
              <td className="py-1.5 pr-3 font-mono">
                {row.grade} · {row.score}
              </td>
              <td className="py-1.5 pr-3">{naira.format(row.repair_cost_ngn)}</td>
              <td className="py-1.5">{row.paid ? "Yes" : "Locked"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function AdminPage() {
  const [user, setUser] = useState<{ uid: string; email: string | null } | null>(null);
  const [ready, setReady] = useState(false);
  const [admin, setAdmin] = useState<boolean | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [accessError, setAccessError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [tab, setTab] = useState<Tab>("overview");
  const [summary, setSummary] = useState<AdminSummary | null>(null);
  const [users, setUsers] = useState<AdminUserRow[]>([]);
  const [search, setSearch] = useState("");
  const [detail, setDetail] = useState<AdminUserDetail | null>(null);
  const [selectedUid, setSelectedUid] = useState<string | null>(null);
  const [inspections, setInspections] = useState<AdminInspection[]>([]);
  const [payments, setPayments] = useState<AdminPayment[]>([]);
  const [community, setCommunity] = useState<AdminCommunity | null>(null);
  const [audit, setAudit] = useState<AdminAuditRow[]>([]);

  useEffect(() => {
    setTokenProvider(getAccessToken);
    let unsubscribe: () => void = () => undefined;
    watchAuth((next) => {
      setUser(next ? { uid: next.uid, email: next.email } : null);
      setReady(true);
    }).then((fn) => {
      unsubscribe = fn;
    });
    return () => unsubscribe();
  }, []);

  useEffect(() => {
    // A redirect sign-in error is kept in sessionStorage by the auth helper.
    const authError = sessionStorage.getItem("checkmoto.authError");
    if (authError) {
      setError(authError);
      sessionStorage.removeItem("checkmoto.authError");
    }
  }, []);

  async function loadAll() {
    setLoading(true);
    setError(null);
    try {
      const [nextSummary, nextUsers, nextInspections, nextPayments, nextCommunity, nextAudit] =
        await Promise.all([
          api.adminSummary(),
          api.adminUsers(),
          api.adminInspections(),
          api.adminPayments(),
          api.adminCommunity(),
          api.adminAudit(),
        ]);
      setSummary(nextSummary);
      setUsers(nextUsers.users);
      setInspections(nextInspections.inspections);
      setPayments(nextPayments.payments);
      setCommunity(nextCommunity);
      setAudit(nextAudit.audit);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load admin data.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (!user) {
      setAdmin(null);
      setSummary(null);
      setDetail(null);
      setAccessError(null);
      setLoading(false);
      return;
    }
    let cancelled = false;
    setAdmin(null);
    setAccessError(null);
    setError(null);
    setLoading(true);
    (async () => {
      try {
        await api.adminMe();
        if (cancelled) return;
        setAdmin(true);
        await loadAll();
      } catch (err) {
        if (cancelled) return;
        const message = err instanceof Error ? err.message : "Admin access only";
        if (message.toLowerCase().includes("admin")) {
          setAdmin(false);
          setAccessError(message);
        } else {
          setAdmin(null);
          setError(message);
        }
        setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
    // loadAll is stable enough for this one-shot panel.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  async function googlePopup() {
    setBusy(true);
    setError(null);
    try {
      const next = await signInWithGooglePopup();
      if (next) setUser({ uid: next.uid, email: next.email });
    } catch (err) {
      setError(friendlyAuthError(err));
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    await signOutFirebase();
    setUser(null);
    setAdmin(null);
    setSummary(null);
    setDetail(null);
    setAccessError(null);
    setError(null);
  }

  async function runSearch(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      const result = await api.adminUsers(search);
      setUsers(result.users);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not search users.");
    }
  }

  async function openUser(uid: string) {
    setSelectedUid(uid);
    setDetail(null);
    try {
      const result = await api.adminUser(uid);
      setDetail(result);
      const nextAudit = await api.adminAudit();
      setAudit(nextAudit.audit);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not open that user.");
    }
  }

  return (
    <main className="mx-auto min-h-screen max-w-5xl px-4 py-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="eyebrow ink">CheckMoto</p>
          <h1 className="mt-1 text-2xl font-bold">Admin</h1>
          <p className="muted text-sm">Users, verdicts, payments and community. Read-only.</p>
        </div>
        {user && (
          <button className="btn text-xs" type="button" onClick={() => void signOut()}>
            Sign out
          </button>
        )}
      </div>

      {!firebaseEnabled && <div className="notice mt-4">Firebase is not configured in this build.</div>}

      {ready && !user && (
        <div className="card mt-6 p-5 text-center">
          <p className="text-sm font-semibold">Sign in with an admin account</p>
          <p className="muted mt-1 text-xs">
            Your verified admin email or Firebase UID must be in{" "}
            <span className="font-mono">CHECKMOTO_ADMIN_EMAILS</span> or{" "}
            <span className="font-mono">CHECKMOTO_ADMIN_UIDS</span>.
          </p>
          <button
            className="btn btn-google mt-4"
            type="button"
            onClick={googlePopup}
            disabled={busy || !firebaseEnabled}
          >
            <GoogleIcon />
            {busy ? "Opening Google…" : "Continue with Google"}
          </button>
        </div>
      )}

      {user && (
        <p className="muted mt-4 text-xs">
          Signed in as {user.email ?? "no email"} · UID <span className="font-mono">{user.uid}</span>
        </p>
      )}

      {user && admin === null && loading && <p className="muted mt-6 text-sm">Checking admin access…</p>}

      {user && admin === false && (
        <div className="card mt-6 p-5" style={{ borderColor: "var(--blocker)" }}>
          <p className="text-sm font-semibold">Admin access required</p>
          <p className="muted mt-1 text-xs">
            This account is signed in but is not on the admin allowlist. Add{" "}
            <span className="font-mono">{user.email ?? "its verified email"}</span> to{" "}
            <span className="font-mono">CHECKMOTO_ADMIN_EMAILS</span>, or{" "}
            <span className="font-mono">{user.uid}</span> to{" "}
            <span className="font-mono">CHECKMOTO_ADMIN_UIDS</span>, in Render. Save, wait for the
            service to restart, then sign out and back in.
          </p>
          {accessError && accessError !== "Admin access only" && (
            <p className="mt-2 text-xs" style={{ color: "var(--blocker)" }}>
              {accessError}
            </p>
          )}
        </div>
      )}

      {error && (
        <div className="notice mt-4" style={{ borderColor: "var(--blocker)", color: "var(--blocker)" }}>
          <p>{error}</p>
        </div>
      )}

      {admin === true && (
        <>
          <div className="mt-5 flex flex-wrap gap-2">
            {TABS.map((item) => (
              <button
                key={item}
                type="button"
                className="btn text-xs"
                style={tab === item ? { borderColor: "var(--accent)", color: "var(--accent)" } : undefined}
                onClick={() => setTab(item)}
              >
                {TAB_LABELS[item]}
              </button>
            ))}
          </div>

          {loading && <p className="muted mt-6 text-sm">Loading admin data…</p>}

          {!loading && tab === "overview" && summary && (
            <>
              <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
                <Stat label="Users" value={summary.users.toLocaleString()} hint={`${summary.users_30d} in 30 days`} />
                <Stat label="Onboarded" value={summary.onboarded.toLocaleString()} />
                <Stat label="Inspections" value={summary.inspections.toLocaleString()} />
                <Stat label="Paid verdicts" value={summary.paid_verdicts.toLocaleString()} />
                <Stat label="Payments" value={summary.payments.toLocaleString()} />
                <Stat label="Revenue" value={naira.format(summary.revenue_ngn)} />
                <Stat label="Credits outstanding" value={summary.credits_outstanding.toLocaleString()} />
                <Stat label="Community helps" value={summary.community_views.toLocaleString()} hint={`${summary.community_rewards} credits earned`} />
              </div>
              <div className="card mt-4 p-4">
                <p className="text-sm font-semibold">Launch promo</p>
                <p className="muted mt-1 text-sm">
                  {summary.promo.granted} granted · {summary.promo.remaining} of {summary.promo.cap} remaining
                </p>
              </div>
              <div className="card mt-4 p-4">
                <p className="text-sm font-semibold">Recent payments</p>
                <PaymentsTable rows={summary.recent} />
              </div>
            </>
          )}

          {!loading && tab === "users" && (
            <div className="card mt-5 p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-sm font-semibold">Users</p>
                <form className="flex gap-2" onSubmit={runSearch}>
                  <input
                    className="input text-sm"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    placeholder="Search email or UID"
                    aria-label="Search users"
                  />
                  <button className="btn text-xs" type="submit">
                    Search
                  </button>
                </form>
              </div>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="muted">
                    <tr>
                      <th className="py-1 pr-3">Email</th>
                      <th className="py-1 pr-3">Joined</th>
                      <th className="py-1 pr-3">City</th>
                      <th className="py-1 pr-3">Inspections</th>
                      <th className="py-1 pr-3">Paid</th>
                      <th className="py-1">Credits</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.map((row) => (
                      <tr
                        key={row.uid}
                        className="cursor-pointer border-t"
                        style={{ borderColor: "var(--border)", background: selectedUid === row.uid ? "var(--surface-muted)" : undefined }}
                        tabIndex={0}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" || event.key === " ") {
                            event.preventDefault();
                            void openUser(row.uid);
                          }
                        }}
                        onClick={() => void openUser(row.uid)}
                      >
                        <td className="py-1.5 pr-3">{row.email ?? "—"}</td>
                        <td className="py-1.5 pr-3">{dateLabel(row.created_at)}</td>
                        <td className="py-1.5 pr-3">{row.city ?? "—"}</td>
                        <td className="py-1.5 pr-3">{row.inspections}</td>
                        <td className="py-1.5 pr-3">{naira.format(row.paid_ngn)}</td>
                        <td className="py-1.5">{row.credits}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {detail && (
                <div className="mt-4 border-t pt-4" style={{ borderColor: "var(--border)" }}>
                  <p className="text-sm font-semibold">{detail.user.email ?? detail.user.uid}</p>
                  <p className="muted text-xs">
                    {detail.user.uid} · {detail.user.persona} · {detail.user.city ?? "no city"} ·{" "}
                    {detail.user.onboarding_complete ? "onboarded" : "not onboarded"}
                  </p>
                  <p className="muted mt-1 text-xs">
                    {detail.inspections.length} inspections · {detail.payments.length} payments ·{" "}
                    {detail.community.helped} helped · {detail.community.credits_earned} community credits
                  </p>
                  <div className="mt-3 grid gap-4 md:grid-cols-2">
                    <div>
                      <p className="text-xs font-semibold">Recent inspections</p>
                      <InspectionsTable rows={detail.inspections.slice(0, 5)} />
                    </div>
                    <div>
                      <p className="text-xs font-semibold">Payments</p>
                      <PaymentsTable rows={detail.payments.slice(0, 5)} />
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {!loading && tab === "inspections" && (
            <div className="card mt-5 p-4">
              <p className="text-sm font-semibold">Inspections</p>
              <InspectionsTable rows={inspections} />
            </div>
          )}

          {!loading && tab === "payments" && (
            <div className="card mt-5 p-4">
              <p className="text-sm font-semibold">Payments</p>
              <PaymentsTable rows={payments} />
            </div>
          )}

          {!loading && tab === "community" && community && (
            <div className="card mt-5 p-4">
              <p className="text-sm font-semibold">Community rewards</p>
              <p className="muted mt-1 text-sm">
                {community.helped} helped buyers · {community.credits_earned} credits earned
              </p>
              {community.rewards.length === 0 ? (
                <p className="muted mt-3 text-xs">No rewards yet.</p>
              ) : (
                <ul className="mt-3 flex flex-col gap-2 text-xs">
                  {community.rewards.map((row, index) => (
                    <li key={`${row.created_at}-${index}`} className="flex flex-wrap justify-between gap-2 border-t pt-2" style={{ borderColor: "var(--border)" }}>
                      <span>{row.email ?? "—"}</span>
                      <span>{row.credits} credit · {dateLabel(row.created_at)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {!loading && tab === "audit" && (
            <div className="card mt-5 p-4">
              <p className="text-sm font-semibold">Admin audit</p>
              {audit.length === 0 ? (
                <p className="muted mt-2 text-xs">No admin actions yet.</p>
              ) : (
                <ul className="mt-2 flex flex-col gap-2 text-xs">
                  {audit.map((row, index) => (
                    <li key={`${row.created_at}-${index}`} className="flex flex-wrap justify-between gap-2 border-t pt-2" style={{ borderColor: "var(--border)" }}>
                      <span>{dateLabel(row.created_at)}</span>
                      <span className="font-semibold">{row.action}</span>
                      <span>{row.admin_email ?? row.admin_uid}</span>
                      <span className="font-mono">{row.target_uid ?? "—"}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          <p className="muted mt-6 text-xs">
            Read-only product admin. Refunds and destructive actions stay in Paystack and Render.
          </p>
        </>
      )}

      <p className="muted mt-8 text-xs">
        Protect this page with Firebase sign-in and <span className="font-mono">CHECKMOTO_ADMIN_EMAILS</span> or{" "}
        <span className="font-mono">CHECKMOTO_ADMIN_UIDS</span>. Do not link it from the public site.
      </p>
    </main>
  );
}
