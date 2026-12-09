import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { revisionCoach, weeklyReview } from '@/api/ai'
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

/** The weekly review and a quiz on the most urgent revision with a note. */
export function ReviewTab() {
  const review = useMutation({ mutationFn: () => weeklyReview(browserTimezone()) })
  const coach = useMutation({ mutationFn: revisionCoach })
  const [quiz, setQuiz] = useState(false)

  return (
    <div className="flex flex-col gap-6">
      <section className="card flex flex-col gap-3 p-5">
        <h2 className="text-lg font-semibold">Weekly review</h2>
        <p className="text-sm text-text-secondary">
          A short look back at your last seven days, from your own stats and notes.
        </p>
        <Button className="w-fit" disabled={review.isPending} onClick={() => review.mutate()}>
          {review.isPending ? 'Writing…' : 'Review my week'}
        </Button>
        {review.isError && (
          <p role="alert" className="text-warning">
            {errorText(review.error)}
          </p>
        )}
        {review.data && (
          <div aria-live="polite" className="flex flex-col gap-3">
            <p>{review.data.summary}</p>
            <List title="Wins" items={review.data.wins} />
            <List title="Gaps" items={review.data.gaps} />
            <List title="Next steps" items={review.data.next_steps} />
          </div>
        )}
      </section>

      <section className="card flex flex-col gap-3 p-5">
        <h2 className="text-lg font-semibold">Revision coach</h2>
        <p className="text-sm text-text-secondary">
          A short quiz on the most urgent video in your revision queue that has a note.
        </p>
        <Button
          className="w-fit"
          disabled={coach.isPending}
          onClick={() =>
            coach.mutate(undefined, {
              onSuccess: () => setQuiz(true),
            })
          }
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
