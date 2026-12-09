import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { AdminOverview, AdminUser } from '@/api/types'
import { authMock, fakeSession } from '@/test/supabaseMock'
import { mockApi, renderApp } from '@/test/renderApp'

vi.mock('@/app/supabase', async () => (await import('@/test/supabaseMock')).supabaseModule)

const overview: AdminOverview = {
  total_users: 42,
  new_users_7d: 5,
  active_users_7d: 9,
  learning_paths: 17,
  videos: 80,
  notes: 33,
  completed_videos: 21,
  watched_seconds_total: 7200,
  watched_seconds_7d: 600,
  daily: Array.from({ length: 14 }, (_, i) => ({
    date: `2026-10-${String(i + 1).padStart(2, '0')}`,
    signups: i === 13 ? 3 : 0,
    active_users: 1,
    watched_seconds: 60 * i,
  })),
}

const person = (n: number): AdminUser => ({
  id: `u${n}`,
  email: `student${n}@example.test`,
  display_name: n === 1 ? 'Grace' : null,
  created_at: '2026-10-01T10:00:00Z',
  learning_paths: 2,
  notes: 4,
  watched_seconds: 3900,
  last_active_at: null,
})

const users = (items: AdminUser[], total = items.length) => ({
  body: { total, limit: 20, offset: 0, items },
})

function signInAs(role: string | undefined) {
  authMock.setSession(fakeSession('root@example.test', 'user-1', role ? { role } : {}))
}

const me = {
  'GET /api/v1/me': {
    body: { id: 'user-1', email: 'root@example.test', display_name: 'Root', created_at: '' },
  },
  'GET /api/v1/learning-paths': { body: { total: 0, limit: 100, offset: 0, items: [] } },
}

describe('admin access', () => {
  it('sends a non-admin home without asking the admin API, and shows no Admin link', async () => {
    const { calls } = mockApi(me)
    signInAs(undefined)
    renderApp({ route: '/admin', signedIn: false })
    expect(await screen.findByRole('heading', { name: /Ready to learn today/ })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Admin' })).not.toBeInTheDocument()
    expect(calls.some((c) => c.url.includes('/api/v1/admin'))).toBe(false)
  })

  it('shows an admin the link and the dashboard', async () => {
    mockApi({
      ...me,
      'GET /api/v1/admin/overview': { body: overview },
      'GET /api/v1/admin/users': users([person(1), person(2)]),
    })
    signInAs('admin')
    renderApp({ route: '/admin', signedIn: false })

    expect(await screen.findByText('5 new in 7 days')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Admin' })).toBeInTheDocument()
    const signups = screen.getByRole('region', { name: 'Sign-ups, last 14 days' })
    expect(within(signups).getByRole('listitem', { name: 'Oct 14: 3' })).toBeInTheDocument()
    expect(within(signups).getAllByRole('listitem')).toHaveLength(14)

    const row = await screen.findByRole('row', { name: /Grace/ })
    expect(row).toHaveTextContent('1 h 5 min')
    expect(row).toHaveTextContent('Never')
    expect(screen.getByRole('row', { name: /student2@example.test/ })).toBeInTheDocument()
  })

  it('says so when the API refuses, and offers a retry', async () => {
    mockApi({
      ...me,
      'GET /api/v1/admin/overview': { status: 403 },
      'GET /api/v1/admin/users': { status: 403 },
    })
    signInAs('admin')
    renderApp({ route: '/admin', signedIn: false })
    expect(await screen.findByText(/Couldn't load the platform stats/)).toBeInTheDocument()
    expect(await screen.findByText(/Couldn't load the users/)).toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: 'Try again' })).toHaveLength(2)
  })
})

describe('admin user list', () => {
  it('pages through users and goes back to the first page on a new search', async () => {
    const { calls } = mockApi({
      ...me,
      'GET /api/v1/admin/overview': { body: overview },
      'GET /api/v1/admin/users': (_init, url) =>
        url.includes('q=zed') ? users([]) : users([person(1)], 45),
    })
    signInAs('admin')
    const user = userEvent.setup()
    renderApp({ route: '/admin', signedIn: false })

    expect(await screen.findByText('1–1 of 45')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Next' }))
    expect(await screen.findByText('21–21 of 45')).toBeInTheDocument()

    await user.type(screen.getByLabelText('Search users'), 'zed')
    expect(await screen.findByText('No users match that search.')).toBeInTheDocument()
    await waitFor(() => expect(calls.at(-1)?.url).toContain('offset=0&q=zed'))
  })
})
