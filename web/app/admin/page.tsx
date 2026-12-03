"use client";

import { useEffect, useState } from "react";

import { api, setTokenProvider } from "@/lib/api";
import {
  firebaseEnabled,
  friendlyAuthError,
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
  const [admin, setAdmin] = useState<boolean | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [accessError, setAccessError] = useState<string | null>(null);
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
      setAdmin(null);
      setStats(null);
      setAccessError(null);
      setLoading(false);
      return;
    }
    let cancelled = false;
    setAdmin(null);
    setStats(null);
    setAccessError(null);
    setError(null);
    setLoading(true);
    (async () => {
      try {
        // Check the admin allowlist first, so a 403 is shown as access denied,
        // not as another sign-in prompt.
        await api.adminMe();
        if (cancelled) return;
        setAdmin(true);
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
        return;
      }
      try {
        const data = await api.adminStats();
        if (!cancelled) setStats(data);
      } catch (err) {
        if (!cancelled) setAccessError(err instanceof Error ? err.message : "Could not load stats.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [user]);

  async function google() {
    setBusy(true);
    setError(null);
    try {
      const next = await signInWithGoogle();
      if (next) setUser({ uid: next.uid, email: next.email });
    } catch (err) {
      setError(friendlyAuthError(err));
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
      setError(friendlyAuthError(err));
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    await signOutFirebase();
    setUser(null);
    setAdmin(null);
    setStats(null);
    setAccessError(null);
    setError(null);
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
            Your verified admin email or Firebase UID must be in{" "}
            <span className="font-mono">CHECKMOTO_ADMIN_EMAILS</span> or{" "}
            <span className="font-mono">CHECKMOTO_ADMIN_UIDS</span>.
          </p>
          <button
            className="btn btn-primary mt-4"
            type="button"
            onClick={googlePopup}
            disabled={busy || !firebaseEnabled}
          >
            {busy ? "Opening Google…" : "Continue with Google"}
          </button>
          <button className="btn mt-2" type="button" onClick={google} disabled={busy || !firebaseEnabled}>
            {busy ? "Opening Google…" : "Use redirect instead"}
          </button>
          <p className="muted mt-3 text-xs">
            Google opens in a secure window. If your browser blocks it, use the redirect instead.
          </p>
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

      {user && admin === true && accessError && (
        <div className="notice mt-4" style={{ borderColor: "var(--blocker)", color: "var(--blocker)" }}>
          <p>{accessError}</p>
        </div>
      )}

      {admin === true && loading && <p className="muted mt-6 text-sm">Loading stats…</p>}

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
        Protect this page with Firebase sign-in and <span className="font-mono">CHECKMOTO_ADMIN_EMAILS</span> or{" "}
        <span className="font-mono">CHECKMOTO_ADMIN_UIDS</span>. Do not link it from the public site.
      </p>
    </main>
  );
}
