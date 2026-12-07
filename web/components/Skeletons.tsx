export function Skeleton({ className = "" }: { className?: string }) {
  return <span className={`skeleton ${className}`.trim()} aria-hidden="true" />;
}

/** A page-shaped placeholder for lazily loaded screens. */
export function PageSkeleton({ label = "Loading" }: { label?: string }) {
  return (
    <div className="page-skeleton" role="status" aria-live="polite">
      <span className="sr-only">{label}</span>
      <div className="page-skeleton-head">
        <Skeleton className="h-10 w-10 rounded-lg" />
        <div className="flex-1">
          <Skeleton className="h-4 w-32" />
          <Skeleton className="mt-2 h-3 w-48" />
        </div>
      </div>
      <Skeleton className="mt-6 h-24 w-full" />
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <Skeleton className="h-20 w-full" />
        <Skeleton className="h-20 w-full" />
      </div>
      <Skeleton className="mt-3 h-14 w-full" />
    </div>
  );
}

/** Mirrors the VIN preview result card while NHTSA responds.
 * The caller owns the live announcement, so this is hidden from assistive tech. */
export function VinPreviewSkeleton() {
  return (
    <div className="card vin-skeleton mx-auto mt-3 max-w-xl p-4" aria-hidden="true">
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1">
          <Skeleton className="h-3 w-24" />
          <Skeleton className="mt-2 h-5 w-44" />
          <Skeleton className="mt-2 h-3 w-32" />
        </div>
        <Skeleton className="h-6 w-20 rounded-full" />
      </div>
      <Skeleton className="mt-4 h-20 w-full" />
      <div className="mt-3 grid grid-cols-2 gap-2">
        <Skeleton className="h-16 w-full" />
        <Skeleton className="h-16 w-full" />
      </div>
      <Skeleton className="mt-3 h-10 w-full" />
    </div>
  );
}

/** A short row placeholder for inline panels. */
export function RowsSkeleton({ rows = 2 }: { rows?: number }) {
  return (
    <div className="rows-skeleton" role="status" aria-live="polite">
      <span className="sr-only">Loading</span>
      {Array.from({ length: rows }).map((_, index) => (
        <Skeleton key={index} className="h-12 w-full" />
      ))}
    </div>
  );
}
