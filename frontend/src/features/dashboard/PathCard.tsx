import { GraduationCap, Pencil, Trash2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { LearningPath } from '@/api/types'
import { ProgressBar } from '@/components/ProgressBar'
import { formatDate, formatRelative } from '@/lib/time'

interface PathCardProps {
  path: LearningPath
  /** When given, the card shows edit and delete buttons. */
  onEdit?: (path: LearningPath) => void
  onDelete?: (path: LearningPath) => void
}

/** Cover built from the path's own videos, like a board cover: one big, or a 2×2 mosaic. */
function Cover({ thumbnails }: { thumbnails: string[] }) {
  if (thumbnails.length === 0) {
    return (
      <div className="flex aspect-video items-center justify-center bg-surface-2">
        <GraduationCap className="size-10 text-text-muted" aria-hidden />
      </div>
    )
  }
  const tiles = thumbnails.length >= 4 ? thumbnails.slice(0, 4) : thumbnails.slice(0, 1)
  return (
    <div
      className={`grid aspect-video gap-0.5 bg-border ${tiles.length === 4 ? 'grid-cols-2' : ''}`}
    >
      {tiles.map((src, i) => (
        <img key={i} src={src} alt="" loading="lazy" className="size-full object-cover" />
      ))}
    </div>
  )
}

export function PathCard({ path, onEdit, onDelete }: PathCardProps) {
  const started = path.completed_videos > 0 || path.in_progress_videos > 0 || path.last_activity_at

  return (
    <article className="card group relative flex h-full flex-col overflow-hidden transition-shadow focus-within:ring-2 focus-within:ring-focus hover:border-border-strong hover:shadow-lg">
      <div className="relative">
        <Cover thumbnails={path.thumbnails ?? []} />
        <span className="absolute bottom-2 left-2 rounded-md bg-bg/85 px-2 py-0.5 text-xs font-medium">
          {path.total_videos} {path.total_videos === 1 ? 'video' : 'videos'}
        </span>
        {(onEdit || onDelete) && (
          <div className="absolute top-2 right-2 z-10 flex gap-1 opacity-100 transition-opacity sm:opacity-0 sm:group-focus-within:opacity-100 sm:group-hover:opacity-100">
            {onEdit && (
              <button
                type="button"
                onClick={() => onEdit(path)}
                aria-label={`Edit ${path.title}`}
                className="rounded-lg bg-bg/85 p-2 text-text-secondary hover:text-text-primary"
              >
                <Pencil className="size-4" aria-hidden />
              </button>
            )}
            {onDelete && (
              <button
                type="button"
                onClick={() => onDelete(path)}
                aria-label={`Delete ${path.title}`}
                className="rounded-lg bg-bg/85 p-2 text-text-secondary hover:text-text-primary"
              >
                <Trash2 className="size-4" aria-hidden />
              </button>
            )}
          </div>
        )}
      </div>

      <div className="flex flex-1 flex-col gap-2 p-4">
        <h3 className="line-clamp-2 font-semibold">
          {/* The link covers the whole card; the edit/delete buttons sit above it. */}
          <Link
            to={`/learning-paths/${path.id}`}
            aria-label={`${started ? 'Continue' : 'Open path'} ${path.title}`}
            className="outline-none after:absolute after:inset-0"
          >
            {path.title}
          </Link>
        </h3>
        {path.description && (
          <p className="line-clamp-2 text-sm text-text-secondary">{path.description}</p>
        )}
        <div className="mt-auto flex items-center gap-3 pt-1">
          <ProgressBar
            value={path.completion_pct}
            label={`${path.title} progress`}
            className="flex-1"
          />
          <span className="text-sm font-medium">{Math.round(path.completion_pct)}%</span>
        </div>
        <p className="text-xs text-text-muted">
          {path.completed_videos} of {path.total_videos} completed ·{' '}
          {path.last_activity_at
            ? `watched ${formatRelative(path.last_activity_at)}`
            : 'not started'}
          {path.target_date && ` · target ${formatDate(path.target_date)}`}
        </p>
      </div>
    </article>
  )
}
