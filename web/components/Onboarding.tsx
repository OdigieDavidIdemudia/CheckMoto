"use client";

import { useState } from "react";

import { api, type Me, type Persona } from "@/lib/api";
import { CONSENT_VERSION } from "@/lib/consent";

const PERSONAS: { id: Persona; label: string; blurb: string }[] = [
  { id: "beginner", label: "First-time buyer", blurb: "Plain language, no jargon" },
  { id: "everyday_driver", label: "Everyday driver", blurb: "Practical checks" },
  { id: "enthusiast", label: "Enthusiast / mechanic", blurb: "Component-level detail" },
];

const CITIES = ["Lagos", "Abuja", "Port Harcourt", "Other"];

export default function Onboarding({ me, onComplete }: { me: Me; onComplete: (me: Me) => void }) {
  const [step, setStep] = useState(0);
  const [persona, setPersona] = useState<Persona>(me.persona);
  const [city, setCity] = useState(me.city ?? "Lagos");
  const [processing, setProcessing] = useState(me.consents.processing?.granted ?? true);
  const [contribution, setContribution] = useState(me.consents.contribution?.granted ?? false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function finish() {
    setBusy(true);
    setError(null);
    try {
      const updated = await api.onboarding({
        persona,
        city,
        processing_consent: processing,
        contribution_consent: contribution,
        version: CONSENT_VERSION,
      });
      onComplete(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save your choices.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="mx-auto flex min-h-[75vh] max-w-lg flex-col gap-4">
      <div className="flex items-center justify-between">
        <img src="/logo-mark.svg" alt="CheckMoto" width={36} height={36} className="brand-mark rounded-lg" />
        <span className="muted text-xs">Step {step + 1} of 3</span>
      </div>

      {error && (
        <div className="notice" style={{ borderColor: "var(--blocker)", color: "var(--blocker)" }}>
          {error}
        </div>
      )}

      {step === 0 && (
        <>
          <div>
            <h1 className="text-2xl font-bold">How well do you know cars?</h1>
            <p className="muted mt-1 text-sm">This only changes the wording of the checklist. The score stays the same.</p>
          </div>
          <div className="flex flex-col gap-2">
            {PERSONAS.map((option) => (
              <button
                key={option.id}
                type="button"
                className="persona"
                data-active={persona === option.id}
                onClick={() => setPersona(option.id)}
              >
                <span className="block text-sm font-semibold">{option.label}</span>
                <span className="muted text-xs">{option.blurb}</span>
              </button>
            ))}
          </div>
          <button className="btn btn-primary mt-auto w-full" type="button" onClick={() => setStep(1)}>
            Continue
          </button>
        </>
      )}

      {step === 1 && (
        <>
          <div>
            <h1 className="text-2xl font-bold">Your data, your choice</h1>
            <p className="muted mt-1 text-sm">
              Two separate choices. You can change both later in Settings, and declining never blocks a grade.
            </p>
          </div>

          <label className="consent flex cursor-pointer items-start gap-3">
            <input
              type="checkbox"
              checked={processing}
              onChange={(event) => setProcessing(event.target.checked)}
              className="mt-1 h-4 w-4"
            />
            <span>
              <span className="block text-sm font-semibold">Analyse my audio and dashboard photo</span>
              <span className="muted mt-1 block text-xs leading-relaxed">
                Required only for media checks. Your clip and photo are used for that one inspection and
                deleted as soon as the verdict is saved. Without this, checklists still work.
              </span>
            </span>
          </label>

          <label className="consent flex cursor-pointer items-start gap-3">
            <input
              type="checkbox"
              checked={contribution}
              onChange={(event) => setContribution(event.target.checked)}
              className="mt-1 h-4 w-4"
            />
            <span>
              <span className="block text-sm font-semibold">Share my inspections with other buyers</span>
              <span className="muted mt-1 block text-xs leading-relaxed">
                Buyers who check the same VIN see the month, your city, the grade, the mileage and which
                checks failed. No name, photos, audio, notes or prices. Earn 1 verdict credit for every 3 buyers
                it helps, up to 3 a month. Optional. You can withdraw this in Settings and your past checks
                are removed from it.
              </span>
            </span>
          </label>

          <a className="link text-xs" href="/privacy">
            Read the full privacy notice
          </a>

          <div className="mt-auto flex gap-2">
            <button className="btn flex-1" type="button" onClick={() => setStep(0)}>
              Back
            </button>
            <button className="btn btn-primary flex-1" type="button" onClick={() => setStep(2)}>
              Continue
            </button>
          </div>
        </>
      )}

      {step === 2 && (
        <>
          <div>
            <h1 className="text-2xl font-bold">Where do you buy cars?</h1>
            <p className="muted mt-1 text-sm">Sets the price benchmark. Lagos is the default market.</p>
          </div>
          <label className="text-sm">
            <span className="muted mb-1 block text-xs">City</span>
            <select className="input" value={city} onChange={(event) => setCity(event.target.value)}>
              {CITIES.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>

          <div className="card p-4">
            <h2 className="text-sm font-bold">Summary</h2>
            <dl className="muted mt-2 space-y-1 text-xs">
              <div className="flex justify-between">
                <dt>Persona</dt>
                <dd className="text-[var(--ink)]">{PERSONAS.find((option) => option.id === persona)?.label}</dd>
              </div>
              <div className="flex justify-between">
                <dt>Media analysis</dt>
                <dd className="text-[var(--ink)]">{processing ? "On" : "Off"}</dd>
              </div>
              <div className="flex justify-between">
                <dt>Contribution</dt>
                <dd className="text-[var(--ink)]">{contribution ? "On" : "Off"}</dd>
              </div>
              <div className="flex justify-between">
                <dt>Consent version</dt>
                <dd className="font-mono text-[var(--ink)]">{CONSENT_VERSION}</dd>
              </div>
            </dl>
          </div>

          <div className="mt-auto flex gap-2">
            <button className="btn flex-1" type="button" onClick={() => setStep(1)}>
              Back
            </button>
            <button className="btn btn-primary flex-1" type="button" onClick={finish} disabled={busy}>
              {busy ? "Saving…" : "Start inspecting"}
            </button>
          </div>
        </>
      )}
    </section>
  );
}
