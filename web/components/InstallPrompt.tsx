"use client";

import { useEffect, useState } from "react";

type InstallPromptEvent = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
};

const DISMISS_KEY = "checkmoto.install.dismissedAt";
const DISMISS_DAYS = 30;

function isStandalone() {
  if (typeof window === "undefined") return false;
  return (
    window.matchMedia("(display-mode: standalone)").matches ||
    (window.navigator as Navigator & { standalone?: boolean }).standalone === true
  );
}

function isIosSafari() {
  if (typeof navigator === "undefined") return false;
  const ua = navigator.userAgent;
  const ios =
    /iphone|ipad|ipod/i.test(ua) ||
    (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const safari = /safari/i.test(ua) && !/crios|fxios|edgios|chrome|android/i.test(ua);
  return ios && safari;
}

function recentlyDismissed() {
  try {
    const at = Number(localStorage.getItem(DISMISS_KEY) ?? 0);
    return at > 0 && Date.now() - at < DISMISS_DAYS * 24 * 60 * 60 * 1000;
  } catch {
    return false;
  }
}

export default function InstallPrompt() {
  const [open, setOpen] = useState(false);
  const [mode, setMode] = useState<"native" | "ios">("native");
  const [hasTabs, setHasTabs] = useState(false);
  const [installing, setInstalling] = useState(false);
  const [showIosHelp, setShowIosHelp] = useState(false);

  useEffect(() => {
    if (isStandalone() || recentlyDismissed()) return;

    function reveal(nextMode: "native" | "ios") {
      setHasTabs(Boolean(document.querySelector(".tabbar")));
      setMode(nextMode);
      setOpen(true);
    }

    // The inline listener in layout.tsx stashes the event early and pings us here,
    // so we do not miss it when it fires before hydration finishes.
    function onInstallable() {
      reveal("native");
    }
    function onInstalled() {
      setOpen(false);
      try {
        localStorage.setItem(DISMISS_KEY, String(Date.now()));
      } catch {
        // Storage can be blocked; the prompt simply reappears next visit.
      }
    }

    window.addEventListener("checkmoto:installable", onInstallable);
    window.addEventListener("appinstalled", onInstalled);

    const timer = window.setTimeout(() => {
      const hasEvent = Boolean(
        (window as Window & { __checkmotoInstallPrompt?: InstallPromptEvent })
          .__checkmotoInstallPrompt,
      );
      if (hasEvent) reveal("native");
      else if (isIosSafari()) reveal("ios");
    }, 3000);

    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("checkmoto:installable", onInstallable);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, []);

  useEffect(() => {
    if (!open) return;
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") dismiss();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  function dismiss() {
    setOpen(false);
    try {
      localStorage.setItem(DISMISS_KEY, String(Date.now()));
    } catch {
      // Ignore blocked storage.
    }
  }

  async function install() {
    const promptEvent = (
      window as Window & { __checkmotoInstallPrompt?: InstallPromptEvent }
    ).__checkmotoInstallPrompt;

    if (!promptEvent) {
      setShowIosHelp(true);
      return;
    }

    setInstalling(true);
    try {
      await promptEvent.prompt();
      const choice = await promptEvent.userChoice;
      (window as Window & { __checkmotoInstallPrompt?: InstallPromptEvent })
        .__checkmotoInstallPrompt = undefined;
      if (choice.outcome === "accepted") setOpen(false);
      else dismiss();
    } catch {
      setShowIosHelp(true);
    } finally {
      setInstalling(false);
    }
  }

  if (!open) return null;

  return (
    <div className="install-prompt" role="dialog" aria-labelledby="install-title" data-tabs={hasTabs}>
      <div className="install-prompt-card">
        <div className="install-prompt-head">
          <img src="/logo-mark.svg" alt="" width={40} height={40} className="brand-mark rounded-lg" />
          <div className="install-prompt-copy">
            <h2 id="install-title" className="text-sm font-bold">
              Install CheckMoto
            </h2>
            <p className="muted text-xs">
              You&rsquo;re in a browser. Add CheckMoto to your home screen for one-tap checks and
              offline use.
            </p>
          </div>
          <button type="button" className="install-close" aria-label="Not now" onClick={dismiss}>
            ×
          </button>
        </div>

        {mode === "ios" ? (
          <div className="notice mt-3 text-xs">
            {showIosHelp ? (
              <>
                Tap the <strong>Share</strong> button in Safari, then choose{" "}
                <strong>Add to Home Screen</strong>.
              </>
            ) : (
              <>This takes two taps on iPhone: Share, then Add to Home Screen.</>
            )}
          </div>
        ) : (
          showIosHelp && (
            <div className="notice mt-3 text-xs">
              Your browser did not offer the install dialog. Use its menu and choose{" "}
              <strong>Install app</strong> or <strong>Add to Home screen</strong>.
            </div>
          )
        )}

        <div className="install-prompt-actions">
          <button type="button" className="btn btn-ghost" onClick={dismiss}>
            Not now
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={install}
            disabled={installing}
          >
            {installing ? "Opening…" : mode === "ios" ? "Show me how" : "Install app"}
          </button>
        </div>
      </div>
    </div>
  );
}
