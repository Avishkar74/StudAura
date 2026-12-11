import { useQuery } from '@tanstack/react-query'
import { Check, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { listNotes } from '@/api/library'
import { useShell } from '@/app/shell/shellContext'
import { useAiStatus } from '@/features/ai/queries'
import { useGoal } from '@/features/goals/queries'
import { useLearningPaths } from '@/features/learning-paths/queries'
import { usePersistentState } from '@/hooks/usePersistentState'

interface Step {
  label: string
  done: boolean
  action: { label: string; to?: string; onClick?: () => void }
}

/** First-run checklist: one line per core feature, gone once done or dismissed. */
export function GettingStarted() {
  const [dismissed, setDismissed] = usePersistentState('studaura.getting-started.dismissed', false)
  const { openCreatePath, openAddVideo } = useShell()
  const paths = useLearningPaths()
  const goal = useGoal()
  const ai = useAiStatus()
  const notes = useQuery({
    queryKey: ['notes', 'count'],
    queryFn: () => listNotes({ limit: 1 }),
  })

  if (dismissed || !paths.isSuccess || !goal.isSuccess || !notes.isSuccess) return null
  const items = paths.data.items
  const steps: Step[] = [
    {
      label: 'Create a learning path',
      done: items.length > 0,
      action: { label: 'Create', onClick: openCreatePath },
    },
    {
      label: 'Add a YouTube video or playlist',
      done: items.some((p) => p.total_videos > 0),
      action: { label: 'Add video', onClick: () => openAddVideo() },
    },
    {
      label: 'Write your first note beside a video',
      done: notes.data.total > 0,
      action: { label: 'Open a path', to: '/learning-paths' },
    },
    {
      label: 'Set a daily goal',
      done: goal.data.daily_target_minutes !== null,
      action: { label: 'Set goal', to: '/goals' },
    },
  ]
  if (ai.data?.available) {
    steps.push({
      label: 'Meet your AI Coach',
      done: ai.data.opted_in,
      action: { label: 'Try it', to: '/ask' },
    })
  }
  const done = steps.filter((s) => s.done).length
  if (done === steps.length) return null

  return (
    <section aria-labelledby="getting-started-heading" className="card relative p-5">
      <button
        type="button"
        onClick={() => setDismissed(true)}
        aria-label="Hide getting started"
        className="absolute top-3 right-3 rounded-lg p-1.5 text-text-muted hover:bg-surface-2 hover:text-text-primary"
      >
        <X className="size-4" aria-hidden />
      </button>
      <h2 id="getting-started-heading" className="text-xl font-semibold">
        Getting started
      </h2>
      <p className="mt-1 text-sm text-text-secondary">
        {done} of {steps.length} done. A few minutes and StudAura is set up the way you learn.
      </p>
      <ol className="mt-4 flex flex-col gap-2">
        {steps.map((s) => (
          <li key={s.label} className="flex items-center gap-3">
            <span
              className={`flex size-6 shrink-0 items-center justify-center rounded-full border ${
                s.done ? 'border-success bg-success text-bg' : 'border-border'
              }`}
            >
              {s.done && <Check className="size-4" aria-hidden />}
            </span>
            <span className={`flex-1 ${s.done ? 'text-text-muted line-through' : ''}`}>
              {s.label}
              <span className="sr-only">{s.done ? ' (done)' : ''}</span>
            </span>
            {!s.done &&
              (s.action.to ? (
                <Link to={s.action.to} className="text-sm font-medium underline">
                  {s.action.label}
                </Link>
              ) : (
                <button
                  type="button"
                  onClick={s.action.onClick}
                  className="text-sm font-medium underline"
                >
                  {s.action.label}
                </button>
              ))}
          </li>
        ))}
      </ol>
    </section>
  )
}
