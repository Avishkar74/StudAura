import { useMutation, useQueryClient } from '@tanstack/react-query'
import { confirmAction, rejectAction, undoAction, type AiAction } from '@/api/ai'
import { Button } from '@/components/Button'
import { errorText } from './errors'

export const STATUS_LABEL: Record<AiAction['status'], string> = {
  pending: 'Waiting for you',
  confirmed: 'Done',
  rejected: 'Dismissed',
  failed: 'Could not be done',
  applied: 'Done by the agent',
  undone: 'Undone',
}

/** One change the agent suggested (Confirm / Dismiss) or made (Undo), with its reason. */
export function ActionCard({
  action,
  onChange,
}: {
  action: AiAction
  onChange?: (a: AiAction) => void
}) {
  const qc = useQueryClient()
  // Whatever the action touched (paths, goal, queue, memories, the feed) must refresh everywhere.
  const settle = (a: AiAction) => {
    onChange?.(a)
    void qc.invalidateQueries()
  }
  const confirm = useMutation({ mutationFn: () => confirmAction(action.id), onSuccess: settle })
  const reject = useMutation({ mutationFn: () => rejectAction(action.id), onSuccess: settle })
  const undo = useMutation({ mutationFn: () => undoAction(action.id), onSuccess: settle })
  const busy = confirm.isPending || reject.isPending || undo.isPending
  const error = confirm.error ?? reject.error ?? undo.error
  return (
    <div className="rounded-lg border border-border bg-surface-2 p-3">
      <p className="text-sm font-medium">{action.summary}</p>
      {action.reason && <p className="mt-1 text-xs text-text-muted">Why: {action.reason}</p>}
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
        <div className="mt-1 flex flex-wrap items-center gap-3">
          <p className="text-sm text-text-secondary">
            {STATUS_LABEL[action.status]}
            {action.result ? ` · ${action.result}` : ''}
          </p>
          {action.undoable && (
            <button
              type="button"
              className="text-sm underline"
              disabled={busy}
              onClick={() => undo.mutate()}
            >
              Undo
            </button>
          )}
        </div>
      )}
      {error && (
        <p role="alert" className="mt-1 text-sm text-warning">
          {errorText(error)}
        </p>
      )}
    </div>
  )
}
