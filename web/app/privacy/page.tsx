import type { Metadata } from "next";
import Link from "next/link";

import PublicFooter from "@/components/PublicFooter";
import ThemeToggle from "@/components/ThemeToggle";

export const metadata: Metadata = {
  title: "Privacy and consent — CheckMoto",
};

export default function PrivacyPage() {
  return (
    <main className="app-main app-main--public">
      <header className="public-nav">
        <Link href="/" className="flex items-center gap-3">
          <img src="/logo-mark.svg" alt="CheckMoto" width={36} height={36} className="brand-mark rounded-lg" />
          <span className="wordmark text-[15px]">
            Check<span>Moto</span>
          </span>
        </Link>
        <nav className="public-nav-links" aria-label="Homepage sections">
          <Link href="/#what-you-get">What you get</Link>
          <Link href="/#how">How it works</Link>
          <Link href="/#faq">FAQ</Link>
        </nav>
        <div className="public-nav-actions">
          <ThemeToggle />
          <a href="/" className="btn btn-ghost text-xs sm:text-sm">
            Log in
          </a>
          <Link href="/" className="btn btn-primary text-xs sm:text-sm">
            Start free check
          </Link>
        </div>
      </header>

      <div className="mx-auto max-w-2xl">
        <h1 className="mt-4 text-3xl font-bold">Privacy and consent</h1>
        <p className="muted mt-2 text-sm">Version 2026-12-08</p>

        <section className="mt-8 space-y-6 text-sm leading-relaxed">
        <div>
          <h2 className="text-lg font-bold">Who we are</h2>
          <p className="mt-2">
            CheckMoto is a trading name of <strong>David Odigie</strong>, a sole trader in Lagos State,
            Nigeria. Contact us at <span className="font-mono">privacy@checkmoto.ng</span> or{" "}
            <a className="link" href="tel:+2349013274980">
              0901 327 4980
            </a>
            .
          </p>
        </div>
        <div>
          <h2 className="text-lg font-bold">What we collect</h2>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            <li>Your VIN and inspection answers, plus the asking price you enter.</li>
            <li>Optional engine audio, and optional photos of the engine bay, dashboard, interior and wheels.</li>
            <li>A VIN plate or engine-number photo, only if the VIN cannot be read.</li>
            <li>Your account identifier and email from Firebase Authentication.</li>
            <li>
              Payment records from Paystack: reference, package, amount, status and date. We do not receive
              your card number, CVV or bank credentials.
            </li>
            <li>Your credit balance, unlocked verdicts and, if you use the launch offer, its one-per-account grant.</li>
            <li>Support messages you send us.</li>
          </ul>
        </div>

        <div>
          <h2 className="text-lg font-bold">Why we collect it</h2>
          <p className="mt-2">
            To grade the car, estimate Lagos repair costs, and write a negotiation script. Media is used only to
            check the answers you choose to verify. Payment data is used to unlock the verdict you bought,
            maintain your credit balance, prevent duplicate charges and support you. Nothing is used for
            advertising, and we do not sell data.
          </p>
        </div>

        <div>
          <h2 className="text-lg font-bold">Consent</h2>
          <p className="mt-2">
            Audio and photos are optional and off by default. We ask separately, before the microphone or camera
            is used, and we record that consent with the inspection. This includes the VIN plate photo when the
            VIN cannot be read. You can decline and still get a grade from the checklist.
          </p>
          <p className="mt-2">
            Sharing an inspection with other buyers is a separate, optional contribution consent. It is off by
            default. When it is on, other signed-in users who enter the same VIN can see the month of the
            inspection, your city, the grade and score, the odometer reading if you entered one, whether a
            critical fault was found, and which checklist items you marked faulty or worn. Accounts that inspect
            five or more different cars in 30 days are labelled as frequent inspectors, without a name. Anyone
            using the public VIN preview can see only how many shared inspections exist, the latest month,
            grade and mileage, and a warning if the mileage went down. We never show your name, email, photos,
            audio, notes, asking price, offer or contact details. Withdrawing that consent removes your
            inspections from community results, including earlier ones. Verdict credits already earned for
            helping other buyers are kept.
          </p>
        </div>

        <div>
          <h2 className="text-lg font-bold">Where it is stored</h2>
          <p className="mt-2">
            Structured data is stored in a private PostgreSQL database. Media is stored on a private server
            disk and is never served from a public URL; only you can fetch it through the authenticated API.
            Card payments are processed by Paystack under its own privacy terms; CheckMoto stores only the
            transaction reference and the payment details needed to reconcile the purchase. Audio and photos
            are sent to Google Gemini only when cloud analysis is enabled, for the purpose of grading that
            inspection.
          </p>
        </div>

        <div>
          <h2 className="text-lg font-bold">Admin access</h2>
          <p className="mt-2">
            Only allowlisted admin accounts can open the internal admin page. Access requires a verified
            admin email or a Firebase UID set on the server. The admin view can show account email, city,
            inspection summaries and payment records so support can answer questions. It does not show
            buyer photos, audio or inspection notes. Opening a user record writes an entry to the admin
            audit log.
          </p>
        </div>

        <div>
          <h2 className="text-lg font-bold">Cookies and analytics</h2>
          <p className="mt-2">
            We use only the storage needed to keep you signed in, save offline inspections, remember your
            theme and consent choices, and complete the payment flow. We do not use advertising pixels,
            marketing cookies or third-party analytics.
          </p>
        </div>

        <div>
          <h2 className="text-lg font-bold">Who processes it</h2>
          <p className="mt-2">
            Firebase Authentication handles sign-in, Paystack handles card payments, Neon stores the
            database, Render runs the API, Firebase Hosting serves the site, and Google Gemini processes
            optional media for grading. VIN facts come from NHTSA vPIC and NHTSA recall data. These providers
            process data under their own terms.
          </p>
        </div>

        <div>
          <h2 className="text-lg font-bold">How long we keep it</h2>
          <p className="mt-2">
            Audio, photos and VIN plate pictures are deleted as soon as the verdict is saved. We keep only
            the report, the grade, and a cryptographic fingerprint (SHA-256) of each file so you can show
            the report was not altered. Reports stay until you delete them. Payment, credit and launch-offer
            records stay while your account is active and for as long as we need them for accounting,
            disputes, fraud prevention or a legal obligation. Consent records are kept with the inspection
            so we can show what you agreed to and when.
          </p>
        </div>

        <div id="delete-account">
          <h2 className="text-lg font-bold">Delete your account</h2>
          <p className="mt-2">
            Signed in? Open Settings and choose <strong>Delete account</strong>. The button removes your
            saved verdicts and their media, your credits and community rewards, your community history,
            your consent records, and your Firebase sign-in. It cannot be undone.
          </p>
          <p className="mt-2">
            Payment records are kept for accounting, tax, disputes and fraud prevention. They are detached
            from your account and the Paystack payload is removed; we keep only the payment reference,
            package, amount, status and date. Your email is not kept with those records. If you cannot
            sign in, email <span className="font-mono">privacy@checkmoto.ng</span> and we will delete the
            account after verifying ownership.
          </p>
        </div>

        <div>
          <h2 className="text-lg font-bold">Your rights</h2>
          <p className="mt-2">
            Under the Nigeria Data Protection Act 2023 you can access, correct, or delete your data, withdraw
            consent at any time, and complain to the Nigeria Data Protection Commission. Withdrawing processing
            consent stops future media analysis; it does not change inspections already completed. Withdrawing
            contribution consent also removes your inspections from community results. Some payment records may
            be kept after a deletion request where the law requires it, for example for tax, accounting or
            dispute records.
          </p>
        </div>

        <div>
          <h2 className="text-lg font-bold">Contact</h2>
          <p className="mt-2">
            Privacy requests and payment support: <span className="font-mono">privacy@checkmoto.ng</span>.
          </p>
          <p className="mt-2">
            Read the <a className="link" href="/terms">terms of use</a> for the paid verdict, credit and launch-offer
            rules.
          </p>
        </div>

        <p className="muted border-t pt-4 text-xs" style={{ borderColor: "var(--border)" }}>
          Last updated 8 December 2026.
        </p>
      </section>
        <PublicFooter />
      </div>
    </main>
  );
}
