import { useQuery } from '@tanstack/react-query'
import { Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { listActions } from '@/api/ai'
import { formatRelative } from '@/lib/time'
import { ActionCard } from './ActionCard'
import { useAiStatus } from './queries'

/** The agent activity feed: what it suggested or changed, why, and what happened. */
export function AgentActivity({ limit = 50, empty }: { limit?: number; empty?: string }) {
  const actions = useQuery({
    queryKey: ['ai', 'actions', limit],
    queryFn: () => listActions(limit),
  })
  if (actions.data?.length === 0) {
    return <p className="text-sm text-text-secondary">{empty ?? 'Nothing yet.'}</p>
  }
  return (
    <ul className="flex flex-col gap-2">
      {actions.data?.map((a) => (
        <li key={a.id}>
          <ActionCard action={a} />
          <p className="mt-1 text-xs text-text-muted">{formatRelative(a.created_at)}</p>
        </li>
      ))}
    </ul>
  )
}

/** Dashboard panel: the agent's latest changes, for students who switched AI on. */
export function DashboardAgentActivity() {
  const status = useAiStatus()
  if (!status.data?.available || !status.data.opted_in) return null
  return (
    <section aria-labelledby="agent-activity-heading" className="card p-4">
      <div className="mb-3 flex items-center justify-between">
        <h2 id="agent-activity-heading" className="flex items-center gap-2 text-xl font-semibold">
          <Sparkles className="size-5 text-text-muted" aria-hidden />
          Agent activity
        </h2>
        <Link to="/ask" className="text-sm text-text-secondary hover:text-text-primary">
          Open agent
        </Link>
      </div>
      <AgentActivity
        limit={5}
        empty="The agent hasn't changed anything yet. Ask it to plan your revision or design a path."
      />
    </section>
  )
}
