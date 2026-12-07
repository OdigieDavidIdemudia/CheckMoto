export default function BrandLoader({
  label = "Loading CheckMoto",
  compact = false,
}: {
  label?: string;
  compact?: boolean;
}) {
  return (
    <div
      className={`brand-loader${compact ? " brand-loader-compact" : ""}`}
      role="status"
      aria-live="polite"
      aria-label={label}
    >
      <span className="brand-loader-mark" aria-hidden="true">
        <span className="brand-loader-ring" />
        <img src="/logo-mark.svg" alt="" width={48} height={48} />
      </span>
      <span className="brand-loader-label">{label}</span>
    </div>
  );
}
