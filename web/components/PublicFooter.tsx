export default function PublicFooter() {
  const whatsapp = (process.env.NEXT_PUBLIC_SUPPORT_WHATSAPP || "").replace(/\D/g, "");
  return (
    <footer className="public-footer">
      <div className="grid gap-6 sm:grid-cols-3">
        <div>
          <div className="flex items-center gap-3">
            <img src="/logo-mark.svg" alt="CheckMoto" width={32} height={32} className="brand-mark rounded-lg" />
            <p className="wordmark text-[15px]">
              Check<span>Moto</span>
            </p>
          </div>
          <p className="muted mt-2 max-w-xs text-xs leading-relaxed">
            Know the car, the condition and the price before you pay.
          </p>
        </div>
        <div>
          <p className="text-xs font-bold uppercase tracking-wide">Product</p>
          <div className="mt-2 flex flex-col gap-2 text-sm">
            <a className="muted" href="/#how">How it works</a>
            <a className="muted" href="/#what-you-get">What you get</a>
            <a className="muted" href="/#faq">FAQ</a>
          </div>
        </div>
        <div>
          <p className="text-xs font-bold uppercase tracking-wide">Legal</p>
          <div className="mt-2 flex flex-col gap-2 text-sm">
            <a className="muted" href="/privacy">Privacy</a>
            <a className="muted" href="/terms">Terms</a>
            {whatsapp ? (
              <a
                className="muted"
                href={`https://wa.me/${whatsapp}?text=${encodeURIComponent("Hi CheckMoto, I need help with my inspection.")}`}
                target="_blank"
                rel="noreferrer noopener"
              >
                WhatsApp support
              </a>
            ) : (
              <a className="muted" href="mailto:privacy@checkmoto.ng">Contact</a>
            )}
          </div>
        </div>
      </div>
      <p className="muted mt-6 text-xs">© 2026 CheckMoto. Built for Nigerian buyers.</p>
    </footer>
  );
}
