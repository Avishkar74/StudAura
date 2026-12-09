import { useMutation } from '@tanstack/react-query'
import { Sparkles } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { askNotes } from '@/api/ai'
import { ApiError } from '@/api/client'
import { Button } from '@/components/Button'
import { useAiConsent, useAiStatus } from '@/features/ai/queries'
import { useDocumentTitle } from '@/hooks/useDocumentTitle'

function errorText(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Something went wrong. Try again.'
}

function ConsentCard() {
  const consent = useAiConsent()
  return (
    <section className="card flex flex-col gap-3 p-5">
      <h2 className="text-lg font-semibold">Turn on AI for your notes</h2>
      <p className="text-text-secondary">
        To answer questions, StudAura splits your notes into passages and sends them to the
        configured AI provider to be embedded and read. Nothing is sent until you turn this on, and
        turning it off deletes the stored embeddings.
      </p>
      {consent.isError && (
        <p role="alert" className="text-sm text-warning">
          {errorText(consent.error)}
        </p>
      )}
      <Button className="w-fit" disabled={consent.isPending} onClick={() => consent.mutate(true)}>
        Turn on AI features
      </Button>
    </section>
  )
}

function AskForm() {
  const [question, setQuestion] = useState('')
  const ask = useMutation({ mutationFn: askNotes })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (question.trim().length >= 3) ask.mutate(question.trim())
  }
  return (
    <>
      <form onSubmit={submit} className="flex flex-col gap-3 sm:flex-row">
        <label htmlFor="ask-input" className="sr-only">
          Ask a question about your notes
        </label>
        <input
          id="ask-input"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          maxLength={500}
          placeholder="What did I note about…?"
          className="min-w-0 flex-1 rounded-lg border border-border bg-surface-2 px-3 py-2.5 text-text-primary placeholder:text-text-muted"
        />
        <Button type="submit" disabled={ask.isPending || question.trim().length < 3}>
          {ask.isPending ? 'Thinking…' : 'Ask'}
        </Button>
      </form>

      <div aria-live="polite">
        {ask.isError && (
          <p role="alert" className="text-warning">
            {errorText(ask.error)}
          </p>
        )}
        {ask.data && (
          <section className="card flex flex-col gap-4 p-5">
            <p className="whitespace-pre-wrap">{ask.data.answer}</p>
            {ask.data.sources.length > 0 && (
              <div>
                <h2 className="text-sm font-semibold text-text-secondary">From your notes</h2>
                <ul className="mt-2 flex flex-col gap-2">
                  {ask.data.sources.map((s) => (
                    <li key={s.video_id} className="rounded-lg border border-border p-3">
                      <Link to={`/learn/saved/${s.video_id}`} className="font-medium underline">
                        {s.title}
                      </Link>
                      <p className="mt-1 line-clamp-2 text-sm text-text-secondary">{s.snippet}</p>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>
        )}
      </div>
    </>
  )
}

/** Ask a question and get an answer grounded in, and linked to, the student's own notes. */
export function AiPage() {
  useDocumentTitle('Ask Your Notes')
  const status = useAiStatus()
  const consent = useAiConsent()

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6 p-4 sm:p-6">
      <div>
        <h1 className="page-title">Ask Your Notes</h1>
        <p className="mt-1 text-text-secondary">
          Ask in your own words. Answers come only from what you wrote.
        </p>
      </div>

      {status.isPending && <p role="status">Loading…</p>}
      {status.isError && <p role="alert">We couldn&apos;t load AI settings. Try again later.</p>}
      {status.data && !status.data.available && (
        <section className="card p-5">
          <p>AI features aren&apos;t switched on for this deployment.</p>
        </section>
      )}
      {status.data?.available && !status.data.opted_in && <ConsentCard />}
      {status.data?.available && status.data.opted_in && (
        <>
          <AskForm />
          <p className="flex flex-wrap items-center gap-x-3 text-xs text-text-muted">
            <Sparkles className="size-3.5" aria-hidden />
            {status.data.indexed_notes} indexed · {status.data.pending_notes} waiting · model{' '}
            {status.data.chat_model}
            <button
              type="button"
              className="underline"
              disabled={consent.isPending}
              onClick={() => consent.mutate(false)}
            >
              Turn off AI and delete embeddings
            </button>
          </p>
        </>
      )}
    </div>
  )
}
