import type { Metadata } from "next";
import Link from "next/link";

import PublicFooter from "@/components/PublicFooter";
import ThemeToggle from "@/components/ThemeToggle";

export const metadata: Metadata = {
  title: "Terms of use - CheckMoto",
};

export default function TermsPage() {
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
        <h1 className="mt-4 text-3xl font-bold">Terms of use</h1>
        <p className="muted mt-2 text-sm">Version 2026-12-08</p>

        <section className="mt-8 space-y-6 text-sm leading-relaxed">
          <div>
            <h2 className="text-lg font-bold">Who we are</h2>
            <p className="mt-2">
              CheckMoto is a trading name of <strong>David Odigie</strong>, a sole trader in Lagos State,
              Nigeria. You can contact us at <span className="font-mono">privacy@checkmoto.ng</span> or{" "}
              <a className="link" href="tel:+2349013274980">
                0901 327 4980
              </a>
              .
            </p>
          </div>

          <div>
            <h2 className="text-lg font-bold">1. What CheckMoto is</h2>
            <p className="mt-2">
              CheckMoto helps a buyer inspect a used car, understand its condition and estimate a fair Lagos
              price. It is a decision aid. It is not a physical inspection, a valuation, a warranty, insurance,
              or a vehicle-history report.
            </p>
            <p className="mt-2">
              The grade, repair estimate and fair offer depend on the answers you give, any optional media, the
              vehicle data we hold and third-party data. Hidden faults, previous repairs, title problems and
              market changes may not be detected. Always verify ownership, title and documents, and have the car
              inspected by a qualified mechanic before you pay for it.
            </p>
            <p className="mt-2">
              An A+ grade needs media confirmation. Outside our 25-model price index we do not show a price
              benchmark. An offline verdict is computed on your phone and is labelled as such.
            </p>
          </div>

          <div>
            <h2 className="text-lg font-bold">2. Accounts</h2>
            <p className="mt-2">
              You must be 18 or older to use CheckMoto. You need an account to save verdicts, buy credits and
              reopen a report. Keep your sign-in secure; you are responsible for activity on your account. Use
              one account per person and do not share or resell access.
            </p>
            <p className="mt-2">
              By creating an account or using the service, you accept these terms and the privacy notice. If
              you do not agree, do not use CheckMoto.
            </p>
          </div>

          <div>
            <h2 className="text-lg font-bold">3. Free and paid verdicts</h2>
            <p className="mt-2">
              The VIN preview and the grade are free. Unlocking a verdict gives you the fair offer, the repair
              breakdown and the seller script for that inspection. The verdict stays open in your account.
            </p>
            <p className="mt-2">
              Prices are shown in Nigerian Naira: a single verdict is ₦2,000, a five-verdict pack is ₦7,000 and a
              ten-verdict pack is ₦12,000. It is a one-time payment, not a subscription. The price shown at
              checkout is the price that applies.
            </p>
            <p className="mt-2">
              One credit unlocks one verdict. Pack credits are added to your account and are not transferable
              or exchangeable for cash. We do not currently expire credits. A credit stays on your account
              until you use it or close your account.
            </p>
          </div>

          <div>
            <h2 className="text-lg font-bold">4. Launch offer</h2>
            <p className="mt-2">
              While the launch offer is active, a new account created on or after the published start date gets
              one free, complete verdict on its first saved inspection. The offer is limited to one per account
              and 100 accounts in total. It has no cash alternative. We may end the offer when the cap is
              reached.
            </p>
            <p className="mt-2">
              Later verdicts are paid. Creating multiple accounts to repeat the offer, or otherwise abusing it,
              is not allowed.
            </p>
          </div>

          <div>
            <h2 className="text-lg font-bold">5. Payments</h2>
            <p className="mt-2">
              Payments are processed by Paystack. CheckMoto does not receive or store your card number, CVV or
              bank credentials. We store the payment reference, package, amount, status and date returned by
              Paystack so we can unlock the verdict, support you and keep our accounts.
            </p>
            <p className="mt-2">
              We may change prices. A change does not affect credits you already bought.
            </p>
          </div>

          <div>
            <h2 className="text-lg font-bold">6. Closing your account</h2>
            <p className="mt-2">
              You can delete your account in Settings and choose <strong>Delete account</strong>. The button
              removes your saved verdicts and their media, your unused credits and community rewards, your
              community history, your consent records, and your sign-in. Unused credits are not refundable
              when you close the account, except where the law requires otherwise.
            </p>
            <p className="mt-2">
              Payment records are kept for accounting, tax, disputes and fraud prevention, detached from you.
              Deleting the account does not cancel a payment already made; refunds follow section 7.
            </p>
          </div>

          <div id="refunds">
            <h2 className="text-lg font-bold">7. Refunds and cancellations</h2>
            <p className="mt-2">
              If a payment succeeds but the verdict does not unlock, contact support. We will unlock it or
              refund the payment after checking it. Duplicate or erroneous charges are refunded.
            </p>
            <p className="mt-2">
              Once a verdict is unlocked and viewed, the payment is final except where the law requires
              otherwise. A pack credit that has not been used can be dealt with under the same support process.
            </p>
          </div>

          <div>
            <h2 className="text-lg font-bold">8. Acceptable use</h2>
            <p className="mt-2">
              Use CheckMoto only for lawful purposes and only for cars you are entitled to inspect or buy. Do
              not submit another person&apos;s personal data without permission, scrape or resell the service,
              attempt to bypass the paywall, or interfere with the API or another user&apos;s account. We may
              suspend an account that abuses the service.
            </p>
          </div>

          <div>
            <h2 className="text-lg font-bold">9. Availability and changes</h2>
            <p className="mt-2">
              We aim to keep the service available, but it may be interrupted, especially when offline or when
              a third-party provider is down. We may add, change or remove features. Material changes to these
              terms will be published on this page; continuing to use CheckMoto after a change means you accept
              the updated terms.
            </p>
          </div>

          <div>
            <h2 className="text-lg font-bold">10. Liability</h2>
            <p className="mt-2">
              To the fullest extent permitted by Nigerian law, CheckMoto is not liable for indirect or
              consequential loss, loss of profit, or a buying decision you make. Our total liability for a
              paid verdict is limited to the amount you paid for that verdict. Nothing in these terms excludes
              liability that cannot lawfully be excluded.
            </p>
          </div>

          <div>
            <h2 className="text-lg font-bold">11. Governing law</h2>
            <p className="mt-2">
              These terms are governed by the laws of the Federal Republic of Nigeria. A dispute will be dealt
              with by a court of competent jurisdiction in Nigeria.
            </p>
          </div>

          <div>
            <h2 className="text-lg font-bold">12. Contact</h2>
            <p className="mt-2">
              Questions about these terms or a payment? Contact David Odigie, trading as CheckMoto, at{" "}
              <span className="font-mono">privacy@checkmoto.ng</span> or{" "}
              <a className="link" href="tel:+2349013274980">
                0901 327 4980
              </a>
              . Business location: Lagos State, Nigeria.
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
