import { useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/Button'
import { Logo } from '@/components/Logo'
import { ThemeToggle } from '@/components/ThemeToggle'
import { useAuth } from './useAuth'

export function AuthCard({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string
  subtitle: string
  children: ReactNode
  footer: ReactNode
}) {
  return (
    <main className="flex min-h-full flex-col items-center justify-center gap-6 px-4 py-10">
      <ThemeToggle className="absolute top-3 right-3" />
      <Logo />
      <div className="w-full max-w-sm rounded-2xl border border-border bg-surface-1 p-6">
        <h1 className="text-2xl font-semibold">{title}</h1>
        <p className="mt-1 text-sm text-text-secondary">{subtitle}</p>
        <div className="mt-6">{children}</div>
      </div>
      <p className="text-sm text-text-secondary">{footer}</p>
      <p className="max-w-sm text-center text-xs text-text-muted">
        By continuing you agree to the{' '}
        <Link to="/terms" className="underline hover:text-text-primary">
          Terms of Service
        </Link>{' '}
        and{' '}
        <Link to="/privacy" className="underline hover:text-text-primary">
          Privacy Policy
        </Link>
        .
      </p>
    </main>
  )
}

export function FormError({ message }: { message: string | null }) {
  if (!message) return null
  return (
    <p
      role="alert"
      className="rounded-lg border border-warning bg-surface-2 px-3 py-2 text-sm text-text-primary"
    >
      {message}
    </p>
  )
}

/** "Continue with Google" plus an "or" divider; sits above the email form. */
export function GoogleSignIn({ returnTo = '/' }: { returnTo?: string }) {
  const { signInWithGoogle } = useAuth()
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  // Back from Google can restore this page from the back/forward cache, still marked busy.
  useEffect(() => {
    const reset = () => setBusy(false)
    window.addEventListener('pageshow', reset)
    return () => window.removeEventListener('pageshow', reset)
  }, [])

  async function onClick() {
    setBusy(true)
    setError(null)
    const result = await signInWithGoogle(returnTo)
    // On success the browser is already leaving for Google, so stay busy.
    if (result.error) {
      setError(result.error)
      setBusy(false)
    }
  }

  return (
    <div className="mb-6 flex flex-col gap-4">
      <Button type="button" variant="secondary" disabled={busy} onClick={() => void onClick()}>
        {busy ? 'Redirecting to Google…' : 'Continue with Google'}
      </Button>
      <FormError message={error} />
      <div className="flex items-center gap-3 text-xs text-text-muted" aria-hidden="true">
        <span className="h-px flex-1 bg-border" />
        or
        <span className="h-px flex-1 bg-border" />
      </div>
    </div>
  )
}
