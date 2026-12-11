import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Button } from '@/components/Button'
import { TextField } from '@/components/TextField'
import { AuthCard, FormError } from './AuthCard'
import { MIN_PASSWORD_LENGTH } from './SignupPage'
import { useAuth } from './useAuth'

const backToSignIn = (
  <Link to="/login" className="font-medium text-text-primary underline">
    Back to sign in
  </Link>
)

/** Step 1: ask for the email and send a reset link. */
export function ForgotPasswordPage() {
  const { requestPasswordReset } = useAuth()
  const [email, setEmail] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [sent, setSent] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    const result = await requestPasswordReset(email.trim())
    setBusy(false)
    if (result.error) setError(result.error)
    else setSent(true)
  }

  return (
    <AuthCard
      title="Reset your password"
      subtitle="We'll email you a link to choose a new one."
      footer={backToSignIn}
    >
      {sent ? (
        <p role="status" className="text-sm text-text-secondary">
          If an account exists for <strong className="text-text-primary">{email.trim()}</strong>, a
          reset link is on its way. Check your inbox and spam folder.
        </p>
      ) : (
        <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
          <TextField
            label="Email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <FormError message={error} />
          <Button type="submit" disabled={busy || !email.trim()}>
            {busy ? 'Sending…' : 'Send reset link'}
          </Button>
        </form>
      )}
    </AuthCard>
  )
}

/** Step 2: the email link signs the user in for recovery; here they pick the new password. */
export function ResetPasswordPage() {
  const { status, updatePassword } = useAuth()
  const navigate = useNavigate()
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (password.length < MIN_PASSWORD_LENGTH) {
      setError(`Use at least ${MIN_PASSWORD_LENGTH} characters.`)
      return
    }
    if (password !== confirm) {
      setError("The passwords don't match.")
      return
    }
    setBusy(true)
    setError(null)
    const result = await updatePassword(password)
    setBusy(false)
    if (result.error) setError(result.error)
    else navigate('/', { replace: true })
  }

  if (status === 'signedOut') {
    return (
      <AuthCard
        title="This link has expired"
        subtitle="Reset links work once and only for a short time."
        footer={backToSignIn}
      >
        <Link to="/forgot-password" className="font-medium underline">
          Send a new link
        </Link>
      </AuthCard>
    )
  }

  return (
    <AuthCard title="Choose a new password" subtitle="You'll stay signed in." footer={backToSignIn}>
      <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
        <TextField
          label="New password"
          type="password"
          autoComplete="new-password"
          hint={`At least ${MIN_PASSWORD_LENGTH} characters.`}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <TextField
          label="Repeat new password"
          type="password"
          autoComplete="new-password"
          value={confirm}
          onChange={(e) => setConfirm(e.target.value)}
        />
        <FormError message={error} />
        <Button type="submit" disabled={busy || status === 'loading' || !password || !confirm}>
          {busy ? 'Saving…' : 'Save new password'}
        </Button>
      </form>
    </AuthCard>
  )
}
