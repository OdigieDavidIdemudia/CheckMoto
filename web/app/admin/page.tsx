"use client";

import { useEffect, useState } from "react";

import { api, setTokenProvider } from "@/lib/api";
import {
  firebaseEnabled,
  getAccessToken,
  signInWithGoogle,
  signInWithGooglePopup,
  signOutFirebase,
  watchAuth,
} from "@/lib/firebase";

type Stats = Awaited<ReturnType<typeof api.adminStats>>;

const naira = new Intl.NumberFormat("en-NG", { style: "currency", currency: "NGN", maximumFractionDigits: 0 });

export default function AdminPage() {
  const [user, setUser] = useState<{ uid: string; email: string | null } | null>(null);
  const [ready, setReady] = useState(false);
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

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

  useEffect(() => {
    if (!user) {
      setStats(null);
      return;
    }
    setLoading(true);
    setError(null);
    api
      .adminStats()
      .then(setStats)
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load stats."))
      .finally(() => setLoading(false));
  }, [user]);

  async function google() {
    setBusy(true);
    setError(null);
    try {
      const next = await signInWithGoogle();
      if (next) setUser({ uid: next.uid, email: next.email });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed.");
    } finally {
      setBusy(false);
    }
  }

  async function googlePopup() {
    setBusy(true);
    setError(null);
    try {
      const next = await signInWithGooglePopup();
      if (next) setUser({ uid: next.uid, email: next.email });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Google popup sign-in failed.");
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    await signOutFirebase();
    setUser(null);
    setStats(null);
  }

  return (
    <main className="mx-auto min-h-screen max-w-4xl px-4 py-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="eyebrow ink">CheckMoto</p>
          <h1 className="mt-1 text-2xl font-bold">Admin</h1>
          <p className="muted text-sm">Users, inspections and payments. No personal data beyond what the API returns.</p>
        </div>
        {user && (
          <button className="btn text-xs" type="button" onClick={() => void signOut()}>
            Sign out
          </button>
        )}
      </div>

      {!firebaseEnabled && (
        <div className="notice mt-4">Firebase is not configured in this build.</div>
      )}

      {ready && !user && (
        <div className="card mt-6 p-5 text-center">
          <p className="text-sm font-semibold">Sign in with an admin account</p>
          <p className="muted mt-1 text-xs">
            Your Firebase UID must be listed in <span className="font-mono">CHECKMOTO_ADMIN_UIDS</span>.
          </p>
          <button className="btn btn-primary mt-4" type="button" onClick={google} disabled={busy || !firebaseEnabled}>
            {busy ? "Opening Google…" : "Continue with Google"}
          </button>
          <button className="btn mt-2" type="button" onClick={googlePopup} disabled={busy || !firebaseEnabled}>
            {busy ? "Opening Google…" : "Use a popup instead"}
          </button>
          <p className="muted mt-3 text-xs">
            If Google returns here without signing you in, use the popup and allow it in your browser.
          </p>
        </div>
      )}

      {user && (
        <p className="muted mt-4 text-xs">
          Signed in as {user.email ?? "no email"} · UID <span className="font-mono">{user.uid}</span>
        </p>
      )}

      {error && (
        <div className="notice mt-4" style={{ borderColor: "var(--blocker)", color: "var(--blocker)" }}>
          <p>{error}</p>
          {user && error.toLowerCase().includes("admin") && (
            <p className="mt-2 text-xs">
              This account’s UID is <span className="font-mono">{user.uid}</span>. Add it to{" "}
              <span className="font-mono">CHECKMOTO_ADMIN_UIDS</span> in Render, save, and wait for the service to
              restart.
            </p>
          )}
        </div>
      )}

      {loading && <p className="muted mt-6 text-sm">Loading stats…</p>}

      {stats && (
        <>
          <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3">
            {[
              ["Users", stats.users.toLocaleString()],
              ["Inspections", stats.inspections.toLocaleString()],
              ["Paid verdicts", stats.paid_verdicts.toLocaleString()],
              ["Payments", stats.payments.toLocaleString()],
              ["Revenue", naira.format(stats.revenue_ngn)],
              ["Credits outstanding", stats.credits_outstanding.toLocaleString()],
            ].map(([label, value]) => (
              <div key={label} className="card p-4">
                <p className="muted text-xs">{label}</p>
                <p className="mt-1 font-mono text-lg font-bold">{value}</p>
              </div>
            ))}
          </div>

          <div className="card mt-4 p-4">
            <p className="text-sm font-semibold">Recent payments</p>
            {stats.recent.length === 0 && <p className="muted mt-2 text-xs">No paid transactions yet.</p>}
            {stats.recent.length > 0 && (
              <div className="mt-2 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="muted">
                    <tr>
                      <th className="py-1 pr-3">Reference</th>
                      <th className="py-1 pr-3">Package</th>
                      <th className="py-1 pr-3">Verdicts</th>
                      <th className="py-1 pr-3">Amount</th>
                      <th className="py-1">Paid</th>
                    </tr>
                  </thead>
                  <tbody>
                    {stats.recent.map((row) => (
                      <tr key={row.reference} className="border-t" style={{ borderColor: "var(--border)" }}>
                        <td className="py-1.5 pr-3 font-mono">{row.reference.slice(0, 14)}…</td>
                        <td className="py-1.5 pr-3">{row.package}</td>
                        <td className="py-1.5 pr-3">{row.verdicts}</td>
                        <td className="py-1.5 pr-3">{naira.format(row.amount_ngn)}</td>
                        <td className="py-1.5">{row.paid_at ? new Date(row.paid_at).toLocaleDateString("en-NG") : "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <p className="muted mt-4 text-xs">
            Payments also live in the Paystack dashboard. This page is the product view: users, inspections,
            paid verdicts and outstanding credits.
          </p>
        </>
      )}

      <p className="muted mt-8 text-xs">
        Protect this page with Firebase sign-in and <span className="font-mono">CHECKMOTO_ADMIN_UIDS</span>.
        Do not link it from the public site.
      </p>
    </main>
  );
}
