import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import type { QuizQuestion } from '@/api/ai'
import { ApiError } from '@/api/client'
import { Button } from '@/components/Button'
import { Modal } from '@/components/Modal'

/** Multiple-choice questions, loaded by `load` (generated from a note; nothing is stored). */
export function QuizModal({
  queryKey,
  load,
  title,
  onClose,
}: {
  queryKey: readonly unknown[]
  load: () => Promise<QuizQuestion[]>
  title: string
  onClose: () => void
}) {
  const quiz = useQuery({ queryKey, queryFn: load, staleTime: Infinity, retry: false })
  const [picked, setPicked] = useState<Record<number, number>>({})
  const [checked, setChecked] = useState(false)
  const questions = quiz.data ?? []
  const score = questions.filter((q, i) => picked[i] === q.answer_index).length

  return (
    <Modal
      title={`Quiz: ${title}`}
      description="Questions are made from your note."
      onClose={onClose}
    >
      {quiz.isPending && <p role="status">Writing questions…</p>}
      {quiz.isError && (
        <p role="alert">
          {quiz.error instanceof ApiError
            ? quiz.error.message
            : 'Could not make a quiz. Try again.'}
        </p>
      )}
      {questions.length > 0 && (
        <div className="flex max-h-[60vh] flex-col gap-5 overflow-y-auto">
          {questions.map((q, i) => (
            <fieldset key={i} className="flex flex-col gap-2">
              <legend className="font-medium">{q.question}</legend>
              {q.options.map((option, j) => (
                <label key={j} className="flex items-start gap-2 text-sm">
                  <input
                    type="radio"
                    name={`q${i}`}
                    checked={picked[i] === j}
                    disabled={checked}
                    onChange={() => setPicked({ ...picked, [i]: j })}
                  />
                  <span>
                    {option}
                    {checked && j === q.answer_index && (
                      <span className="text-success"> · correct</span>
                    )}
                  </span>
                </label>
              ))}
              {checked && <p className="text-sm text-text-secondary">{q.explanation}</p>}
            </fieldset>
          ))}
          {checked ? (
            <p role="status" className="font-semibold">
              You got {score} of {questions.length}.
            </p>
          ) : (
            <Button className="w-fit" onClick={() => setChecked(true)}>
              Check answers
            </Button>
          )}
        </div>
      )}
    </Modal>
  )
}
