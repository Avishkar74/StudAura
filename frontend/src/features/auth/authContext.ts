import type { Session, User } from '@supabase/supabase-js'
import { createContext } from 'react'

export type AuthStatus = 'loading' | 'signedOut' | 'signedIn'

export interface AuthResult {
  error?: string
  /** Sign-up succeeded but the user must confirm their email before signing in. */
  needsConfirmation?: boolean
}

export interface AuthContextValue {
  status: AuthStatus
  session: Session | null
  user: User | null
  signIn: (email: string, password: string) => Promise<AuthResult>
  signUp: (email: string, password: string, displayName?: string) => Promise<AuthResult>
  /** Redirects to Google; resolves only if the redirect could not start. */
  signInWithGoogle: (returnTo: string) => Promise<AuthResult>
  signOut: () => Promise<void>
  /** Email a link that opens /reset-password. Always looks successful (no account probing). */
  requestPasswordReset: (email: string) => Promise<AuthResult>
  /** Set a new password for the signed-in (or password-recovery) session. */
  updatePassword: (password: string) => Promise<AuthResult>
  /** Remove the sign-in account itself (app data must be erased first), then sign out. */
  deleteAccount: () => Promise<AuthResult>
}

export const AuthContext = createContext<AuthContextValue | null>(null)
