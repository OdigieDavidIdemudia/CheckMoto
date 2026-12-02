"use client";

import { useEffect, useState } from "react";

import { firebaseEnabled, signInWithEmail, signInWithGoogle, signUpWithEmail } from "@/lib/firebase";

function friendlyAuthError(err: unknown): string {
  const code = (err as { code?: string })?.code || "";
  if (code.includes("popup-blocked")) return "Your browser blocked the Google window. Allow pop-ups, or use email below.";
  if (code.includes("operation-not-allowed")) return "Google sign-in is not enabled for this app yet.";
  if (code.includes("unauthorized-domain")) return "This domain is not authorised for sign-in.";
  if (code.includes("network-request-failed")) return "Network problem. Check your connection and try again.";
  if (code.includes("wrong-password") || code.includes("invalid-credential")) return "That email and password do not match.";
  if (code.includes("user-not-found")) return "No account with that email. Create one instead.";
  if (code.includes("email-already-in-use")) return "That email already has an account. Sign in instead.";
  if (err instanceof Error) return err.message;
  return "Sign-in failed. Try again.";
}

export default function SignIn({ onSignedIn }: { onSignedIn: () => void }) {
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [googleBusy, setGoogleBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const stored = sessionStorage.getItem("checkmoto.authError");
    if (stored) {
      setError(friendlyAuthError(stored));
      sessionStorage.removeItem("checkmoto.authError");
    }
  }, []);

  async function google() {
    setGoogleBusy(true);
    setError(null);
    try {
      const user = await signInWithGoogle();
      if (user) onSignedIn();
    } catch (err) {
      setError(friendlyAuthError(err));
    } finally {
      setGoogleBusy(false);
    }
  }

  async function emailSubmit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "signup") await signUpWithEmail(email, password, name || email.split("@")[0]);
      else await signInWithEmail(email, password);
      onSignedIn();
    } catch (err) {
      setError(friendlyAuthError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="mx-auto flex min-h-[70vh] max-w-md flex-col justify-center gap-4">
      <div className="text-center">
        <img src="/logo-mark.svg" alt="CheckMoto" width={64} height={64} className="brand-mark mx-auto rounded-xl" />
        <h1 className="mt-4 text-2xl font-bold">Welcome to CheckMoto</h1>
        <p className="muted mt-1 text-sm">Sign in to keep your verdicts across devices.</p>
      </div>

      {!firebaseEnabled && (
        <div className="notice">
          Firebase is not configured in this build, so the app runs in local mode. Add the
          <span className="font-mono"> NEXT_PUBLIC_FIREBASE_* </span> values to enable accounts.
        </div>
      )}

      {error && (
        <div className="notice" style={{ borderColor: "var(--blocker)", color: "var(--blocker)" }}>
          {error}
        </div>
      )}

      <button className="btn" type="button" onClick={google} disabled={googleBusy || !firebaseEnabled}>
        {googleBusy ? "Opening Google…" : "Continue with Google"}
      </button>
      <p className="muted -mt-2 text-center text-xs">
        On a phone, Google opens in this browser and returns here.
      </p>

      <form className="card flex flex-col gap-3 p-4" onSubmit={emailSubmit}>
        <div className="flex gap-2">
          <button
            type="button"
            className="btn flex-1 text-xs"
            data-active={mode === "signin"}
            style={mode === "signin" ? { borderColor: "var(--accent)" } : undefined}
            onClick={() => setMode("signin")}
          >
            Sign in
          </button>
          <button
            type="button"
            className="btn flex-1 text-xs"
            style={mode === "signup" ? { borderColor: "var(--accent)" } : undefined}
            onClick={() => setMode("signup")}
          >
            Create account
          </button>
        </div>

        {mode === "signup" && (
          <label className="text-sm">
            <span className="muted mb-1 block text-xs">Name</span>
            <input className="input" value={name} onChange={(event) => setName(event.target.value)} />
          </label>
        )}
        <label className="text-sm">
          <span className="muted mb-1 block text-xs">Email</span>
          <input
            className="input"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
          />
        </label>
        <label className="text-sm">
          <span className="muted mb-1 block text-xs">Password</span>
          <input
            className="input"
            type="password"
            autoComplete={mode === "signup" ? "new-password" : "current-password"}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            minLength={6}
            required
          />
        </label>
        <button className="btn btn-primary" type="submit" disabled={busy || !firebaseEnabled}>
          {busy ? "Please wait…" : mode === "signup" ? "Create account" : "Sign in"}
        </button>
        <p className="muted text-xs">
          By continuing you agree to the{" "}
          <a className="link" href="/terms">
            terms of use
          </a>{" "}
          and the{" "}
          <a className="link" href="/privacy">
            privacy notice
          </a>
          . You choose data-sharing options in the next step.
        </p>
      </form>
    </section>
  );
}
