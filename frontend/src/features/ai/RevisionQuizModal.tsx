import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { answerQuiz, type RevisionQuiz } from '@/api/ai'
import { Button } from '@/components/Button'
import { Modal } from '@/components/Modal'
import { errorText } from './errors'

/** A revision quiz from the student's notes. Answers are scored on the server, with citations. */
export function RevisionQuizModal({ quiz, onClose }: { quiz: RevisionQuiz; onClose: () => void }) {
  const [picked, setPicked] = useState<Record<number, number>>({})
  const submit = useMutation({
    mutationFn: () =>
      answerQuiz(
        quiz.id,
        quiz.questions.map((_, i) => picked[i]),
      ),
  })
  const result = submit.data
  const allAnswered = quiz.questions.every((_, i) => picked[i] !== undefined)
  const source = (n: number) => quiz.sources.find((s) => s.n === n)

  return (
    <Modal
      title={`Revision quiz: ${quiz.topic}`}
      description="Questions come from your notes. Your score shapes your revision plan."
      onClose={onClose}
    >
      <div className="flex max-h-[60vh] flex-col gap-5 overflow-y-auto">
        {quiz.questions.map((q, i) => {
          const outcome = result?.results[i]
          return (
            <fieldset key={i} className="flex flex-col gap-2">
              <legend className="font-medium">{q.question}</legend>
              {q.options.map((option, j) => (
                <label key={j} className="flex items-start gap-2 text-sm">
                  <input
                    type="radio"
                    name={`rq${i}`}
                    checked={picked[i] === j}
                    disabled={Boolean(result) || submit.isPending}
                    onChange={() => setPicked({ ...picked, [i]: j })}
                  />
                  <span>
                    {option}
                    {outcome && j === outcome.answer_index && (
                      <span className="text-success"> · correct</span>
                    )}
                  </span>
                </label>
              ))}
              {outcome && (
                <p className="text-sm text-text-secondary">
                  {outcome.explanation}{' '}
                  <span className="text-text-muted">
                    (from your note on “{source(outcome.source)?.title ?? 'a video'}”)
                  </span>
                </p>
              )}
            </fieldset>
          )
        })}
        {submit.isError && (
          <p role="alert" className="text-warning">
            {errorText(submit.error)}
          </p>
        )}
        {result ? (
          <div role="status" className="flex flex-col gap-1">
            <p className="font-semibold">
              You got {result.score} of {result.total}.
            </p>
            {result.weak_points.length > 0 && (
              <p className="text-sm text-text-secondary">
                Saved as weak spots to revise: {result.weak_points.join('; ')}
              </p>
            )}
          </div>
        ) : quiz.answered ? (
          <p className="text-sm text-text-secondary">You've already answered this quiz.</p>
        ) : (
          <Button
            className="w-fit"
            disabled={!allAnswered || submit.isPending}
            onClick={() => submit.mutate()}
          >
            {submit.isPending ? 'Scoring…' : 'Submit answers'}
          </Button>
        )}
      </div>
    </Modal>
  )
}
