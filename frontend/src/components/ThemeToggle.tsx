import { Moon, Sun } from 'lucide-react'
import { useEffect, useState } from 'react'

/** Also read by the inline script in index.html, which applies the theme before first paint. */
const STORAGE_KEY = 'studaura.theme'

export function ThemeToggle({ className = '' }: { className?: string }) {
  const [theme, setTheme] = useState(() =>
    document.documentElement.dataset.theme === 'light' ? 'light' : 'dark',
  )

  useEffect(() => {
    const root = document.documentElement
    root.dataset.theme = theme
    // Browser chrome (mobile address bar) follows the page background.
    document
      .querySelector('meta[name="theme-color"]')
      ?.setAttribute('content', getComputedStyle(root).getPropertyValue('--bg').trim())
  }, [theme])

  function toggle() {
    const next = theme === 'light' ? 'dark' : 'light'
    try {
      localStorage.setItem(STORAGE_KEY, next)
    } catch {
      /* storage blocked: the choice lasts until reload */
    }
    setTheme(next)
  }

  const label = theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'
  const Icon = theme === 'light' ? Moon : Sun

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={label}
      title={label}
      className={`shrink-0 rounded-lg p-2 text-text-secondary hover:bg-surface-2 hover:text-text-primary ${className}`}
    >
      <Icon className="size-5" aria-hidden />
    </button>
  )
}
