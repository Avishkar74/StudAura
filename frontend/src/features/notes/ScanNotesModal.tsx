import { useMutation } from '@tanstack/react-query'
import { Camera } from 'lucide-react'
import { useState, type ChangeEvent } from 'react'
import { Link } from 'react-router-dom'
import { scanNotes } from '@/api/ai'
import { Button } from '@/components/Button'
import { Modal } from '@/components/Modal'
import { errorText } from '@/features/ai/errors'
import { useAiStatus } from '@/features/ai/queries'

const MAX_SIDE = 1600

/** Shrink a phone photo before upload: faster, and plenty for reading text. */
async function shrink(file: File): Promise<Blob> {
  try {
    const bitmap = await createImageBitmap(file)
    const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height))
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(bitmap.width * scale)
    canvas.height = Math.round(bitmap.height * scale)
    canvas.getContext('2d')?.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
    const blob = await new Promise<Blob | null>((r) => canvas.toBlob(r, 'image/jpeg', 0.85))
    return blob ?? file
  } catch {
    return file // the browser can't decode it here; let the server decide
  }
}

const escape = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

/** Turn the scanned plain text into note HTML: "- " lines become a list, others paragraphs. */
export function textToHtml(text: string): string {
  const out: string[] = []
  let list: string[] = []
  const flush = () => {
    if (list.length) out.push(`<ul>${list.map((i) => `<li><p>${i}</p></li>`).join('')}</ul>`)
    list = []
  }
  for (const raw of text.split('\n')) {
    const line = raw.trim()
    const bullet = /^[-*•]\s+(.*)$/.exec(line)
    if (bullet) list.push(escape(bullet[1]))
    else {
      flush()
      if (line) out.push(`<p>${escape(line)}</p>`)
    }
  }
  flush()
  return out.join('')
}

/** Photo of handwritten or printed notes → text the student checks, then adds to the note. */
export function ScanNotesModal({
  onClose,
  onInsert,
}: {
  onClose: () => void
  onInsert: (html: string) => void
}) {
  const ai = useAiStatus()
  const [preview, setPreview] = useState<string | null>(null)
  const [text, setText] = useState('')
  const scan = useMutation({
    mutationFn: async (file: File) => scanNotes(await shrink(file)),
    onSuccess: (r) => setText(r.text),
  })

  function pick(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    e.target.value = '' // picking the same photo again should work
    if (!file) return
    if (preview) URL.revokeObjectURL(preview)
    setPreview(URL.createObjectURL(file))
    setText('')
    scan.mutate(file)
  }

  const ready = ai.data?.available && ai.data.opted_in

  return (
    <Modal
      title="Scan notes"
      description="Take a photo of handwritten or printed notes. You check the text before it's added."
      onClose={onClose}
    >
      {ai.isPending ? (
        <p role="status">Loading…</p>
      ) : !ai.data?.available ? (
        <p className="text-sm text-text-secondary">
          Scanning uses AI, which isn&apos;t switched on for this site.
        </p>
      ) : !ready ? (
        <div className="flex flex-col gap-3 text-sm text-text-secondary">
          <p>
            Scanning sends the photo to the AI service to read it. The photo isn&apos;t stored. Turn
            on AI features first.
          </p>
          <Link to="/ask" className="font-medium text-text-primary underline" onClick={onClose}>
            Turn on AI in AI Coach
          </Link>
        </div>
      ) : (
        <div className="flex max-h-[70vh] flex-col gap-4 overflow-y-auto">
          <label className="flex cursor-pointer flex-col items-center gap-2 rounded-xl border border-dashed border-border-strong p-5 text-center hover:bg-surface-2 focus-within:ring-2 focus-within:ring-focus">
            <Camera className="size-7 text-text-muted" aria-hidden />
            <span className="font-medium">
              {preview ? 'Use another photo' : 'Take or choose a photo'}
            </span>
            <span className="text-xs text-text-muted">JPEG, PNG or WebP</span>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              capture="environment"
              onChange={pick}
              className="sr-only"
            />
          </label>
          {preview && (
            <img
              src={preview}
              alt="Your photo"
              className="max-h-48 w-full rounded-lg object-contain"
            />
          )}
          {scan.isPending && (
            <p role="status" className="text-sm text-text-secondary">
              Reading your notes… this can take up to a minute.
            </p>
          )}
          {scan.isError && (
            <p role="alert" className="text-sm text-warning">
              {errorText(scan.error)}
            </p>
          )}
          {text && (
            <>
              <label className="flex flex-col gap-1 text-sm">
                <span className="font-medium">Check the text</span>
                <textarea
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  rows={8}
                  className="rounded-lg border border-border bg-surface-2 p-3 text-text-primary"
                />
              </label>
              <div className="flex gap-2">
                <Button
                  disabled={!text.trim()}
                  onClick={() => {
                    onInsert(textToHtml(text))
                    onClose()
                  }}
                >
                  Add to note
                </Button>
                <Button variant="secondary" onClick={onClose}>
                  Cancel
                </Button>
              </div>
            </>
          )}
        </div>
      )}
    </Modal>
  )
}
