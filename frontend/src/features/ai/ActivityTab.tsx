import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { deleteMemory, listActions, listMemories } from '@/api/ai'
import { formatRelative } from '@/lib/time'
import { errorText } from './errors'

const STATUS: Record<string, string> = {
  pending: 'Waiting for you',
  confirmed: 'Done',
  rejected: 'Dismissed',
  failed: 'Could not be done',
}

/** Everything the assistant suggested, and everything it remembers: both visible and removable. */
export function ActivityTab() {
  const qc = useQueryClient()
  const actions = useQuery({ queryKey: ['ai', 'actions'], queryFn: listActions })
  const memories = useQuery({ queryKey: ['ai', 'memories'], queryFn: listMemories })
  const forget = useMutation({
    mutationFn: deleteMemory,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['ai', 'memories'] }),
  })

  return (
    <div className="flex flex-col gap-6">
      <section className="card p-5">
        <h2 className="text-lg font-semibold">What I remember about you</h2>
        {memories.data?.length === 0 && (
          <p className="mt-2 text-sm text-text-secondary">
            Nothing yet. Ask the assistant to remember something, and you confirm it first.
          </p>
        )}
        <ul className="mt-2 flex flex-col gap-2">
          {memories.data?.map((m) => (
            <li key={m.id} className="flex items-center justify-between gap-3">
              <span>{m.text}</span>
              <button
                type="button"
                className="shrink-0 text-sm underline"
                aria-label={`Forget: ${m.text}`}
                disabled={forget.isPending}
                onClick={() => forget.mutate(m.id)}
              >
                Forget
              </button>
            </li>
          ))}
        </ul>
        {forget.isError && (
          <p role="alert" className="mt-2 text-warning">
            {errorText(forget.error)}
          </p>
        )}
      </section>

      <section className="card p-5">
        <h2 className="text-lg font-semibold">Suggestions and what happened</h2>
        {actions.data?.length === 0 && (
          <p className="mt-2 text-sm text-text-secondary">No suggestions yet.</p>
        )}
        <ul className="list-divided mt-2">
          {actions.data?.map((a) => (
            <li key={a.id} className="py-3">
              <p>{a.summary}</p>
              <p className="text-sm text-text-secondary">
                {STATUS[a.status] ?? a.status}
                {a.result ? ` · ${a.result}` : ''} · {formatRelative(a.created_at)}
              </p>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
