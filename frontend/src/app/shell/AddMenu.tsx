import { ChevronDown, FolderPlus, ListPlus, Plus, Video } from 'lucide-react'
import { useCallback, useRef, useState } from 'react'
import { useDismiss } from '@/hooks/useDismiss'
import { useShell } from './shellContext'

export function AddMenu() {
  const { openAddVideo, openCreatePath, openImportPlaylist } = useShell()
  const [open, setOpen] = useState(false)
  const root = useRef<HTMLDivElement>(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(root, open, close)

  const itemClass =
    'flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm text-text-primary hover:bg-surface-2'

  return (
    <div ref={root} className="relative">
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center justify-center gap-2 rounded-lg border border-border-strong px-3 py-2 text-sm font-semibold text-text-primary transition-colors hover:bg-surface-2"
      >
        <Plus className="size-4" aria-hidden />
        <span className="hidden sm:inline">Add</span>
        <span className="sr-only sm:hidden">Add</span>
        <ChevronDown className="hidden size-4 sm:block" aria-hidden />
      </button>

      {open && (
        <div
          role="menu"
          aria-label="Add"
          className="absolute right-0 z-40 mt-2 w-64 rounded-xl border border-border bg-surface-3 p-1.5 shadow-xl"
        >
          <button
            role="menuitem"
            type="button"
            className={itemClass}
            onClick={() => {
              close()
              openAddVideo()
            }}
          >
            <Video className="size-4 text-text-secondary" aria-hidden />
            Add YouTube Video
          </button>
          <button
            role="menuitem"
            type="button"
            className={itemClass}
            onClick={() => {
              close()
              openImportPlaylist()
            }}
          >
            <ListPlus className="size-4 text-text-secondary" aria-hidden />
            Import YouTube Playlist
          </button>
          <button
            role="menuitem"
            type="button"
            className={itemClass}
            onClick={() => {
              close()
              openCreatePath()
            }}
          >
            <FolderPlus className="size-4 text-text-secondary" aria-hidden />
            Create Learning Path
          </button>
        </div>
      )}
    </div>
  )
}
