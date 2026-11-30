export const CONSENT_VERSION = "2026-11-29";
const KEY = "checkmoto.consent";

export interface ConsentState {
  audio: boolean;
  photo: boolean;
  version: string;
  acceptedAt: string | null;
}

const EMPTY: ConsentState = { audio: false, photo: false, version: CONSENT_VERSION, acceptedAt: null };

export function loadConsent(): ConsentState {
  if (typeof window === "undefined") return EMPTY;
  try {
    const raw = window.localStorage.getItem(KEY);
    if (!raw) return EMPTY;
    const parsed = JSON.parse(raw) as Partial<ConsentState>;
    if (parsed.version !== CONSENT_VERSION) return EMPTY;
    return {
      audio: Boolean(parsed.audio),
      photo: Boolean(parsed.photo),
      version: CONSENT_VERSION,
      acceptedAt: parsed.acceptedAt ?? null,
    };
  } catch {
    return EMPTY;
  }
}

export function recordConsent(patch: Partial<Pick<ConsentState, "audio" | "photo">>): ConsentState {
  const current = loadConsent();
  const next: ConsentState = {
    ...current,
    ...patch,
    version: CONSENT_VERSION,
    acceptedAt: new Date().toISOString(),
  };
  if (typeof window !== "undefined") {
    window.localStorage.setItem(KEY, JSON.stringify(next));
  }
  return next;
}

export function withdrawConsent(): ConsentState {
  if (typeof window !== "undefined") window.localStorage.removeItem(KEY);
  return EMPTY;
}
