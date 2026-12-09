export function Logo({
  className = '',
  compact = false,
}: {
  className?: string
  /** Hide the wordmark on small screens, leaving only the icon. */
  compact?: boolean
}) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      {/* A 300 degree ring with a dot in the gap: the same shape as the progress ring. */}
      <svg viewBox="0 0 32 32" aria-hidden className="size-8">
        <circle
          cx="16"
          cy="16"
          r="11"
          fill="none"
          strokeWidth="4.5"
          strokeDasharray="57.6 11.5"
          transform="rotate(-15 16 16)"
          className="stroke-accent"
        />
        <circle cx="23.8" cy="8.2" r="2.6" className="fill-accent" />
      </svg>
      <span
        className={`font-display text-xl font-semibold tracking-tight ${compact ? 'hidden sm:inline' : ''}`}
      >
        StudAura
      </span>
    </span>
  )
}
