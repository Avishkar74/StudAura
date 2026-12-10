import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { getWeeklyReview, revisionCoach, weeklyReview } from '@/api/ai'
import { Button } from '@/components/Button'
import { browserTimezone } from '@/features/goals/queries'
import { errorText } from './errors'
import { QuizModal } from './QuizModal'

function List({ title, items }: { title: string; items: string[] }) {
  if (items.length === 0) return null
  return (
    <div>
      <h3 className="text-sm font-semibold text-text-secondary">{title}</h3>
      <ul className="mt-1 list-disc pl-5">
        {items.map((item, i) => (
          <li key={i}>{item}</li>
        ))}
      </ul>
    </div>
  )
}

/** This week's review (made once a week, then reused) and a quiz on the most urgent revision. */
export function ReviewTab() {
  const qc = useQueryClient()
  const key = ['ai', 'weekly-review']
  const review = useQuery({
    queryKey: key,
    queryFn: () => getWeeklyReview(browserTimezone()),
    staleTime: 10 * 60_000,
    retry: false,
  })
  const rewrite = useMutation({
    mutationFn: () => weeklyReview(browserTimezone()),
    onSuccess: (data) => qc.setQueryData(key, data),
  })
  const coach = useMutation({ mutationFn: revisionCoach })
  const [quiz, setQuiz] = useState(false)
  const data = rewrite.data ?? review.data
  const error = rewrite.error ?? review.error

  return (
    <div className="flex flex-col gap-6">
      <section className="card flex flex-col gap-3 p-5">
        <h2 className="text-lg font-semibold">This week</h2>
        <p className="text-sm text-text-secondary">
          A short look back at your last seven days, from your own stats and notes. It's written
          once a week.
        </p>
        {(review.isPending || rewrite.isPending) && <p role="status">Writing your review…</p>}
        {error && (
          <p role="alert" className="text-warning">
            {errorText(error)}
          </p>
        )}
        {data && !rewrite.isPending && (
          <div aria-live="polite" className="flex flex-col gap-3">
            <p>{data.summary}</p>
            <List title="Wins" items={data.wins} />
            <List title="Gaps" items={data.gaps} />
            <List title="Next steps" items={data.next_steps} />
          </div>
        )}
        <Button
          variant="secondary"
          className="w-fit"
          disabled={review.isPending || rewrite.isPending}
          onClick={() => rewrite.mutate()}
        >
          Write it again
        </Button>
      </section>

      <section className="card flex flex-col gap-3 p-5">
        <h2 className="text-lg font-semibold">Revision coach</h2>
        <p className="text-sm text-text-secondary">
          A short quiz on the most urgent video in your revision queue that has a note. For a quiz
          on any topic, ask the agent: “Quiz me on …”.
        </p>
        <Button
          className="w-fit"
          disabled={coach.isPending}
          onClick={() => coach.mutate(undefined, { onSuccess: () => setQuiz(true) })}
        >
          {coach.isPending ? 'Preparing…' : 'Quiz me on a revision'}
        </Button>
        {coach.isError && (
          <p role="alert" className="text-warning">
            {errorText(coach.error)}
          </p>
        )}
      </section>
      {quiz && coach.data && (
        <QuizModal
          queryKey={['ai', 'coach', coach.data.video_id, coach.submittedAt]}
          load={() => Promise.resolve(coach.data?.questions ?? [])}
          title={coach.data.title}
          onClose={() => setQuiz(false)}
        />
      )}
    </div>
  )
}
