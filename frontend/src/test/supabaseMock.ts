import type { Session } from '@supabase/supabase-js'
import { vi } from 'vitest'

type Listener = (event: string, session: Session | null) => void

export function fakeSession(
  email = 'ada@example.test',
  id = 'user-1',
  appMetadata: Record<string, unknown> = {},
): Session {
  return {
    access_token: 'access-token',
    refresh_token: 'refresh-token',
    expires_in: 3600,
    token_type: 'bearer',
    user: { id, email, app_metadata: appMetadata } as unknown as Session['user'],
  } as Session
}

/** In-memory stand-in for `supabase.auth` that behaves like the real client's session store. */
export function createAuthMock() {
  let session: Session | null = null
  const listeners = new Set<Listener>()
  const set = (next: Session | null) => {
    session = next
    listeners.forEach((l) => l(next ? 'SIGNED_IN' : 'SIGNED_OUT', next))
  }

  const auth = {
    getSession: vi.fn(async () => ({ data: { session }, error: null })),
    refreshSession: vi.fn(async () => ({ data: { session }, error: null })),
    onAuthStateChange: vi.fn((cb: Listener) => {
      listeners.add(cb)
      return { data: { subscription: { unsubscribe: () => listeners.delete(cb) } } }
    }),
    signInWithPassword: vi.fn(async ({ email }: { email: string; password: string }) => {
      set(fakeSession(email))
      return { data: { session }, error: null }
    }),
    signInWithOAuth: vi.fn(async () => ({ data: { provider: 'google', url: '' }, error: null })),
    signUp: vi.fn(async () => ({ data: { session: null, user: {} }, error: null })),
    signOut: vi.fn(async () => {
      set(null)
      return { error: null }
    }),
    resetPasswordForEmail: vi.fn(async () => ({ data: {}, error: null })),
    updateUser: vi.fn(async () => ({ data: { user: session?.user ?? null }, error: null })),
  }
  const rpc = vi.fn(async () => ({ data: null, error: null as { message: string } | null }))

  return {
    auth,
    rpc,
    setSession: set,
    /** Forget the session and listeners; call between tests. */
    reset() {
      session = null
      listeners.clear()
      Object.values(auth).forEach((fn) => fn.mockClear())
      rpc.mockClear()
    },
  }
}

export type AuthMock = ReturnType<typeof createAuthMock>

/** Shared instance used by `vi.mock('@/app/supabase', ...)` in component tests. */
export const authMock = createAuthMock()

export const supabaseModule = {
  isSupabaseConfigured: true,
  supabase: { auth: authMock.auth, rpc: authMock.rpc },
}
