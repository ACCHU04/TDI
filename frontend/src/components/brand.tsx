import { cn } from "@/lib/utils";

export function BrandMark({
  className,
  size = 40,
}: {
  className?: string;
  size?: number;
}) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      role="img"
      aria-label="TrustDTI mark"
      className={cn("shrink-0", className)}
    >
      <rect width="40" height="40" rx="12" fill="#EAF4FB" />
      <path
        d="M12 14.5L27.5 12.5L20 28L12 14.5Z"
        stroke="#2876B9"
        strokeWidth="1.6"
        strokeLinejoin="round"
        opacity="0.45"
      />
      <path
        d="M12 14.5L27.5 12.5"
        stroke="#159B85"
        strokeWidth="1.6"
        strokeLinecap="round"
        opacity="0.65"
      />
      <circle cx="12" cy="14.5" r="4.25" fill="#159B85" />
      <circle cx="27.5" cy="12.5" r="3.5" fill="#2876B9" />
      <circle cx="20" cy="28" r="4" fill="#7856A6" />
      <circle cx="20" cy="20" r="2.25" fill="#183153" />
    </svg>
  );
}

export function BrandLockup({
  className,
  compact = false,
}: {
  className?: string;
  compact?: boolean;
}) {
  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <BrandMark size={compact ? 32 : 38} />
      <div className="leading-none">
        <p
          className={cn(
            "font-semibold tracking-tight text-ink",
            compact ? "text-base" : "text-lg",
          )}
        >
          Trust<span className="text-blue">DTI</span>
        </p>
        {!compact ? (
          <p className="mt-1 text-[11px] font-medium uppercase tracking-[0.12em] text-muted">
            Evidence triage
          </p>
        ) : null}
      </div>
    </div>
  );
}
