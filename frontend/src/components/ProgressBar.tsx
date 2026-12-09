import { Check } from 'lucide-react'
import type { ReactNode } from 'react'

interface ProgressBarProps {
  value: number
  label: string
  className?: string
  /** `ring` is the StudAura signature, kept for daily goals and path completion. */
  variant?: 'bar' | 'ring'
  /** Ring diameter in pixels. */
  size?: number
  /** Shown inside the ring until it is complete, when a check replaces it. */
  children?: ReactNode
}

const RING_RADIUS = 20
const RING_LENGTH = 2 * Math.PI * RING_RADIUS

/** Percentage bar or ring. The label keeps it meaningful to screen readers. */
export function ProgressBar({
  value,
  label,
  className = '',
  variant = 'bar',
  size = 56,
  children,
}: ProgressBarProps) {
  const pct = Math.max(0, Math.min(100, value))
  const aria = {
    role: 'progressbar',
    'aria-label': label,
    'aria-valuemin': 0,
    'aria-valuemax': 100,
    'aria-valuenow': Math.round(pct),
  } as const

  if (variant === 'ring') {
    const complete = pct >= 100
    return (
      <div
        {...aria}
        className={`relative inline-flex shrink-0 items-center justify-center ${className}`}
        style={{ width: size, height: size }}
      >
        <svg viewBox="0 0 48 48" aria-hidden className="absolute inset-0 -rotate-90">
          <circle
            cx="24"
            cy="24"
            r={RING_RADIUS}
            fill="none"
            strokeWidth="5"
            className="stroke-surface-3"
          />
          {pct > 0 && (
            <circle
              cx="24"
              cy="24"
              r={RING_RADIUS}
              fill="none"
              strokeWidth="5"
              strokeLinecap="round"
              strokeDasharray={RING_LENGTH}
              strokeDashoffset={RING_LENGTH * (1 - pct / 100)}
              className={`transition-[stroke-dashoffset,stroke] duration-500 ${complete ? 'stroke-success' : 'stroke-accent'}`}
            />
          )}
        </svg>
        {complete ? <Check aria-hidden className="size-2/5 text-success" /> : children}
      </div>
    )
  }

  return (
    <div
      {...aria}
      className={`h-1.5 w-full overflow-hidden rounded-full bg-surface-3 ${className}`}
    >
      <div className="h-full rounded-full bg-accent" style={{ width: `${pct}%` }} />
    </div>
  )
}
