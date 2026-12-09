import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { chatAgent, confirmAction, rejectAction, type AiAction, type ChatTurn } from '@/api/ai'
import { Button } from '@/components/Button'
import { browserTimezone } from '@/features/goals/queries'
import { errorText } from './errors'

interface Entry extends ChatTurn {
  proposals?: AiAction[]
}

const STATUS_LABEL: Record<AiAction['status'], string> = {
  pending: 'Waiting for you',
  confirmed: 'Done',
  rejected: 'Dismissed',
  failed: 'Could not be done',
}

/** One suggestion the assistant made. Nothing happens until the student presses Confirm. */
export function ProposalCard({
  action,
  onChange,
}: {
  action: AiAction
  onChange: (a: AiAction) => void
}) {
  const qc = useQueryClient()
  const confirm = useMutation({
    mutationFn: () => confirmAction(action.id),
    onSuccess: (a) => {
      onChange(a)
      // What the action changed (paths, goal, revision queue, memories) must show up everywhere.
      void qc.invalidateQueries()
    },
  })
  const reject = useMutation({ mutationFn: () => rejectAction(action.id), onSuccess: onChange })
  const busy = confirm.isPending || reject.isPending
  return (
    <div className="rounded-lg border border-border bg-surface-2 p-3">
      <p className="text-sm font-medium">{action.summary}</p>
      {action.status === 'pending' ? (
        <div className="mt-2 flex gap-2">
          <Button disabled={busy} onClick={() => confirm.mutate()}>
            Confirm
          </Button>
          <Button variant="secondary" disabled={busy} onClick={() => reject.mutate()}>
            Dismiss
          </Button>
        </div>
      ) : (
        <p className="mt-1 text-sm text-text-secondary">
          {STATUS_LABEL[action.status]}
          {action.result ? ` · ${action.result}` : ''}
        </p>
      )}
      {(confirm.isError || reject.isError) && (
        <p role="alert" className="mt-1 text-sm text-warning">
          {errorText(confirm.error ?? reject.error)}
        </p>
      )}
    </div>
  )
}

/** Chat with a study assistant that can look things up and propose changes. */
export function AssistantTab() {
  const [entries, setEntries] = useState<Entry[]>([])
  const [text, setText] = useState('')
  const send = useMutation({
    mutationFn: (message: string) =>
      chatAgent(
        message,
        entries.map(({ role, content }) => ({ role, content })).slice(-10),
        browserTimezone(),
      ),
    onSuccess: (r) =>
      setEntries((e) => [...e, { role: 'assistant', content: r.reply, proposals: r.proposals }]),
  })

  function submit(e: FormEvent) {
    e.preventDefault()
    const message = text.trim()
    if (!message || send.isPending) return
    setEntries((list) => [...list, { role: 'user', content: message }])
    setText('')
    send.mutate(message)
  }

  const update = (entryIndex: number, updated: AiAction) =>
    setEntries((list) =>
      list.map((entry, i) =>
        i === entryIndex
          ? {
              ...entry,
              proposals: entry.proposals?.map((p) => (p.id === updated.id ? updated : p)),
            }
          : entry,
      ),
    )

  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-text-secondary">
        Ask me to look up your notes, check your revision queue or goal, find videos, or plan. I
        only suggest changes. You decide what happens.
      </p>
      <ul aria-live="polite" className="flex flex-col gap-3">
        {entries.map((entry, i) => (
          <li
            key={i}
            className={`rounded-xl border border-border p-3 ${
              entry.role === 'user' ? 'bg-surface-2' : 'bg-surface-1'
            }`}
          >
            <p className="text-xs font-semibold text-text-muted">
              {entry.role === 'user' ? 'You' : 'Assistant'}
            </p>
            <p className="mt-1 whitespace-pre-wrap">{entry.content}</p>
            {entry.proposals && entry.proposals.length > 0 && (
              <div className="mt-3 flex flex-col gap-2">
                {entry.proposals.map((p) => (
                  <ProposalCard key={p.id} action={p} onChange={(a) => update(i, a)} />
                ))}
              </div>
            )}
          </li>
        ))}
      </ul>
      {send.isPending && <p role="status">Thinking…</p>}
      {send.isError && (
        <p role="alert" className="text-warning">
          {errorText(send.error)}
        </p>
      )}
      <form onSubmit={submit} className="flex flex-col gap-3 sm:flex-row">
        <label htmlFor="assistant-input" className="sr-only">
          Message the assistant
        </label>
        <input
          id="assistant-input"
          value={text}
          onChange={(e) => setText(e.target.value)}
          maxLength={1000}
          placeholder="Make me a path for sorting algorithms"
          className="min-w-0 flex-1 rounded-lg border border-border bg-surface-2 px-3 py-2.5 text-text-primary placeholder:text-text-muted"
        />
        <Button type="submit" disabled={send.isPending || !text.trim()}>
          Send
        </Button>
      </form>
    </div>
  )
}
