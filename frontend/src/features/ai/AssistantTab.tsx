import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import {
  deleteConversation,
  getConversation,
  listConversations,
  streamAgent,
  type AgentReply,
  type AiAction,
  type RevisionQuiz,
} from '@/api/ai'
import { Button } from '@/components/Button'
import { browserTimezone } from '@/features/goals/queries'
import { ActionCard } from './ActionCard'
import { errorText } from './errors'
import { RevisionQuizModal } from './RevisionQuizModal'

interface Entry {
  role: 'user' | 'assistant'
  content: string
  extra?: Pick<AgentReply, 'proposals' | 'sources' | 'quiz'> | null
}

const TOOL_LABEL: Record<string, string> = {
  search_notes: 'Searching your notes',
  get_dashboard: 'Reading your dashboard',
  get_revision_queue: 'Checking your revision queue',
  find_videos: 'Finding videos',
  create_learning_path: 'Designing a learning path',
  add_videos_to_path: 'Preparing videos for your path',
  propose_daily_goal: 'Preparing a goal',
  plan_revision: 'Planning your revision',
  remember: 'Remembering',
  take_revision: 'Writing a quiz from your notes',
}

function Reply({ entry, onAction }: { entry: Entry; onAction: (a: AiAction) => void }) {
  const [quiz, setQuiz] = useState<RevisionQuiz | null>(null)
  const extra = entry.extra
  return (
    <>
      <p className="mt-1 whitespace-pre-wrap">{entry.content}</p>
      {extra && extra.sources.length > 0 && (
        <div className="mt-2 text-sm text-text-secondary">
          <p className="text-xs font-semibold text-text-muted">From your notes</p>
          <ul className="mt-1 flex flex-wrap gap-2">
            {extra.sources.map((s) => (
              <li key={s.video_id}>
                <Link
                  to={`/learn/saved/${s.video_id}`}
                  title={s.snippet}
                  className="rounded-md border border-border px-2 py-0.5 underline-offset-2 hover:underline"
                >
                  {s.title}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
      {extra?.quiz && (
        <Button className="mt-3" onClick={() => setQuiz(extra.quiz)}>
          Take the quiz: {extra.quiz.topic}
        </Button>
      )}
      {extra && extra.proposals.length > 0 && (
        <div className="mt-3 flex flex-col gap-2">
          {extra.proposals.map((p) => (
            <ActionCard key={p.id} action={p} onChange={onAction} />
          ))}
        </div>
      )}
      {quiz && <RevisionQuizModal quiz={quiz} onClose={() => setQuiz(null)} />}
    </>
  )
}

/** Chat with the learning agent: it reads your learning, plans, quizzes and proposes changes. */
export function AssistantTab() {
  const qc = useQueryClient()
  const [conversationId, setConversationId] = useState<string | null>(null)
  const [entries, setEntries] = useState<Entry[]>([])
  const [streaming, setStreaming] = useState('')
  const [activity, setActivity] = useState<string | null>(null)
  const [text, setText] = useState('')
  const conversations = useQuery({ queryKey: ['ai', 'conversations'], queryFn: listConversations })

  const send = useMutation({
    mutationFn: (message: string) =>
      streamAgent(
        { message, timezone: browserTimezone(), conversation_id: conversationId },
        (event) => {
          if (event.type === 'conversation') setConversationId(event.id)
          if (event.type === 'tool') {
            setActivity(TOOL_LABEL[event.name] ?? 'Working')
            setStreaming('') // text before a tool call is only a preamble
          }
          if (event.type === 'delta') setStreaming((s) => s + event.text)
        },
      ),
    onSuccess: (r) => {
      setEntries((e) => [...e, { role: 'assistant', content: r.reply, extra: r }])
      void qc.invalidateQueries({ queryKey: ['ai'] })
    },
    onSettled: () => {
      setStreaming('')
      setActivity(null)
    },
  })

  const open = useMutation({
    mutationFn: getConversation,
    onSuccess: (messages, id) => {
      setConversationId(id)
      setEntries(messages.map((m) => ({ role: m.role, content: m.content, extra: m.extra })))
    },
  })

  const remove = useMutation({
    mutationFn: deleteConversation,
    onSuccess: (_, id) => {
      if (id === conversationId) startNew()
      void qc.invalidateQueries({ queryKey: ['ai', 'conversations'] })
    },
  })

  function startNew() {
    setConversationId(null)
    setEntries([])
  }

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
        i === entryIndex && entry.extra
          ? {
              ...entry,
              extra: {
                ...entry.extra,
                proposals: entry.extra.proposals.map((p) => (p.id === updated.id ? updated : p)),
              },
            }
          : entry,
      ),
    )

  return (
    <div className="flex flex-col gap-4 lg:flex-row">
      <aside className="flex flex-col gap-2 lg:w-56 lg:shrink-0" aria-label="Your chats">
        <Button variant="secondary" onClick={startNew} disabled={send.isPending}>
          New chat
        </Button>
        <ul className="flex flex-col gap-1">
          {conversations.data?.map((c) => (
            <li key={c.id} className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => open.mutate(c.id)}
                disabled={send.isPending}
                aria-current={c.id === conversationId ? 'true' : undefined}
                className={`min-w-0 flex-1 truncate rounded-md px-2 py-1 text-left text-sm hover:bg-surface-2 ${
                  c.id === conversationId ? 'bg-surface-2 font-medium' : 'text-text-secondary'
                }`}
              >
                {c.title}
              </button>
              <button
                type="button"
                aria-label={`Delete chat: ${c.title}`}
                className="px-1 text-sm text-text-muted hover:text-text-primary"
                onClick={() => remove.mutate(c.id)}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col gap-4">
        <p className="text-sm text-text-secondary">
          Tell me a goal and I'll design a path, find videos (your library first), plan today's
          revision, or quiz you from your notes. Big changes wait for your Confirm; small ones you
          can undo.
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
                {entry.role === 'user' ? 'You' : 'Agent'}
              </p>
              {entry.role === 'user' ? (
                <p className="mt-1 whitespace-pre-wrap">{entry.content}</p>
              ) : (
                <Reply entry={entry} onAction={(a) => update(i, a)} />
              )}
            </li>
          ))}
          {send.isPending && (
            <li className="rounded-xl border border-border bg-surface-1 p-3">
              <p className="text-xs font-semibold text-text-muted">Agent</p>
              {streaming ? (
                <p className="mt-1 whitespace-pre-wrap">{streaming}</p>
              ) : (
                <p role="status" className="mt-1 text-text-secondary">
                  {activity ?? 'Thinking'}…
                </p>
              )}
            </li>
          )}
        </ul>
        {(send.isError || open.isError) && (
          <p role="alert" className="text-warning">
            {errorText(send.error ?? open.error)}
          </p>
        )}
        <form onSubmit={submit} className="flex flex-col gap-3 sm:flex-row">
          <label htmlFor="assistant-input" className="sr-only">
            Message the agent
          </label>
          <input
            id="assistant-input"
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={1000}
            placeholder="I want to learn system design for interviews"
            className="min-w-0 flex-1 rounded-lg border border-border bg-surface-2 px-3 py-2.5 text-text-primary placeholder:text-text-muted"
          />
          <Button type="submit" disabled={send.isPending || !text.trim()}>
            Send
          </Button>
        </form>
      </div>
    </div>
  )
}
