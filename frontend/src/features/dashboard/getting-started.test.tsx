import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { mockApi, renderApp } from '@/test/renderApp'

vi.mock('@/app/supabase', async () => (await import('@/test/supabaseMock')).supabaseModule)

const goal = (target: number | null) => ({
  daily_target_minutes: target,
  timezone: 'UTC',
  today: '2026-12-11',
  today_watched_seconds: 0,
  week_watched_seconds: 0,
  daily: [],
  goal_achieved: false,
})

function setup(target: number | null, notes: number) {
  mockApi({
    'GET /api/v1/me': {
      body: { id: 'u', email: 'a@example.test', display_name: 'A', created_at: '' },
    },
    'GET /api/v1/learning-paths': { body: { total: 0, limit: 100, offset: 0, items: [] } },
    'GET /api/v1/goals': { body: goal(target) },
    'GET /api/v1/notes': { body: { total: notes, limit: 1, offset: 0, items: [] } },
    'GET /api/v1/ai/status': {
      body: { available: false, opted_in: false, indexed_notes: 0, pending_notes: 0 },
    },
  })
}

describe('getting started', () => {
  it('shows what is left for a new student and can be hidden', async () => {
    setup(30, 0)
    const user = userEvent.setup()
    renderApp({ route: '/' })
    const card = within(
      (await screen.findByRole('heading', { name: 'Getting started' })).closest(
        'section',
      ) as HTMLElement,
    )
    expect(card.getByText('1 of 4 done.', { exact: false })).toBeInTheDocument()
    expect(card.getByText('(done)', { exact: false }).parentElement).toHaveTextContent(
      'Set a daily goal',
    )
    expect(card.getByRole('button', { name: 'Create' })).toBeInTheDocument()
    await user.click(card.getByRole('button', { name: 'Hide getting started' }))
    expect(screen.queryByRole('heading', { name: 'Getting started' })).not.toBeInTheDocument()
  })
})
