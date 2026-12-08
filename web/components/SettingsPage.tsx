"use client";

import { useEffect, useState } from "react";

import { api, PENDING_UNLOCK_KEY, type Me, type MyCommunity, type Persona } from "@/lib/api";
import { CONSENT_VERSION } from "@/lib/consent";
import { clearLocalData } from "@/lib/db";
import { firebaseEnabled, signOutFirebase } from "@/lib/firebase";
import { VERDICT_PACKAGES } from "@/lib/pricing";

const naira = new Intl.NumberFormat("en-NG", { style: "currency", currency: "NGN", maximumFractionDigits: 0 });
const PACKS = VERDICT_PACKAGES.filter((pkg) => pkg.verdicts > 1);

const CITIES = ["Lagos", "Abuja", "Port Harcourt", "Other"];
const PERSONAS: { id: Persona; label: string }[] = [
  { id: "beginner", label: "First-time buyer" },
  { id: "everyday_driver", label: "Everyday driver" },
  { id: "enthusiast", label: "Enthusiast / mechanic" },
];

export default function SettingsPage({
  online,
  me,
  onUpdate,
  onSignOut,
}: {
  online: boolean;
  me: Me | null;
  onUpdate: (me: Me) => void;
  onSignOut: () => void;
}) {
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [credits, setCredits] = useState<number | null>(null);
  const [buying, setBuying] = useState<string | null>(null);
  const [helped, setHelped] = useState<MyCommunity | null>(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState("");
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    if (!online) return;
    let cancelled = false;
    api
      .myCommunity()
      .then((value) => {
        if (!cancelled) setHelped(value);
      })
      .catch(() => {
        if (!cancelled) setHelped(null);
      });
    return () => {
      cancelled = true;
    };
  }, [online]);

  useEffect(() => {
    if (!online || me?.owner) return;
    let cancelled = false;
    api
      .paymentMe()
      .then((wallet) => {
        if (!cancelled) setCredits(wallet.credits);
      })
      .catch(() => {
        if (!cancelled) setCredits(null);
      });
    return () => {
      cancelled = true;
    };
  }, [online, me?.owner]);

  async function buy(packageId: string) {
    setBuying(packageId);
    setMessage(null);
    try {
      const { authorization_url } = await api.initializePayment(packageId);
      if (!authorization_url) throw new Error("no checkout url");
      sessionStorage.removeItem(PENDING_UNLOCK_KEY); // a pack unlocks nothing by itself
      window.location.assign(authorization_url);
    } catch {
      setMessage("Could not start the payment. Check your connection and try again.");
      setBuying(null);
    }
  }

  async function update(patch: { persona?: Persona; city?: string }) {
    setBusy(true);
    setMessage(null);
    try {
      onUpdate(await api.updateProfile(patch));
      setMessage("Saved.");
    } catch {
      setMessage("Could not save that change.");
    } finally {
      setBusy(false);
    }
  }

  async function consent(scope: "processing" | "contribution", granted: boolean) {
    setBusy(true);
    setMessage(null);
    try {
      onUpdate(await api.setConsent(scope, granted, CONSENT_VERSION));
      setMessage(granted ? "Consent recorded." : "Consent withdrawn. Future media will exclude this.");
    } catch {
      setMessage("Could not record that choice.");
    } finally {
      setBusy(false);
    }
  }

  async function clear() {
    if (!window.confirm("Delete verdicts and cached data on this phone? Verdicts already synced to the server stay.")) return;
    await clearLocalData();
    setMessage("Local data cleared.");
  }

  async function deleteAccount() {
    if (deleteConfirm.trim().toUpperCase() !== "DELETE") return;
    setDeleting(true);
    setMessage(null);
    try {
      await api.deleteAccount("DELETE");
      try {
        await clearLocalData();
      } catch {
        /* local cache cleanup must not block the server deletion */
      }
      try {
        localStorage.removeItem("checkmoto.authHint");
        sessionStorage.clear();
      } catch {
        /* storage can be blocked */
      }
      try {
        await signOutFirebase();
      } catch {
        /* the server already deleted the Firebase user */
      }
      onSignOut();
      window.location.assign("/");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Could not delete your account. Try again.");
      setDeleting(false);
    }
  }

  const processing = me?.consents.processing?.granted ?? true;
  const contribution = me?.consents.contribution?.granted ?? false;

  return (
    <section className="flex flex-col gap-4">
      <h1 className="text-xl font-bold">Settings</h1>

      {message && <div className="notice">{message}</div>}

      <div className="card p-4">
        <h2 className="text-sm font-bold">Account</h2>
        <p className="muted mt-1 text-sm">{me?.email ?? "Local mode on this device"}</p>
        <div className="mt-2 flex flex-wrap gap-2">
          <span className="chip" style={{ color: online ? "var(--ready)" : "var(--warning)" }}>
            {online ? "Server reachable" : "Offline"}
          </span>
        </div>
        {firebaseEnabled && (
          <button
            className="btn mt-3"
            type="button"
            onClick={async () => {
              await signOutFirebase();
              onSignOut();
            }}
          >
            Sign out
          </button>
        )}
      </div>

      <div className="card danger-zone p-4">
        <h2 className="text-sm font-bold">Delete account</h2>
        {!deleteOpen ? (
          <>
            <p className="muted mt-1 text-sm">
              Permanently remove your saved verdicts, inspection media, credits and community history.
              Payment records are kept for accounting and detached from you.
            </p>
            <button
              className="btn btn-danger mt-3"
              type="button"
              disabled={!online}
              onClick={() => {
                setDeleteOpen(true);
                setDeleteConfirm("");
                setMessage(null);
              }}
            >
              Delete account
            </button>
            {!online && <p className="muted mt-2 text-xs">Connect to delete your account.</p>}
          </>
        ) : (
          <div className="delete-confirm">
            <p className="text-sm font-semibold">This cannot be undone.</p>
            <ul className="danger-list mt-2">
              <li>Your saved verdicts and their media</li>
              <li>Your credits and community rewards</li>
              <li>Your community history and consent records</li>
              <li>Your sign-in</li>
            </ul>
            <p className="muted mt-2 text-xs">
              Payment records are kept only for accounting, tax, disputes and fraud prevention, with
              your details removed. Read the{" "}
              <a className="link" href="/privacy#delete-account">
                deletion section in the privacy notice
              </a>
              .
            </p>
            <label className="mt-3 block text-sm">
              <span className="muted mb-1 block text-xs">Type DELETE to confirm</span>
              <input
                className="input font-mono"
                value={deleteConfirm}
                autoComplete="off"
                spellCheck={false}
                onChange={(event) => setDeleteConfirm(event.target.value)}
              />
            </label>
            <div className="mt-3 flex flex-wrap gap-2">
              <button
                className="btn"
                type="button"
                disabled={deleting}
                onClick={() => {
                  setDeleteOpen(false);
                  setDeleteConfirm("");
                }}
              >
                Cancel
              </button>
              <button
                className="btn btn-danger"
                type="button"
                disabled={deleting || deleteConfirm.trim().toUpperCase() !== "DELETE"}
                onClick={() => void deleteAccount()}
              >
                {deleting ? "Deleting…" : "Delete my account"}
              </button>
            </div>
          </div>
        )}
      </div>

      {me?.owner ? (
        <div className="card p-4">
          <h2 className="text-sm font-bold">Owner access</h2>
          <p className="muted mt-1 text-sm">
            Unlimited verdicts are enabled for this account. You will not be charged for a verdict.
          </p>
        </div>
      ) : (
        <div className="card p-4">
          <h2 className="text-sm font-bold">Verdict credits</h2>
          <p className="muted mt-1 text-sm">
            {credits === null
              ? online
                ? "Checking your balance…"
                : "Connect to see your balance."
              : `${credits} ${credits === 1 ? "credit" : "credits"} available. One credit unlocks one verdict.`}
          </p>
          <div className="mt-3 grid grid-cols-2 gap-2">
            {PACKS.map((pkg) => (
              <button
                key={pkg.id}
                className="btn"
                type="button"
                disabled={!online || buying !== null}
                onClick={() => void buy(pkg.id)}
              >
                {buying === pkg.id ? "Opening checkout…" : `Buy ${pkg.verdicts} for ${naira.format(pkg.priceNgn)}`}
              </button>
            ))}
          </div>
          <p className="muted mt-2 text-xs">One-time payment through Paystack. CheckMoto never sees your card.</p>
        </div>
      )}

      <div className="card p-4">
        <h2 className="text-sm font-bold">Inspection style</h2>
        <label className="mt-2 block text-sm">
          <span className="muted mb-1 block text-xs">Persona</span>
          <select
            className="input"
            value={me?.persona ?? "beginner"}
            disabled={busy}
            onChange={(event) => void update({ persona: event.target.value as Persona })}
          >
            {PERSONAS.map((option) => (
              <option key={option.id} value={option.id}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <label className="mt-3 block text-sm">
          <span className="muted mb-1 block text-xs">City</span>
          <select
            className="input"
            value={me?.city ?? "Lagos"}
            disabled={busy}
            onChange={(event) => void update({ city: event.target.value })}
          >
            {CITIES.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="card p-4">
        <h2 className="text-sm font-bold">Data and privacy</h2>
        <label className="mt-3 flex cursor-pointer items-start gap-3 text-sm">
          <input
            type="checkbox"
            checked={processing}
            disabled={busy}
            onChange={(event) => void consent("processing", event.target.checked)}
            className="mt-0.5 h-4 w-4"
          />
          <span>
            <span className="font-semibold">Analyse my audio and photos</span>
            <span className="muted block text-xs">Off means media capture is disabled; checklists still work.</span>
          </span>
        </label>
        <label className="mt-3 flex cursor-pointer items-start gap-3 text-sm">
          <input
            type="checkbox"
            checked={contribution}
            disabled={busy}
            onChange={(event) => void consent("contribution", event.target.checked)}
            className="mt-0.5 h-4 w-4"
          />
          <span>
            <span className="font-semibold">Share my inspections with other buyers</span>
            <span className="muted block text-xs">
              Buyers who check the same VIN see the month, your city, the grade, the mileage and which checks
              failed. No name, photos, audio, notes or prices. Earn 1 verdict credit for every 3 buyers it
              helps, up to 3 a month.
            </span>
          </span>
        </label>
        {helped && (contribution || helped.helped > 0) && (
          <p className="muted mt-2 text-xs">
            Your shared inspections helped {helped.helped} {helped.helped === 1 ? "buyer" : "buyers"} ·{" "}
            {helped.credits_earned} {helped.credits_earned === 1 ? "credit" : "credits"} earned
          </p>
        )}
        <div className="mt-3 flex flex-wrap gap-2">
          <a className="btn" href="/privacy">
            Privacy notice
          </a>
          <button className="btn" type="button" onClick={clear}>
            Clear data on this phone
          </button>
        </div>
      </div>

      <div className="card p-4">
        <h2 className="text-sm font-bold">About</h2>
        <p className="muted mt-1 text-sm">CheckMoto 0.1.0</p>
        <p className="muted mt-2 text-xs">
          Audio tagging: YAMNet (Apache-2.0). Image embeddings: CLIP ViT-B/32 (MIT). Market prices are
          estimates until the price indexer ships.
        </p>
      </div>
    </section>
  );
}
