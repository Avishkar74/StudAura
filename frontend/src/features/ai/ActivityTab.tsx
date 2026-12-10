import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { deleteMemory, listMemories, type AiMemory } from '@/api/ai'
import { AgentActivity } from './AgentActivity'
import { errorText } from './errors'

const KIND_LABEL: Record<AiMemory['kind'], string> = {
  goal: 'Goal',
  weak_topic: 'Weak topic',
  session: 'Session',
  pace: 'Pace',
  preference: 'Preference',
}

/** Everything the agent did, and everything it remembers: both visible and removable. */
export function ActivityTab() {
  const qc = useQueryClient()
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
            Nothing yet. Goals, your pace, weak topics from quizzes and past sessions show up here.
          </p>
        )}
        <ul className="mt-2 flex flex-col gap-2">
          {memories.data?.map((m) => (
            <li key={m.id} className="flex items-center justify-between gap-3">
              <span>
                <span className="mr-2 text-xs font-semibold text-text-muted">
                  {KIND_LABEL[m.kind]}
                </span>
                {m.text}
              </span>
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
        <h2 className="mb-3 text-lg font-semibold">Agent activity</h2>
        <AgentActivity empty="No suggestions or changes yet." />
      </section>
    </div>
  )
}
